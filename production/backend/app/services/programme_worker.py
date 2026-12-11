"""Finite, off-request source reconciliation. One locked generation is committed per job."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import select, text
from app.models.programmes import (
    ProgrammeTrip as Trip,
    ProgrammeEntry as Entry,
    ProgrammePolicy,
)
from app.services.programme_sources import source
from app.services.rewards import append, current_policy, lock_wallet
from app.services.carbon_accounting import avoided
from app.services.driving_safety import assess_speed
from app.services.finance_ingest import digest
from app.services.finance_energy import integrate_energy
from app.services.finance_economics import trip_distance
from app.services.planning_access import begin_sqlite_write


def calculate(db, item, now):
    identities = source(db, item, "identity")
    who = identities[0] if identities else None
    day = (
        (item.ended_at or item.started_at)
        .replace(tzinfo=timezone.utc)
        .astimezone(ZoneInfo(who.timezone if who else "UTC"))
        .date()
    )
    policy = (
        db.get(ProgrammePolicy, item.policy_id)
        if item.policy_id
        else current_policy(db, item, item.ended_at or item.started_at)
    )
    base = dict(
        day=str(day),
        policy_id=policy.id if policy else None,
        trip_id=item.trip_id,
        provenance="synthetic_demo_assumptions" if policy else "unconfigured",
        counted=bool(who and who.status == "completed"),
        safety={"state": "insufficient_data"},
        carbon={"state": "unavailable"},
        points=0,
    )
    if (
        not item.enrollment_verified
        or not who
        or not who.interval_verified
        or who.status != "completed"
        or who.enrollments != 1
        or who.overlapping
        or not who.ended_at
        or who.ended_at > now
        or not 0 < (who.ended_at - who.started_at).total_seconds() <= 86400
        or (who.user_id, who.driver_id, who.vehicle_id)
        != (item.beneficiary_id, item.driver_id, item.vehicle_id)
    ):
        return base | dict(reason="unavailable_trip_attribution")
    points = source(db, item, "points")
    safety = assess_speed(
        points if len(points) <= 30000 else [], who.started_at, who.ended_at
    )
    base["safety"] = safety
    if not policy:
        return base | dict(reason="programme_policy_missing")
    settings = policy.settings
    bill = source(db, item, "bill")
    statement = source(db, item, "statement")
    if (
        bill
        and bill[0].status in {"void", "voided", "cancelled", "refunded"}
        or statement
        and statement[0].command.get("is_void")
    ):
        return base | dict(reason="source_void", counted=False)
    if safety["state"] == "available" and safety["events_per_hour"] == 0:
        base["points"] = settings["award_points"]
    s = statement[0] if statement else None
    result = s.result if s else {}
    # Reintegrate actual telemetry; a superseded observed value from a saved statement cannot survive a correction.
    raw = source(db, item, "events")
    # Conflicting observations at one instant cannot support interpolation.
    times = {}
    invalid = set()
    for row in raw:
        if row.event_at in times and row.values != times[row.event_at].values:
            invalid.add(row.event_at)
        times[row.event_at] = row
    rows = [] if invalid or len(raw) > 30000 else list(times.values())
    observed = trip_distance(rows, who.started_at, who.ended_at)
    card = (result.get("rate_card") or {}).get("rates", {})
    values = integrate_energy(
        [vars(row) for row in rows],
        who.started_at,
        who.ended_at,
        card.get("positive_current", "unknown"),
    )
    km = observed
    distance_source = "finance_odometer" if km is not None else "unavailable"
    declared = s.command if s else {}
    if km is None and (
        declared.get("distance_km") is not None
        or result.get("distance_source") == "driver_reported"
    ):
        km = (
            declared.get("distance_km")
            if declared.get("distance_km") is not None
            else result.get("distance_km")
        )
        distance_source = "driver_reported"
    from decimal import Decimal, InvalidOperation

    if km is not None:
        try:
            distance = Decimal(str(km))
            if not distance.is_finite() or distance < 0:
                km = None
        except InvalidOperation:
            km = None
    energy = values["net_kwh"]
    energy_source = "telemetry_estimate" if energy is not None else "unavailable"
    if energy is None and declared.get("energy_kwh") is not None:
        energy = declared["energy_kwh"]
        energy_source = "driver_reported"
    if energy is None and result.get("energy_source") == "driver_reported":
        energy = result.get("energy_kwh")
        energy_source = "driver_reported"
    if (
        energy is None
        and km is not None
        and card.get("benchmark_wh_per_km") is not None
    ):
        try:
            wh = Decimal(str(card["benchmark_wh_per_km"]))
            if wh.is_finite() and wh > 0:
                energy = wh * Decimal(str(km)) / 1000
                energy_source = "rate_card_model"
        except InvalidOperation:
            pass
    meter = source(db, item, "meter")
    boundary = "battery"
    if meter and not meter[0].is_void:
        energy = meter[0].wall_kwh
        energy_source = "driver_declared_dedicated_wall_meter"
        boundary = "wall"
        base["meter_revision_id"] = meter[0].id
    # A stationary comparison requires actual distance and independent energy evidence.
    comparable_km = (
        None
        if km is not None
        and Decimal(str(km)) == 0
        and (
            distance_source != "finance_odometer" or energy_source == "rate_card_model"
        )
        else km
    )
    carbon = avoided(
        comparable_km,
        energy,
        boundary,
        settings["fuel"],
        settings["km_per_litre"],
        settings["efficiency"],
    )
    base["carbon"] = carbon | dict(
        energy_source=energy_source,
        distance_source=distance_source,
        known_km=str(km) if km is not None else None,
    )
    base["evidence"] = dict(
        statement_id=s.id if s else None,
        statement_revision=s.revision if s else None,
        speed_digest=digest(
            [
                (
                    p.captured_at,
                    p.received_at,
                    str(p.speed_mps),
                    str(p.accuracy_m),
                    p.source,
                )
                for p in points
            ]
        ),
        event_digest=digest([r.id for r in raw]),
        started_at=who.started_at.isoformat(),
        ended_at=who.ended_at.isoformat(),
    )
    return base


def project(db, item, now):
    from datetime import date

    generation = item.generation
    result = calculate(db, item, now)
    fingerprint = digest(result)
    # Slow source reads never hold a PostgreSQL lock on the ingest marker.
    # Acquire the wallet first so a competing redemption cannot delay a GPS writer during calculation.
    wallet = lock_wallet(db, item.partner_id, item.beneficiary_id)
    if db.get_bind().dialect.name == "postgresql":
        item = db.scalar(
            select(Trip)
            .where(
                Trip.job_id == item.job_id,
                Trip.generation == generation,
                Trip.pending.is_(True),
            )
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        if item is None:
            return False
    # The reversal, replacement and closure of pending coverage share one logical posting instant.
    posted_at = (
        db.scalar(text("SELECT timezone('UTC',clock_timestamp())"))
        if db.get_bind().dialect.name == "postgresql"
        else datetime.now(timezone.utc).replace(tzinfo=None)
    )
    if item.digest != fingerprint:
        old = item.snapshot
        if old:
            previous = db.get(Entry, old["entry_id"])
            append(
                db,
                item,
                kind="trip_reversal",
                created_at=posted_at,
                action_id=f"reverse/{previous.id}",
                command_hash=fingerprint,
                subject=item.trip_id,
                day=previous.day,
                reversal_of=previous.id,
                points=-previous.points,
                avoided=-previous.avoided,
                payload=previous.payload,
            )
            wallet.balance -= previous.points
        entry = append(
            db,
            item,
            kind="trip",
            created_at=posted_at,
            action_id=f"trip/{item.job_id}/{item.generation}",
            command_hash=fingerprint,
            subject=item.trip_id,
            day=date.fromisoformat(result["day"]),
            points=result["points"],
            avoided=result["carbon"].get("avoided_kg_co2", "0"),
            payload=result,
        )
        wallet.balance += entry.points
        item.snapshot = result | dict(entry_id=entry.id)
        item.digest = fingerprint
        item.policy_id = result["policy_id"]
    item.source_through = posted_at
    item.pending = False
    item.processed = item.generation
    return True


def reconcile(db, partner_id, limit):
    if not 1 <= limit <= 1000:
        raise ValueError("Limit must be 1 to 1000")
    total = 0
    pg = db.get_bind().dialect.name == "postgresql"
    for _ in range(limit):
        try:
            if pg:
                if db.scalar(text("SELECT programme_worker_tenant()")) != partner_id:
                    raise PermissionError("Worker login tenant mismatch")
            else:
                begin_sqlite_write(db)
            item = db.scalar(
                select(Trip)
                .filter_by(partner_id=partner_id, pending=True)
                .order_by(Trip.job_id)
                .limit(1)
                .execution_options(populate_existing=True)
            )
            if not item:
                db.commit()
                break
            posted = project(db, item, datetime.now(timezone.utc).replace(tzinfo=None))
            db.commit()
            total += int(posted)
        except Exception:
            db.rollback()
            raise
    return total
