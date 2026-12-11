from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    Alert,
    AssistantMessage,
    MobileChargingSession,
    MobileIssueEvent,
    MobileLocationPoint,
    MobileTripSession,
    MobileWaitEvent,
    NudgeEvent,
    Telemetry,
    User,
    Vehicle,
)
from app.schemas.api import ok
from app.services.auth import get_current_user
from app.services.charging_evidence import own_coordinates, utc_naive
from app.services.charging_sessions import charging_status, lock_charging_driver, not_cancelled, open_charging
from app.services.live_state import store_live_vehicle_point
from app.services.mobile import (
    active_charging_for_driver,
    active_trip_for_driver,
    active_wait_for_driver,
    close_duration_seconds,
    existing_by_idempotency,
    latest_vehicle_for_driver,
    require_mobile_driver,
    resolve_destination_text,
    resolve_mobile_vehicle,
)
from app.services.ai_features import assistant_answer
from app.services.rate_limit import check_rate_limit
from app.services.serializers import (
    alert_dict,
    driver_dict,
    mobile_charging_session_dict,
    mobile_issue_event_dict,
    mobile_location_point_dict,
    mobile_trip_session_dict,
    mobile_wait_event_dict,
    telemetry_dict,
    user_dict,
    vehicle_dict,
)

router = APIRouter(prefix="/mobile", tags=["mobile"])


class MobileLocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class LocationPingRequest(MobileLocation):
    captured_at: datetime = Field(default_factory=datetime.utcnow)
    accuracy_m: float | None = Field(default=None, ge=0, le=5000)
    speed_mps: float | None = Field(default=None, ge=0, le=90)
    heading_deg: float | None = Field(default=None, ge=0, le=360)
    battery_pct: float | None = Field(default=None, ge=0, le=100)
    tracking_state: Literal["ready", "trip_active", "waiting", "charging", "emergency"] = "ready"
    vehicle_id: str | None = Field(default=None, max_length=36)
    idempotency_key: str | None = Field(default=None, max_length=80)


class VoiceResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transcript: str = Field(min_length=1, max_length=255)
    current_location: MobileLocation | None = None


class VoiceLiveContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speed_kmh: float | None = Field(default=None, ge=0, le=250)
    soc: float | None = Field(default=None, ge=0, le=100)
    battery_voltage_v: float | None = Field(default=None, ge=0, le=1000)
    temp_c: float | None = Field(default=None, ge=-50, le=150)
    soh: float | None = Field(default=None, ge=0, le=100)
    recorded_at: datetime | None = None


class VoiceCopilotRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transcript: str = Field(min_length=1, max_length=255)
    vehicle_id: str | None = Field(default=None, max_length=36)
    current_location: MobileLocation | None = None
    live_context: VoiceLiveContext | None = None


class TripStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destination_text: str | None = Field(default=None, max_length=255)
    destination_place_id: str | None = Field(default=None, max_length=255)
    destination_lat: float | None = Field(default=None, ge=-90, le=90)
    destination_lng: float | None = Field(default=None, ge=-180, le=180)
    origin: MobileLocation | None = None
    vehicle_id: str | None = Field(default=None, max_length=36)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    confidence: float = Field(default=0.5, ge=0, le=1)
    idempotency_key: str | None = Field(default=None, max_length=80)


class TripEndRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_session_id: str | None = Field(default=None, max_length=36)
    location: MobileLocation | None = None
    ended_at: datetime = Field(default_factory=datetime.utcnow)
    idempotency_key: str | None = Field(default=None, max_length=80)
    commercial_ride_id: str | None = Field(default=None, max_length=128)


class ChargingStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_session_id: str | None = Field(default=None, max_length=36)
    location: MobileLocation | None = None
    vehicle_id: str | None = Field(default=None, max_length=36)
    charger_name: str | None = Field(default=None, max_length=255)
    charger_place_id: str | None = Field(default=None, max_length=255)
    soc_start: float | None = Field(default=None, ge=0, le=100)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    idempotency_key: str | None = Field(default=None, max_length=80)


class ChargingEndRequest(BaseModel):
    charged_kwh: float | None = Field(default=None, ge=0, le=10000, allow_inf_nan=False)
    model_config = ConfigDict(extra="forbid")

    charging_session_id: str | None = Field(default=None, max_length=36)
    soc_end: float | None = Field(default=None, ge=0, le=100)
    ended_at: datetime = Field(default_factory=datetime.utcnow)
    idempotency_key: str | None = Field(default=None, max_length=80)


class WaitingStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_session_id: str | None = Field(default=None, max_length=36)
    location: MobileLocation | None = None
    vehicle_id: str | None = Field(default=None, max_length=36)
    wait_type: str = Field(default="unknown", max_length=50)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    idempotency_key: str | None = Field(default=None, max_length=80)


class WaitingEndRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    wait_event_id: str | None = Field(default=None, max_length=36)
    ended_at: datetime = Field(default_factory=datetime.utcnow)
    idempotency_key: str | None = Field(default=None, max_length=80)


class IssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_session_id: str | None = Field(default=None, max_length=36)
    issue_type: Literal[
        "low_battery",
        "breakdown",
        "puncture",
        "charger_not_working",
        "unsafe_route",
        "accident",
        "need_help",
    ]
    message: str | None = Field(default=None, max_length=500)
    location: MobileLocation | None = None
    vehicle_id: str | None = Field(default=None, max_length=36)
    idempotency_key: str | None = Field(default=None, max_length=80)


async def _limit_mobile(request: Request, user: User, namespace: str) -> None:
    await check_rate_limit(
        request=request,
        namespace=namespace,
        limit=get_settings().telemetry_rate_limit_per_minute,
        subject=f"user:{user.id}",
    )


def _latest_telemetry(db: Session, driver_id: str) -> Telemetry | None:
    return (
        db.query(Telemetry)
        .filter(Telemetry.driver_id == driver_id)
        .order_by(desc(Telemetry.recorded_at))
        .first()
    )


@router.get("/me")
def mobile_me(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    driver = require_mobile_driver(db, current_user)
    vehicle, latest = latest_vehicle_for_driver(db, driver.id)
    active_trip = active_trip_for_driver(db, driver.id, current_user.id)
    active_wait = active_wait_for_driver(db, driver.id, current_user.id)
    active_charging = active_charging_for_driver(db, driver.id, current_user.id)
    return ok(
        {
            "user": user_dict(current_user),
            "driver": driver_dict(driver),
            "vehicle": vehicle_dict(vehicle, latest) if vehicle else None,
            "latest_telemetry": telemetry_dict(latest) if latest else None,
            "approval": {"approved": True, "requires_driver_mapping": False},
            "active_trip": mobile_trip_session_dict(active_trip) if active_trip else None,
            "active_waiting": mobile_wait_event_dict(active_wait) if active_wait else None,
            "active_charging": mobile_charging_session_dict(active_charging) if active_charging else None,
        }
    )


@router.post("/location")
async def record_location(
    payload: LocationPingRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-location")
    existing = existing_by_idempotency(db, MobileLocationPoint, payload.idempotency_key)
    if existing:
        return ok(mobile_location_point_dict(existing), "Location already recorded")
    vehicle = resolve_mobile_vehicle(db, driver.id, payload.vehicle_id)
    row = MobileLocationPoint(
        user_id=current_user.id,
        driver_id=driver.id,
        vehicle_id=vehicle.id if vehicle else None,
        lat=payload.lat,
        lng=payload.lng,
        accuracy_m=payload.accuracy_m,
        speed_mps=payload.speed_mps,
        heading_deg=payload.heading_deg,
        battery_pct=payload.battery_pct,
        tracking_state=payload.tracking_state,
        source="android_app",
        idempotency_key=payload.idempotency_key,
        captured_at=payload.captured_at,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    await store_live_vehicle_point(
        {
            "driver_id": driver.id,
            "driver_code": driver.driver_code,
            "vehicle_id": row.vehicle_id,
            "fleet_id": driver.fleet_id,
            "lat": row.lat,
            "lng": row.lng,
            "soc": row.battery_pct,
            "speed": row.speed_mps,
            "recorded_at": row.captured_at.isoformat(),
            "source": row.source,
            "tracking_state": row.tracking_state,
            "accuracy_m": row.accuracy_m,
        }
    )
    return ok(mobile_location_point_dict(row), "Mobile location recorded")


@router.post("/voice/resolve-destination")
async def resolve_voice_destination(
    payload: VoiceResolveRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-voice-resolve")
    result = resolve_destination_text(payload.transcript)
    if payload.current_location:
        result["current_location"] = payload.current_location.model_dump()
    return ok(result)


@router.post("/voice/copilot")
async def voice_copilot(
    payload: VoiceCopilotRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-voice-copilot")
    vehicle = resolve_mobile_vehicle(db, driver.id, payload.vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active vehicle mapped for this driver")
    location = payload.current_location.model_dump() if payload.current_location else None
    live_context = payload.live_context.model_dump() if payload.live_context else None
    response = assistant_answer(
        db,
        current_user,
        driver,
        vehicle,
        "voice",
        payload.transcript,
        location,
        live_context=live_context,
    )
    destination = resolve_destination_text(payload.transcript)
    db.add(
        AssistantMessage(
            user_id=current_user.id,
            driver_id=driver.id,
            vehicle_id=vehicle.id,
            channel="voice",
            message=payload.transcript,
            response=response["answer"],
            intent=response["intent"],
            tool_calls=response["tools_called"],
            confidence=response["confidence"],
            escalated=response["escalated"],
        )
    )
    db.commit()
    return ok(
        {
            **response,
            "voice_response": response["answer"],
            "destination_resolution": destination,
        }
    )


@router.post("/trips/start")
async def start_trip(
    payload: TripStartRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-trip-start")
    existing = existing_by_idempotency(db, MobileTripSession, payload.idempotency_key)
    if existing:
        if existing.user_id != current_user.id or existing.driver_id != driver.id:
            raise HTTPException(409, "Submission ID already used")
        return ok(mobile_trip_session_dict(existing), "Trip already started")
    vehicle = resolve_mobile_vehicle(db, driver.id, payload.vehicle_id)
    destination = resolve_destination_text(payload.destination_text) if payload.destination_text else None
    row = MobileTripSession(
        user_id=current_user.id,
        driver_id=driver.id,
        vehicle_id=vehicle.id if vehicle else None,
        started_at=payload.started_at,
        origin_lat=payload.origin.lat if payload.origin else None,
        origin_lng=payload.origin.lng if payload.origin else None,
        destination_text=destination["destination_text"] if destination else None,
        destination_place_id=payload.destination_place_id,
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        status="active",
        confidence=max(payload.confidence, destination["confidence"] if destination else 0.0),
        source="action_button",
        idempotency_key=payload.idempotency_key,
        context={"voice_resolution": destination} if destination else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok(mobile_trip_session_dict(row), "Trip started")


@router.post("/trips/end")
async def end_trip(
    payload: TripEndRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-trip-end")
    from app.models import MobileTripSession
    if payload.trip_session_id:
        done = db.query(MobileTripSession).filter_by(id=payload.trip_session_id, driver_id=driver.id, user_id=current_user.id, status='completed').first()
        if done:
            return ok(mobile_trip_session_dict(done), 'Trip already ended')
    trip = active_trip_for_driver(db, driver.id, current_user.id, payload.trip_session_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active trip session")
    ended = payload.ended_at
    if ended.tzinfo is not None:
        from datetime import timezone
        ended = ended.astimezone(timezone.utc).replace(tzinfo=None)
    if ended < trip.started_at:
        raise HTTPException(422, "Trip end precedes trip start")
    trip.ended_at = ended
    trip.status = "completed"
    trip.updated_at = datetime.utcnow()
    context: dict[str, Any] = dict(trip.context or {})
    if payload.location:
        context["ended_location"] = payload.location.model_dump()
    trip.context = context
    if get_settings().finance_enabled:
        from app.services.finance_completion import enqueue_completion
        enqueue_completion(db, vehicle_id=trip.vehicle_id, driver_id=driver.id, origin='mobile_session', origin_id=trip.id, completed_at=trip.ended_at, ride_id=payload.commercial_ride_id)
    db.commit()
    db.refresh(trip)
    return ok(mobile_trip_session_dict(trip), "Trip ended")


@router.get("/charging/submission")
def charging_submission(
    response: Response,
    action_id: str = Query(min_length=1, max_length=80),
    vehicle_id: str | None = Query(default=None, max_length=36),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    response.headers["Cache-Control"] = "private, no-store"
    query = db.query(MobileChargingSession).filter_by(
        idempotency_key=action_id, user_id=current_user.id, driver_id=driver.id
    )
    if vehicle_id is None:
        # A no-vehicle request can resolve operational telemetry server-side.
        query = query.filter(MobileChargingSession.vehicle_id.is_(None)
                             | MobileChargingSession.context["start_vehicle_unspecified"].as_boolean().is_(True))
    else:
        query = query.filter_by(vehicle_id=vehicle_id)
    row = query.first()
    return ok(mobile_charging_session_dict(row) if row else None)


@router.post("/charging/start")
async def start_charging(
    payload: ChargingStartRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-charging-start")
    lock_charging_driver(db, driver.id)
    existing = existing_by_idempotency(db, MobileChargingSession, payload.idempotency_key)
    if existing:
        if existing.user_id != current_user.id or existing.driver_id != driver.id:
            raise HTTPException(409, "Charging submission ID already used")
        return ok(mobile_charging_session_dict(existing), "Charging already started")
    trip = active_trip_for_driver(db, driver.id, current_user.id, payload.trip_session_id)
    vehicle = resolve_mobile_vehicle(db, driver.id, payload.vehicle_id or (trip.vehicle_id if trip else None))
    if trip and vehicle and trip.vehicle_id != vehicle.id:
        raise HTTPException(404, "Your charging trip was not found")
    at = utc_naive(payload.started_at)
    if trip and (trip.status != "active" or trip.ended_at is not None or at < trip.started_at):
        if payload.trip_session_id:
            raise HTTPException(409, "The selected trip is outside this charging start")
        trip = None
    occupied = MobileChargingSession.driver_id == driver.id
    if vehicle:
        # Another driver can be assigned the vehicle before a charge ends.
        db.query(Vehicle.id).filter_by(id=vehicle.id).with_for_update().one()
        occupied |= MobileChargingSession.vehicle_id == vehicle.id
    # A delayed start may arrive after the replacement has already ended.
    # It cannot become an open physical session that spans that later charge.
    if db.query(MobileChargingSession.id).filter(
        occupied, not_cancelled(),
        MobileChargingSession.ended_at.is_(None) | (MobileChargingSession.ended_at > at),
    ).first():
        raise HTTPException(409, "This start overlaps a charging session. Refresh driver actions and check the start time.")
    if payload.location:
        lat, lng = payload.location.lat, payload.location.lng
    else:
        lat, lng = own_coordinates(db, current_user.id, driver.id, vehicle.id if vehicle else None, at)
    row = MobileChargingSession(
        trip_session_id=trip.id if trip else None,
        user_id=current_user.id,
        driver_id=driver.id,
        vehicle_id=vehicle.id if vehicle else None,
        started_at=at,
        lat=lat,
        lng=lng,
        context={"start_vehicle_unspecified": True} if payload.vehicle_id is None else None,
        charger_name=payload.charger_name,
        charger_place_id=payload.charger_place_id,
        soc_start=payload.soc_start,
        confidence=0.75 if payload.location else 0.55,
        idempotency_key=payload.idempotency_key,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if existing_by_idempotency(db, MobileChargingSession, payload.idempotency_key):
            raise HTTPException(409, "Charging submission ID already used")
        raise
    db.refresh(row)
    return ok(mobile_charging_session_dict(row), "Charging started")


@router.post("/charging/end")
async def end_charging(
    payload: ChargingEndRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-charging-end")
    from app.services.finance_charging import enqueue_charging
    from app.workers.charging_costs import resolve_one

    lock_charging_driver(db, driver.id)
    query = db.query(MobileChargingSession).filter_by(driver_id=driver.id, user_id=current_user.id)
    if payload.charging_session_id:
        query = query.filter_by(id=payload.charging_session_id)
    elif payload.idempotency_key:
        # An offline end retry may arrive after another session has started.
        old = query.filter(MobileChargingSession.context["end_action_id"].as_string() == payload.idempotency_key).first()
        if old:
            return ok(mobile_charging_session_dict(old), "Charging already ended")
    if not payload.charging_session_id:
        query = query.filter(open_charging())
    row = query.order_by(MobileChargingSession.started_at.desc()).with_for_update().populate_existing().first()
    if not row:
        raise HTTPException(status_code=404, detail="No active charging session")
    if charging_status(row) == "cancelled":
        raise HTTPException(409, "This charging start was cancelled")
    if row.ended_at:
        return ok(mobile_charging_session_dict(row), "Charging already ended")
    at = utc_naive(payload.ended_at)
    if at < row.started_at:
        raise HTTPException(422, "Charging end precedes its start")
    row.ended_at = at
    row.soc_end = payload.soc_end
    row.context = dict(row.context or {}, charged_kwh=payload.charged_kwh, end_action_id=payload.idempotency_key)
    if row.lat is None or row.lng is None:
        row.lat, row.lng = own_coordinates(db, current_user.id, driver.id, row.vehicle_id, at)
    row.duration_seconds = close_duration_seconds(row.started_at, at)
    row.updated_at = datetime.utcnow()
    jobs = enqueue_charging(db, row) if get_settings().finance_enabled else []
    db.commit()
    for receipt_id in jobs:
        background_tasks.add_task(resolve_one, receipt_id, current_user.id)
    db.refresh(row)
    return ok(mobile_charging_session_dict(row), "Charging ended")


@router.post("/waiting/start")
async def start_waiting(
    payload: WaitingStartRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-waiting-start")
    existing = existing_by_idempotency(db, MobileWaitEvent, payload.idempotency_key)
    if existing:
        if existing.user_id != current_user.id or existing.driver_id != driver.id:
            raise HTTPException(409, "Submission ID already used")
        return ok(mobile_wait_event_dict(existing), "Waiting already started")
    trip = active_trip_for_driver(db, driver.id, current_user.id, payload.trip_session_id)
    vehicle = resolve_mobile_vehicle(db, driver.id, payload.vehicle_id or (trip.vehicle_id if trip else None))
    row = MobileWaitEvent(
        trip_session_id=trip.id if trip else None,
        user_id=current_user.id,
        driver_id=driver.id,
        vehicle_id=vehicle.id if vehicle else None,
        started_at=payload.started_at,
        lat=payload.location.lat if payload.location else None,
        lng=payload.location.lng if payload.location else None,
        wait_type=payload.wait_type,
        confidence=0.75 if payload.location else 0.55,
        idempotency_key=payload.idempotency_key,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok(mobile_wait_event_dict(row), "Waiting started")


@router.post("/waiting/end")
async def end_waiting(
    payload: WaitingEndRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-waiting-end")
    row = active_wait_for_driver(db, driver.id, current_user.id, payload.wait_event_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active waiting event")
    row.ended_at = payload.ended_at
    row.duration_seconds = close_duration_seconds(row.started_at, payload.ended_at)
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return ok(mobile_wait_event_dict(row), "Waiting ended")


@router.post("/issues")
async def create_issue(
    payload: IssueRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    await _limit_mobile(request, current_user, "mobile-issue")
    existing = existing_by_idempotency(db, MobileIssueEvent, payload.idempotency_key)
    if existing:
        return ok(mobile_issue_event_dict(existing), "Issue already recorded")
    trip = active_trip_for_driver(db, driver.id, current_user.id, payload.trip_session_id)
    vehicle = resolve_mobile_vehicle(db, driver.id, payload.vehicle_id or (trip.vehicle_id if trip else None))
    latest = _latest_telemetry(db, driver.id)
    row = MobileIssueEvent(
        trip_session_id=trip.id if trip else None,
        user_id=current_user.id,
        driver_id=driver.id,
        vehicle_id=vehicle.id if vehicle else None,
        issue_type=payload.issue_type,
        message=payload.message,
        lat=payload.location.lat if payload.location else None,
        lng=payload.location.lng if payload.location else None,
        status="open",
        idempotency_key=payload.idempotency_key,
        context={"latest_telemetry": telemetry_dict(latest) if latest else None},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok(mobile_issue_event_dict(row), "Issue recorded")


@router.get("/alerts")
def mobile_alerts(
    unresolved_only: bool = False,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    query = db.query(Alert).filter(Alert.driver_id == driver.id)
    if unresolved_only:
        query = query.filter(Alert.is_resolved.is_(False))
    rows = query.order_by(desc(Alert.created_at)).limit(min(limit, 100)).all()
    return ok([alert_dict(row) for row in rows])


@router.post("/alerts/{alert_id}/ack")
def ack_mobile_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = require_mobile_driver(db, current_user)
    alert = db.get(Alert, alert_id)
    if not alert or alert.driver_id != driver.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    alert.is_resolved = True
    db.add(
        NudgeEvent(
            driver_id=driver.id,
            vehicle_id=alert.vehicle_id,
            alert_id=alert.id,
            nudge_type="mobile_alert_ack",
            channel="mobile",
            message="Driver acknowledged mobile alert.",
            status="acknowledged",
            acknowledged_at=datetime.utcnow(),
        )
    )
    db.commit()
    db.refresh(alert)
    return ok(alert_dict(alert), "Alert acknowledged")
