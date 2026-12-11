"""Commit narrow fault facts independently of a subsequently rejected frame."""
from fastapi import HTTPException
from sqlalchemy import text

from app.config import get_settings
from app.services.evify_adapter import _can_dict, _selected_temp_max, observed_bool, parse_time
from app.services.fault_observation import fault_observation, frame_timestamp
from app.services.serving_access import copy_scope, scoped_session


def record_bridge_faults(db, payloads):
    settings = get_settings()
    facts = []
    for payload in payloads:
        fault = observed_bool(payload.get("bms_fault_active")) is True
        temperature = _selected_temp_max(payload, _can_dict(payload))
        heat = float(temperature) if temperature is not None and temperature >= settings.supervisor_hot_battery_c else None
        if not fault and heat is None:
            continue
        key, observed = fault_observation(payload, (fault, heat))
        try:
            frame = parse_time(frame_timestamp(payload))
        except (TypeError, ValueError):
            frame = None
        code = payload.get("RegNo") or payload.get("VehicleId") or payload.get("vehicle_id") or payload.get("vehicleCode")
        facts.append(dict(code=str(code or ""), key=key, observed=observed, frame=frame, fault=fault, heat=heat,
                          hot_limit=settings.supervisor_hot_battery_c, lookback=settings.supervisor_anchor_max_age_seconds,
                          skew=settings.supervisor_clock_skew_seconds))
    if not facts:
        return
    scope = copy_scope(db)
    if not scope or not scope.actor or db.get_bind().dialect.name != "postgresql":
        raise HTTPException(503, "Durable fault capture is unavailable")
    if db.new or db.dirty or db.deleted:
        raise HTTPException(503, "Fault capture must precede ordinary writes")
    # Authentication may retain a read transaction. Release its connection
    # before borrowing the durable capture session, even in a one-slot pool.
    if db.in_transaction():
        # ORM collections are empty after flush, and raw DML bypasses them.
        # A PostgreSQL write/row-lock transaction has a permanent XID: reject
        # conservatively without committing or rolling back the caller's work.
        if db.connection().exec_driver_sql("SELECT pg_catalog.pg_current_xact_id_if_assigned()").scalar() is not None:
            raise HTTPException(503, "Fault capture requires a read-only entry transaction")
        db.rollback()
    denied = False
    # One separate transaction commits accepted facts before ordinary validation.
    # An invalid/foreign row cannot roll back valid faults in the same bulk.
    with scoped_session(db.get_bind(), scope) as capture:
        for fact in facts:
            accepted = capture.scalar(text("SELECT serving_bridge_fault(:code,:key,:observed,:frame,:fault,:heat,:hot_limit,:lookback,:skew)"), fact)
            denied = denied or not accepted
        capture.commit()
        from app.services.operational_invalidation import publish_after_commit
        publish_after_commit(capture,codes=[fact['code'] for fact in facts])
    if denied:
        raise HTTPException(403, "Fault observation could not be acknowledged")
