"""Minimal negative operational events. Durable vehicle revisions are the replay source."""

from datetime import datetime, timezone
from sqlalchemy import text

WIRE_KEYS = {
    "version",
    "vehicle_id",
    "driver_id",
    "safety_revision",
    "reason",
    "source_observed_at",
    "accepted_at",
    "published_at",
    "time_provenance",
    "delivery_kind",
    "invalidate",
}


def wire(event):
    value = {k: event.get(k) for k in WIRE_KEYS}
    value["version"] = 1
    value["invalidate"] = True
    value["time_provenance"] = {
        "accepted_at": "server_utc",
        "published_at": "server_utc",
        "source_observed_at": "reported_bms_unverified"
        if value["source_observed_at"]
        else "unknown",
        "source_uncertainty_ms": None,
    }
    if value["reason"] not in (
        "battery_fault_requires_review",
        "current_status_required",
    ):
        value["reason"] = "current_status_required"
    return value


def current(db, *, codes=None, user=None):
    if db.get_bind().dialect.name == "postgresql":
        # Historical/unprovisioned schemas have no stream projection. They must
        # retain the durable latch without acquiring a new serving capability.
        if (
            db.scalar(text("SELECT to_regprocedure('serving_fault_updates(text[])')"))
            is None
        ):
            return []
        return (
            db.scalar(text("SELECT serving_fault_updates(:codes)"), {"codes": codes})
            or []
        )
    from app.models import Vehicle, Telemetry, VehicleSafetyFaultEvent
    from app.services.serving_access import copy_scope
    from app.models import User

    scope = copy_scope(db)
    u = user or (db.get(User, scope.actor) if scope else None)
    query = db.query(Vehicle).filter(Vehicle.safety_revision > 0)
    if codes is not None:
        query = query.filter(Vehicle.vehicle_code.in_(codes))
    events = []
    for v in query.limit(1000):
        row = (
            db.query(Telemetry)
            .filter(Telemetry.vehicle_id == v.id)
            .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc())
            .first()
        )
        if not row or not row.driver_id:
            continue
        if u and not (
            u.is_active
            and u.deleted_at is None
            and (
                u.role == "trickee_admin"
                or u.role == "fleet_operator"
                and u.fleet_id == v.fleet_id
                or u.role == "driver"
                and u.driver_id == row.driver_id
            )
        ):
            continue
        fault = (
            db.query(VehicleSafetyFaultEvent)
            .filter(VehicleSafetyFaultEvent.vehicle_id == v.id)
            .order_by(VehicleSafetyFaultEvent.latched_at.desc())
            .first()
        )
        accepted = v.safety_hold_at if v.safety_hold_reason else v.safety_reviewed_at
        events.append(
            dict(
                version=1,
                vehicle_id=v.id,
                driver_id=row.driver_id,
                fleet_id=v.fleet_id,
                safety_revision=v.safety_revision,
                reason="battery_fault_requires_review"
                if v.safety_hold_reason
                else "current_status_required",
                source_observed_at=fault.observed_at.isoformat() + "Z"
                if fault and fault.observed_at
                else None,
                accepted_at=accepted.isoformat() + "Z" if accepted else None,
                time_provenance={
                    "accepted_at": "server_utc",
                    "published_at": "server_utc",
                    "source_observed_at": "unknown",
                    "source_uncertainty_ms": None,
                },
                delivery_kind="snapshot_replay",
                invalidate=True,
            )
        )
    return events


def publish_after_commit(db, *, codes=None):
    from app.config import get_settings
    from app.services.ws_manager import manager

    for event in current(db, codes=codes):
        event["published_at"] = datetime.now(timezone.utc).isoformat()
        event["delivery_kind"] = "durable_latch_publish"
        manager.schedule_operational_invalidation(event, get_settings().redis_url)
