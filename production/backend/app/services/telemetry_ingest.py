from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import sha256
import json
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import and_, case, desc, func, or_, tuple_, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Driver, Fleet, Telemetry, User, Vehicle, VehicleSafetyFaultEvent
from app.services.alert_service import maybe_create_charging_alert, maybe_create_driver_risk_alert
from app.services.evify_adapter import parse_time, validate_core_inputs
from app.services.live_driver_profile import record_soc_rise_charging_event
from app.services.physics import compute_derived_fields
from app.services.trip_inference import update_inferred_trip, update_inferred_trips_for_rows
from app.services.wait_classifier import update_wait_event
from app.services.ws_manager import manager


def live_vehicle_point(row: Telemetry, vehicle: Vehicle, driver: Driver | None) -> dict[str, Any] | None:
    if row.lat is None or row.lng is None or row.lat == 0 or row.lng == 0:
        return None
    if not row.driver_id or not driver:
        return None
    return {
        "driver_id": row.driver_id,
        "driver_code": driver.driver_code,
        "vehicle_id": row.vehicle_id,
        "fleet_id": vehicle.fleet_id,
        "lat": row.lat,
        "lng": row.lng,
        "soc": row.soc,
        "speed": row.speed,
        "recorded_at": row.recorded_at.isoformat(),
    }


def default_fleet_id(db: Session, user: User | None = None) -> str:
    if user and user.fleet_id:
        return user.fleet_id
    fleet = db.query(Fleet).order_by(Fleet.created_at).first()
    if not fleet:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fleet exists for telemetry ingest")
    return fleet.id


def _get_or_create_driver(db: Session, fleet_id: str, driver_code: str | None, *, vehicle_proxy: bool = False) -> Driver | None:
    if not driver_code:
        return None
    driver = db.query(Driver).filter(Driver.driver_code == str(driver_code)).first()
    if driver:
        if driver.fleet_id != fleet_id:
            raise HTTPException(403, "Driver belongs to another fleet")
        return driver
    driver = Driver(
        fleet_id=fleet_id,
        driver_code=str(driver_code),
        full_name=f"Vehicle Profile {driver_code}" if vehicle_proxy else f"Evify Driver {driver_code}",
        style_label="Moderate",
    )
    db.add(driver)
    db.flush()
    return driver


def ingest_evify_payload(
    db: Session,
    payload: dict[str, Any],
    *,
    user: User | None = None,
    commit: bool = True,
) -> tuple[Telemetry, Any | None]:
    latched_known_vehicle = latch_reported_fault(db, payload, user=user)
    normalized = validate_core_inputs(payload)
    if not normalized["vehicle_code"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Evify vehicle registration")

    fleet_id = default_fleet_id(db, user)
    vehicle = db.query(Vehicle).filter(Vehicle.vehicle_code == normalized["vehicle_code"]).first()
    if not vehicle:
        vehicle = Vehicle(fleet_id=fleet_id, vehicle_code=normalized["vehicle_code"])
        db.add(vehicle)
        db.flush()
    if user and user.role == "fleet_operator" and vehicle.fleet_id != user.fleet_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vehicle belongs to another fleet")

    if not latched_known_vehicle:
        latch_reported_fault(db, payload, user=user, vehicle=vehicle, commit=False)
    driver_code = normalized.get("driver_code") or normalized["vehicle_code"]
    driver = _get_or_create_driver(db, vehicle.fleet_id, driver_code, vehicle_proxy=not bool(normalized.get("driver_code")))
    existing = (
        db.query(Telemetry)
        .filter(Telemetry.vehicle_id == vehicle.id, Telemetry.recorded_at == normalized["recorded_at"])
        .first()
    )
    if existing:
        return existing, None

    prev = (
        db.query(Telemetry)
        .filter(Telemetry.vehicle_id == vehicle.id)
        .order_by(desc(Telemetry.recorded_at))
        .first()
    )
    derived = compute_derived_fields(
        soc=normalized["soc"],
        battery_voltage=normalized["battery_voltage"],
        current=normalized["current"],
        temp_max=normalized["temp_max"],
        prev_temp_max=prev.temp_max if prev else None,
        cycle_count=normalized["cycle_count"],
        soh=normalized["soh"],
        recorded_at=normalized["recorded_at"],
    )
    row = Telemetry(
        vehicle_id=vehicle.id,
        driver_id=driver.id if driver else None,
        **{k: v for k, v in normalized.items() if k not in {"vehicle_code", "driver_code"}},
        **derived,
    )
    db.add(row)
    db.flush()
    update_inferred_trip(db, row)
    update_wait_event(db, row)
    if commit:
        record_soc_rise_charging_event(db, row, prev)

    alert = maybe_create_charging_alert(db, row) or maybe_create_driver_risk_alert(db, row)
    if commit:
        db.commit()
        db.refresh(row)
        if alert:
            db.refresh(alert)
        point = live_vehicle_point(row, vehicle, driver)
        if point:
            manager.schedule_vehicle_point_publish(point, get_settings().redis_url)
    return row, alert


def ingest_evify_payloads_bulk(
    db: Session,
    payloads: list[dict[str, Any]],
    *,
    user: User | None = None,
) -> list[Telemetry]:
    latched_known_vehicles = [latch_reported_fault(db, payload, user=user) for payload in payloads]
    normalized_rows = [validate_core_inputs(payload) for payload in payloads]
    missing_vehicle = next((row for row in normalized_rows if not row["vehicle_code"]), None)
    if missing_vehicle is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Evify vehicle registration")

    fleet_id = default_fleet_id(db, user)
    vehicle_codes = {str(row["vehicle_code"]) for row in normalized_rows}
    vehicles = {
        vehicle.vehicle_code: vehicle
        for vehicle in db.query(Vehicle).filter(Vehicle.vehicle_code.in_(vehicle_codes)).all()
    }
    for vehicle_code in sorted(vehicle_codes):
        if vehicle_code not in vehicles:
            vehicle = Vehicle(fleet_id=fleet_id, vehicle_code=vehicle_code)
            db.add(vehicle)
            db.flush()
            vehicles[vehicle_code] = vehicle
    if user and user.role == "fleet_operator":
        foreign = next((vehicle for vehicle in vehicles.values() if vehicle.fleet_id != user.fleet_id), None)
        if foreign:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vehicle belongs to another fleet")

    driver_codes = {str(row.get("driver_code") or row["vehicle_code"]) for row in normalized_rows}
    drivers = {
        driver.driver_code: driver
        for driver in db.query(Driver).filter(Driver.driver_code.in_(driver_codes)).all()
    }
    for normalized in normalized_rows:
        code = str(normalized.get("driver_code") or normalized["vehicle_code"])
        driver = drivers.get(code)
        if driver and driver.fleet_id != vehicles[str(normalized["vehicle_code"])].fleet_id:
            raise HTTPException(403, "Driver belongs to another fleet")
    for driver_code in sorted(driver_codes):
        if driver_code in drivers:
            continue
        vehicle_proxy = not any(str(row.get("driver_code") or "") == driver_code for row in normalized_rows)
        driver = Driver(
            fleet_id=fleet_id,
            driver_code=driver_code,
            full_name=f"Vehicle Profile {driver_code}" if vehicle_proxy else f"Evify Driver {driver_code}",
            style_label="Moderate",
        )
        db.add(driver)
        db.flush()
        drivers[driver_code] = driver

    vehicle_ids = [vehicle.id for vehicle in vehicles.values()]
    latest_subquery = (
        db.query(Telemetry.vehicle_id, func.max(Telemetry.recorded_at).label("recorded_at"))
        .filter(Telemetry.vehicle_id.in_(vehicle_ids))
        .group_by(Telemetry.vehicle_id)
        .subquery()
    )
    previous_by_vehicle = {
        row.vehicle_id: row
        for row in (
            db.query(Telemetry)
            .join(
                latest_subquery,
                and_(
                    Telemetry.vehicle_id == latest_subquery.c.vehicle_id,
                    Telemetry.recorded_at == latest_subquery.c.recorded_at,
                ),
            )
            .all()
        )
    }

    keys = [
        (vehicles[str(row["vehicle_code"])].id, row["recorded_at"])
        for row in normalized_rows
    ]
    existing_by_key = {}
    if keys:
        existing_by_key = {
            (row.vehicle_id, row.recorded_at): row
            for row in db.query(Telemetry).filter(tuple_(Telemetry.vehicle_id, Telemetry.recorded_at).in_(keys)).all()
        }

    result_rows: list[Telemetry] = []
    new_rows: list[Telemetry] = []
    created_by_key: dict[tuple[str, Any], Telemetry] = {}
    entries = zip(normalized_rows, payloads, latched_known_vehicles)
    for normalized, payload, latched_known_vehicle in sorted(
        entries, key=lambda entry: (str(entry[0]["vehicle_code"]), entry[0]["recorded_at"])
    ):
        vehicle = vehicles[str(normalized["vehicle_code"])]
        if not latched_known_vehicle:
            latch_reported_fault(db, payload, user=user, vehicle=vehicle, commit=False)
        key = (vehicle.id, normalized["recorded_at"])
        existing = existing_by_key.get(key) or created_by_key.get(key)
        if existing:
            result_rows.append(existing)
            continue

        driver_code = str(normalized.get("driver_code") or normalized["vehicle_code"])
        driver = drivers[driver_code]
        prev = previous_by_vehicle.get(vehicle.id)
        derived = compute_derived_fields(
            soc=normalized["soc"],
            battery_voltage=normalized["battery_voltage"],
            current=normalized["current"],
            temp_max=normalized["temp_max"],
            prev_temp_max=prev.temp_max if prev else None,
            cycle_count=normalized["cycle_count"],
            soh=normalized["soh"],
            recorded_at=normalized["recorded_at"],
        )
        row = Telemetry(
            vehicle_id=vehicle.id,
            driver_id=driver.id,
            **{k: v for k, v in normalized.items() if k not in {"vehicle_code", "driver_code"}},
            **derived,
        )
        db.add(row)
        result_rows.append(row)
        new_rows.append(row)
        created_by_key[key] = row
        previous_by_vehicle[vehicle.id] = row

    db.flush()
    update_inferred_trips_for_rows(db, new_rows, update_personal_factor=False)
    latest_by_vehicle: dict[str, Telemetry] = {}
    for row in new_rows:
        current = latest_by_vehicle.get(row.vehicle_id)
        if current is None or row.recorded_at > current.recorded_at:
            latest_by_vehicle[row.vehicle_id] = row
    for row in latest_by_vehicle.values():
        update_wait_event(db, row)
        maybe_create_charging_alert(db, row) or maybe_create_driver_risk_alert(db, row)
    return result_rows


def _frame_timestamp(payload: dict[str, Any]):
    return payload.get("eventTime") or payload.get("event_time") or payload.get("DateTimeOfLog") or payload.get("time")


def _fault_signals(fault_active: bool, temperature: float | None) -> tuple[bool, float | None]:
    hot_temperature = (
        float(temperature) if temperature is not None and temperature >= get_settings().supervisor_hot_battery_c
        else None
    )
    return fault_active, hot_temperature


def _fault_observation(payload: dict[str, Any], signals: tuple[bool, float | None]) -> tuple[str, datetime | None]:
    fault_active, hot_temperature = signals
    identity: dict[str, Any] = {"version": 2, "fault_active": fault_active, "hot_temperature_c": hot_temperature}
    observed_at = None
    for source_time in (payload.get("bms_observed_at"), _frame_timestamp(payload)):
        try:
            observed_at = parse_time(source_time)
        except (TypeError, ValueError):
            continue
        identity["observed_at"] = observed_at.isoformat(timespec="microseconds")
        break
    if observed_at is None:
        # Untimed malformed packets have no normalized source observation to bind.
        identity["untimed_frame"] = payload
    serialized = json.dumps(identity, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(serialized.encode()).hexdigest(), observed_at


def _sample_predates_clearance():
    # A backdated frame or a timestamp tied with inspection cannot prove what was reviewed.
    return and_(
        Telemetry.recorded_at < Vehicle.safety_reviewed_at,
        Telemetry.created_at < Vehicle.safety_reviewed_at,
    )


def _matches_previously_reviewed_frame(db, vehicle, payload, key):
    if vehicle.safety_reviewed_at is None:
        return False
    try:
        recorded_at = parse_time(_frame_timestamp(payload))
    except (TypeError, ValueError):
        return False
    if recorded_at >= vehicle.safety_reviewed_at:
        return False
    recorded = (
        db.query(Telemetry).join(Vehicle, Telemetry.vehicle_id == Vehicle.id)
        .filter(Telemetry.vehicle_id == vehicle.id, Telemetry.recorded_at == recorded_at, _sample_predates_clearance())
        .first()
    )
    if recorded is None:
        return False
    quality = recorded.input_quality or {}
    signals = _fault_signals(quality.get("bms_fault_active") is True, recorded.temp_max)
    if signals == (False, None):
        return False
    observed = {"eventTime": recorded.recorded_at, "bms_observed_at": quality.get("bms_observed_at")}
    return _fault_observation(observed, signals)[0] == key


def _matches_timestamp_only_fault(db, claim, observed_at, signals, reason):
    if claim.reason != reason:
        return False
    settings = get_settings()
    skew = timedelta(seconds=settings.supervisor_clock_skew_seconds)
    lookback = timedelta(seconds=settings.supervisor_anchor_max_age_seconds)
    bms_time = Telemetry.input_quality["bms_observed_at"].as_string()
    limit = 64
    unreviewed_claim = and_(
        Vehicle.safety_hold_reason.is_not(None),
        or_(Vehicle.safety_reviewed_at.is_(None), Vehicle.safety_reviewed_at < claim.latched_at),
    )
    # Only the most recent latch and clearance are retained on the vehicle. A
    # later review cannot establish when an older, superseded claim was cleared.
    reviewed_claim = and_(
        Vehicle.safety_hold_reason.is_(None),
        Vehicle.safety_hold_at == claim.latched_at,
        Vehicle.safety_reviewed_at > claim.latched_at,
        _sample_predates_clearance(),
    )
    # Old claims stored the BMS time and server receipt, but not the frame's
    # transport timestamp. Use the vehicle/time index in bounded windows
    # around those original times, never around the retransmission.
    recorded = (
        db.query(Telemetry.temp_max, Telemetry.input_quality)
        .join(Vehicle, Telemetry.vehicle_id == Vehicle.id)
        .filter(
            Telemetry.vehicle_id == claim.vehicle_id,
            or_(unreviewed_claim, reviewed_claim),
            or_(
                Telemetry.recorded_at.between(observed_at - skew, observed_at + lookback),
                Telemetry.recorded_at.between(claim.latched_at - lookback, claim.latched_at + skew),
            ),
            Telemetry.created_at <= claim.latched_at + lookback,
            or_(
                bms_time == observed_at.isoformat() + "Z",
                and_(bms_time.is_(None), Telemetry.recorded_at == observed_at),
            ),
        )
        .order_by(Telemetry.recorded_at)
        .limit(limit + 1)
        .all()
    )
    if len(recorded) > limit:
        return False
    known = set()
    for temperature, quality in recorded:
        original_signals = _fault_signals((quality or {}).get("bms_fault_active") is True, temperature)
        original_active, original_heat = original_signals
        if reason == "reported_battery_fault" and original_active:
            known.add(original_signals)
        elif reason == "hot_battery" and not original_active and original_heat is not None:
            known.add(original_signals)
    return known == {signals}


def _fault_already_recorded(db, vehicle, payload, key, observed_at, signals, reason):
    if observed_at is not None:
        legacy_key = "timestamp:" + observed_at.isoformat(timespec="microseconds")
        legacy_claim = db.get(VehicleSafetyFaultEvent, (vehicle.id, legacy_key))
        if legacy_claim is not None:
            return _matches_timestamp_only_fault(db, legacy_claim, observed_at, signals, reason)
    return _matches_previously_reviewed_frame(db, vehicle, payload, key)


def latch_reported_fault(db, payload, *, user=None, vehicle=None, commit=True):
    """Latch a known fault once, even if the rest of its frame cannot be ingested."""
    from app.services.evify_adapter import _can_dict, _selected_temp_max, observed_bool
    from app.services.prediction_supervisor import utcnow

    temperature = _selected_temp_max(payload, _can_dict(payload))
    fault = observed_bool(payload.get("bms_fault_active")) is True
    signals = _fault_signals(fault, temperature)
    if signals == (False, None):
        return False
    if vehicle is None:
        code = payload.get("RegNo") or payload.get("VehicleId") or payload.get("vehicle_id") or payload.get("vehicleCode")
        vehicle = db.query(Vehicle).filter(Vehicle.vehicle_code == code).first()
        if vehicle is None:
            return False
    if user and user.role != "trickee_admin" and vehicle.fleet_id != user.fleet_id:
        raise HTTPException(403, "Vehicle belongs to another fleet")

    key, observed_at = _fault_observation(payload, signals)
    latched_at = utcnow()
    reason = "reported_battery_fault" if fault else "hot_battery"
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    claimed = db.execute(
        insert(VehicleSafetyFaultEvent).values(
            vehicle_id=vehicle.id, observation_key=key, observed_at=observed_at,
            latched_at=latched_at, reason=reason,
        ).on_conflict_do_nothing(index_elements=["vehicle_id", "observation_key"])
        .returning(VehicleSafetyFaultEvent.observation_key)
    ).scalar()
    if claimed is not None and not _fault_already_recorded(
        db, vehicle, payload, key, observed_at, signals, reason
    ):
        # A delayed concurrent transaction must not move the last latch backward.
        db.execute(
            update(Vehicle).where(Vehicle.id == vehicle.id).values(
                safety_hold_reason=reason,
                safety_hold_at=case(
                    (
                        Vehicle.safety_hold_at.is_(None) | (Vehicle.safety_hold_at < latched_at),
                        latched_at,
                    ),
                    else_=Vehicle.safety_hold_at,
                ),
                safety_revision=Vehicle.safety_revision + 1,
            ),
            execution_options={"synchronize_session": False},
        )
    if commit and claimed is not None:
        db.commit()
    return True
