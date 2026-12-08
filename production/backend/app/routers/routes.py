from app.services.decision_worker import run_decision

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas.api import ok
from app.services.auth import get_current_user
from app.services.access import assert_driver_access, assert_vehicle_access
from app.services.ai import AIToolRegistry, llm_client
from app.services.rate_limit import check_rate_limit
from app.services.route_scorer import route_scores, score_route
from app.services.guarded_decisions import guarded_route_scores, resolve_vehicle

router = APIRouter(prefix="/routes", tags=["routes"])


class RouteScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: str | None = Field(default=None, max_length=64)
    driver_id: str | None = Field(default=None, max_length=64)
    day_type: str = Field(default="weekday", pattern="^(weekday|weekend)$")
    slot: str = Field(default="morning", max_length=40)
    personal_factor: float = Field(default=1.1, ge=0.5, le=2.0)
    soc_start: float | None = Field(default=None, ge=0, le=100, description="Deprecated: server evidence is authoritative")
    origin: dict[str, float] | None = None
    destination: dict[str, float] | None = None
    origin_label: str | None = Field(default=None, max_length=120)
    dest_label: str | None = Field(default=None, max_length=120)


class RerouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: str | None = Field(default=None, max_length=64)
    driver_id: str | None = Field(default=None, max_length=64)
    original_route: str = Field(default="A", max_length=8)
    incident_speed_kmh: float = Field(default=8.0, ge=0, le=120)
    personal_factor: float = Field(default=1.1, ge=0.5, le=2.0)
    soc_current: float | None = Field(default=None, ge=0, le=100)
    origin: dict[str, float] | None = None
    destination: dict[str, float] | None = None
    day_type: str = Field(default="weekday", pattern="^(weekday|weekend)$")
    slot: str = Field(default="morning", max_length=40)


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class RouteExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    driver_id: str = Field(min_length=1, max_length=64)
    vehicle_id: str = Field(min_length=1, max_length=64)
    origin: Location
    destination: Location
    current_soc: float = Field(ge=0, le=100)
    routes: list[str] = Field(default_factory=lambda: ["A", "B", "C"], min_length=1, max_length=6)


def _personal_factor_for_request(db: Session, user: User, driver_id: str | None, fallback: float) -> float:
    effective_driver_id = driver_id or (user.driver_id if user.role == "driver" else None)
    if not effective_driver_id:
        return fallback
    driver = assert_driver_access(db, user, effective_driver_id)
    return driver.personal_factor or fallback


@router.post("/score")
async def score_routes(
    payload: RouteScoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    def compute():
        vehicle = resolve_vehicle(db, current_user, vehicle_id=payload.vehicle_id, driver_id=payload.driver_id)
        return ok(guarded_route_scores(db, vehicle, origin=payload.origin, destination=payload.destination))

    return await run_decision(compute)


@router.post("/reroute")
async def reroute(
    payload: RerouteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    def compute():
        vehicle = resolve_vehicle(db, current_user, vehicle_id=payload.vehicle_id, driver_id=payload.driver_id)
        result = guarded_route_scores(db, vehicle, origin=payload.origin, destination=payload.destination)
        # A single cached route is not evidence of a verified alternative.
        return ok({**result, "original_route_now": None, "recommended_reroute": None,
                   "reroute_status": "verified_alternative_required"})

    return await run_decision(compute)


@router.post("/explain")
async def explain_route(
    payload: RouteExplainRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    await check_rate_limit(
        request=request,
        namespace="route-explanation",
        limit=settings.route_explanation_rate_limit_per_hour,
        window_seconds=3600,
        subject=f"driver:{payload.driver_id}",
    )
    def compute():
        vehicle = resolve_vehicle(db, current_user, vehicle_id=payload.vehicle_id, driver_id=payload.driver_id)
        result = guarded_route_scores(db, vehicle, origin=payload.origin.model_dump(), destination=payload.destination.model_dump())
        return ok({**result, "explanation": result["nudge"]["message"], "alternatives": [],
                   "data_used": {"battery_score": result["supervision"]["can_authorize"],
                                 "traffic_score": result["route_source"] == "google_directions", "charger_context": False}})

    return await run_decision(compute)
