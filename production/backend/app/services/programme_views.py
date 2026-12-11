"""Read-only local-month aggregation over immutable postings."""

from calendar import monthrange
from datetime import timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import select, func, text
from app.models.programmes import (
    ProgrammeEntry as Entry,
    ProgrammeTrip as Trip,
    ProgrammeWallet,
    ServiceRecord,
)
from app.services.rewards import current_policy
from app.services.maintenance import routine
from app.services.finance_ingest import digest
from app.services.driving_score import driving_score


def owned(model, scope):
    return select(model).filter_by(
        partner_id=scope.partner_id,
        asset_id=scope.asset_id,
        beneficiary_id=scope.beneficiary_id,
        driver_id=scope.driver_id,
    )


def month_end(month):
    if month.day != 1:
        raise HTTPException(422, "Use first local date of month")
    return month.replace(day=monthrange(month.year, month.month)[1])


def totals(db, sc, month, at=None):
    end = month_end(month)
    if db.get_bind().dialect.name == "postgresql":
        if at is None:
            # Align the current aggregate and cutoff to this statement's MVCC snapshot.
            at, values = db.execute(
                text("""SELECT cutoff,programme_monthly(:month,cutoff)
                FROM (SELECT timezone('UTC',statement_timestamp()) cutoff) stamp"""),
                dict(month=month),
            ).one()
        else:
            values = db.scalar(
                text("SELECT programme_monthly(:month,:at)"), dict(month=month, at=at)
            )
        if not values:
            raise HTTPException(404, "Programme scope unavailable")
        return monthly_result(month, at, **values)
    from app.models.programmes import ProgrammeLegacyPosting, ProgrammeTrackingStart
    from app.services.financial_planner import instant

    if at is None:
        at = instant(None)

    q = (
        owned(Entry, sc)
        .outerjoin(ProgrammeLegacyPosting, ProgrammeLegacyPosting.entry_id == Entry.id)
        .where(
            Entry.day.between(month, month_end(month)),
            func.coalesce(ProgrammeLegacyPosting.posted_at, Entry.created_at) <= at,
            Entry.kind.in_(["trip", "trip_reversal"]),
        )
        .order_by(Entry.created_at, Entry.id)
    )
    eligible = missing = braking = accel = good = 0
    km = fuel = grid = avoided = Decimal(0)
    moving = 0.0
    ids = []
    for row in db.scalars(q):
        ids.append(row.id)
        sign = -1 if row.reversal_of else 1
        p = row.payload
        if not p["counted"]:
            continue
        c = p["carbon"]
        km += sign * Decimal(c.get("known_km") or "0")
        if c["state"] == "available":
            eligible += sign
            fuel += sign * Decimal(c["fuel_kg_co2"])
            grid += sign * Decimal(c["grid_kg_co2"])
            avoided += row.avoided
        else:
            missing += sign
        s = p["safety"]
        if s["state"] == "available":
            good += sign
            moving += sign * s["moving_seconds"]
            braking += sign * s["braking_events"]
            accel += sign * s["acceleration_events"]
    from datetime import datetime, time, timedelta
    from zoneinfo import ZoneInfo
    from app.models.programmes import ProgrammePendingWindow as W

    zone = ZoneInfo(sc.timezone)
    lo = (
        datetime.combine(month, time.min, zone)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    hi = (
        datetime.combine(end + timedelta(days=1), time.min, zone)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    from sqlalchemy import case, distinct

    pending, through = db.execute(
        select(
            func.count(
                distinct(
                    case(((W.cleared_at.is_(None)) | (W.cleared_at > at), W.job_id))
                )
            ),
            func.max(case((W.cleared_at <= at, W.cleared_at))),
        )
        .join(Trip, Trip.job_id == W.job_id)
        .where(
            Trip.partner_id == sc.partner_id,
            Trip.asset_id == sc.asset_id,
            Trip.beneficiary_id == sc.beneficiary_id,
            Trip.driver_id == sc.driver_id,
            W.accounting_at >= lo,
            W.accounting_at < hi,
            W.known_from <= at,
        )
    ).one()
    return monthly_result(
        month,
        at,
        eligible,
        missing,
        km,
        fuel,
        grid,
        avoided,
        good,
        moving,
        braking,
        accel,
        digest(ids),
        pending,
        through,
        db.get(ProgrammeTrackingStart, 1).started_at <= at,
    )


def monthly_result(
    month,
    at,
    eligible,
    missing,
    km,
    fuel,
    grid,
    avoided,
    good,
    moving,
    braking,
    accel,
    evidence_digest,
    pending,
    source_through,
    tracked,
):
    return dict(
        month=month,
        as_of=at.replace(tzinfo=timezone.utc),
        pending_trips=pending if tracked else None,
        source_through=source_through,
        coverage_basis="as_known_at_cutoff" if tracked else "posting_history_only",
        state="historical_coverage_unknown"
        if not tracked
        else "pending"
        if pending
        else "partial"
        if eligible and missing
        else "available"
        if eligible
        else "insufficient_data",
        eligible_trips=eligible,
        missing_trips=missing,
        known_km=str(km),
        fuel_kg_co2=str(fuel),
        grid_kg_co2=str(grid),
        avoided_kg_co2=str(avoided),
        unit="kgCO2",
        scope="comparable fuel tailpipe minus India grid generation",
        provenance="pilot_comparison_with_demo_assumptions",
        evidence_digest=evidence_digest,
    ), dict(
        state="available" if good else "insufficient_data",
        eligible_trips=good,
        moving_seconds=moving,
        braking_events=braking,
        acceleration_events=accel,
        events_per_hour=round((braking + accel) * 3600 / moving, 4)
        if moving > 0
        else None,
        overspeed="unavailable",
        driving_score=driving_score(
            braking,accel,moving,good,qualified=bool(tracked and not pending and good and good*5>=4*(eligible+missing)),provenance='qualified_programme_trips'),
    )


def services(db, sc):
    if not sc.active_assignment or not sc.vehicle_id:
        return []
    return list(
        db.scalars(
            select(ServiceRecord)
            .filter_by(vehicle_id=sc.vehicle_id)
            .order_by(
                ServiceRecord.serviced_on.desc(),
                ServiceRecord.revision.desc(),
                ServiceRecord.id,
            )
        )
    )


def effective_services(rows):
    heads = {}
    first = {}
    for r in rows:
        if r.record_key not in heads or r.revision > heads[r.record_key].revision:
            heads[r.record_key] = r
        if r.record_key not in first or r.revision < first[r.record_key].revision:
            first[r.record_key] = r
    return sorted(
        (r for r in heads.values() if not r.is_void),
        key=lambda r: (
            r.serviced_on,
            first[r.record_key].created_at,
            first[r.record_key].id,
        ),
        reverse=True,
    )


VEHICLE_QUERY = """SELECT v.safety_hold_reason,v.safety_hold_at,v.safety_revision FROM vehicles v WHERE v.id=:vehicle
              AND v.is_active AND v.deleted_at IS NULL"""
HEALTH_QUERY = """SELECT t.recorded_at,t.input_quality,t.temp_max,t.soh FROM telemetry t
    WHERE t.vehicle_id=:vehicle ORDER BY t.recorded_at DESC LIMIT 20"""


def health_window(db, sc, now):
    import json
    from types import SimpleNamespace
    from app.services.prediction_supervisor import (
        bms_observation_time,
        trusted,
        timestamp,
        finite,
    )
    from app.config import get_settings

    pg = db.get_bind().dialect.name == "postgresql"
    params = {"vehicle": sc.vehicle_id}
    raw = (
        db.scalars(text("SELECT * FROM programme_health(:vehicle)"), params)
        if pg
        else db.execute(text(HEALTH_QUERY), params).mappings()
    )
    rows = []
    for row in raw:
        fields = dict(row)
        if isinstance(fields["input_quality"], str):
            fields["input_quality"] = json.loads(fields["input_quality"])
        rows.append(SimpleNamespace(**fields))
    settings = get_settings()
    fault = next(
        (
            r
            for r in rows
            if (r.input_quality or {}).get("bms_fault_active") is True
            or finite(r.temp_max)
            and r.temp_max >= settings.supervisor_hot_battery_c
        ),
        None,
    )
    health = dict(state="unknown", observed_at=None)
    if rows:
        r = rows[0]
        at = bms_observation_time(r)
        if (
            trusted(r)
            and "soh" in r.input_quality.get("observed_fields", [])
            and at is not None
            and 0 <= (now - at).total_seconds() <= settings.supervisor_max_age_seconds
            and 0
            <= (now - timestamp(r.recorded_at)).total_seconds()
            <= settings.supervisor_max_age_seconds
            and finite(r.soh)
            and 0 < r.soh <= 100
        ):
            health = dict(
                state="observed",
                soh_percent=r.soh,
                observed_at=at.isoformat() + "Z",
                provenance="evify_bms_reported",
            )
    return health, fault.recorded_at if fault else None


def asset_status(db, sc, today, now):
    if db.get_bind().dialect.name == "postgresql":
        row = db.scalar(text("SELECT programme_service_schedule()")) or {}
        pid = row.pop("policy_id", None)
        status = row or dict(state="unknown", next_odometer_km=None, next_date=None)
        return maintenance_view(status, pid, condition(db, sc, now))
    policy = current_policy(db, sc, now)
    settings = policy.settings if policy else None
    records = effective_services(services(db, sc))
    baseline = next(
        (r for r in records if r.service_type in {"routine", "commissioning"}), None
    )
    # A service-date odometer is contemporaneous only on that date.
    odo = max(
        (
            r.odometer_km
            for r in records
            if r.serviced_on == today and r.odometer_km is not None
        ),
        default=None,
    )
    status = routine(
        baseline.serviced_on if baseline and settings else None,
        baseline.odometer_km if baseline and settings else None,
        today,
        odo,
        settings["service_days"] if settings else 0,
        settings["service_km"] if settings else 0,
    )
    return maintenance_view(
        status, policy.id if policy else None, condition(db, sc, now)
    )


def condition(db, sc, now):

    health = {"state": "unknown", "observed_at": None}
    vehicle = None
    fault_at = None
    if sc.active_assignment and sc.vehicle_id:
        if db.get_bind().dialect.name == "postgresql":
            vehicle = db.scalar(text("SELECT programme_condition()"))
            if vehicle and vehicle["active"]:
                from app.config import get_settings

                settings = get_settings()
                if (
                    vehicle["hot_threshold"] != settings.supervisor_hot_battery_c
                    or vehicle["age_limit"] != settings.supervisor_max_age_seconds
                ):
                    # A mismatched provisioner cannot qualify present condition.
                    return (
                        vehicle if vehicle["safety_hold_reason"] else None,
                        health,
                        None,
                    )
                fault_at = vehicle.get("fault_at")
                if vehicle.get("observed_soh") is not None:
                    health = dict(
                        state="observed",
                        soh_percent=vehicle["observed_soh"],
                        observed_at=vehicle["observed_at"] + "Z",
                        provenance="evify_bms_reported",
                    )
            else:
                vehicle = None
        else:
            vehicle = (
                db.execute(text(VEHICLE_QUERY), dict(vehicle=sc.vehicle_id))
                .mappings()
                .first()
            )
            if vehicle:
                health, fault_at = health_window(db, sc, now)
    return vehicle, health, fault_at


def maintenance_view(status, policy_id, observations):
    vehicle, health, fault_at = observations
    fault = (vehicle and vehicle["safety_hold_reason"]) or (
        "battery_fault_requires_review" if fault_at else None
    )
    state = "fault" if fault else status["state"] if vehicle else "unknown"
    return dict(
        state=state,
        routine=status,
        policy_id=policy_id,
        provenance="generic_demo_not_oem" if policy_id else None,
        service_action={
            "fault": "Use authorized safety review",
            "unknown": "Verify service and odometer",
            "current": "Continue scheduled service",
            "due": "Schedule service",
            "overdue": "Arrange service now",
        }[state],
        health=health,
        safety=dict(
            hold=bool(fault),
            revision=vehicle["safety_revision"] if vehicle else None,
            reason=fault or None,
            observed_at=(vehicle["safety_hold_at"] or fault_at) if vehicle else None,
        ),
    )


def summary(db, sc, month, at, today, *, shared=False):
    carbon, safety = totals(db, sc, month, at)
    conditions = dict(
        partner_id=sc.partner_id,
        asset_id=sc.asset_id,
        beneficiary_id=sc.beneficiary_id,
        driver_id=sc.driver_id,
    )
    if db.get_bind().dialect.name == "postgresql":
        meta = db.scalar(text("SELECT programme_queue_status()"))
        pending, through = meta["pending"], meta["through"]
    else:
        pending = db.scalar(
            select(func.count()).select_from(Trip).filter_by(**conditions, pending=True)
        )
        through = db.scalar(
            select(func.max(Trip.source_through)).filter_by(**conditions)
        )
    result = dict(
        carbon=carbon,
        safety=safety,
        maintenance=asset_status(db, sc, today, at),
        pending_trips=pending,
        source_through=through,
    )
    if not shared:
        wallet = db.get(ProgrammeWallet, (sc.partner_id, sc.beneficiary_id))
        policy = current_policy(db, sc, at)
        result.update(
            rewards=dict(
                balance=wallet.balance if wallet else 0,
                benefits=[
                    dict(
                        id="pilot_badge",
                        cost=policy.settings["badge_cost"],
                        provenance="noncash_demo",
                        inventory="unlimited_local",
                    )
                ]
                if policy
                else [],
            ),
            credit=dict(
                issuance_enabled=False, sales_enabled=False, registry_connected=False
            ),
        )
    return result


def page(rows, offset, limit, mapper):
    return dict(
        entries=[mapper(r) for r in rows[:limit]],
        next_offset=offset + limit if len(rows) > limit else None,
    )


def entry_view(r):
    return dict(
        id=r.id,
        subject=r.subject,
        kind=r.kind,
        day=r.day,
        posted_at=r.created_at,
        points=r.points,
        avoided_kg_co2=str(r.avoided),
        reversal_of=r.reversal_of,
        evidence=r.payload,
    )


def service_view(r):
    return dict(
        id=r.id,
        record_key=r.record_key,
        revision=r.revision,
        previous_id=r.previous_id,
        service_type=r.service_type,
        serviced_on=r.serviced_on,
        odometer_km=str(r.odometer_km) if r.odometer_km is not None else None,
        source=r.source,
        is_void=r.is_void,
    )
