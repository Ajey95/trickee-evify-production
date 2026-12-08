from fastapi import HTTPException
from sqlalchemy import select
from app.models.programmes import ProgrammeEntry as Entry, ServiceRecord
from app.services.finance_ingest import digest
from app.services.programme_views import (
    services,
    effective_services,
    service_view,
    totals,
    owned,
)
from app.services.rewards import append, lock_wallet


def record_service(db, sc, actor, cmd, today):
    if not sc.active_assignment or not sc.vehicle_id:
        raise HTTPException(404, "Current vehicle assignment required")
    fingerprint = digest(cmd.model_dump(mode="json"))
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import text

        db.execute(
            text("SELECT programme_lock_vehicle(:vehicle)"), {"vehicle": sc.vehicle_id}
        )
    rows = services(db, sc)
    old = next(
        (r for r in rows if r.actor == actor and r.action_id == cmd.action_id), None
    )
    if old:
        if old.command_hash != fingerprint:
            raise HTTPException(409, "Action identifier reused")
        return service_view(old)
    prev = max(
        (r for r in rows if r.record_key == cmd.record_key),
        key=lambda r: r.revision,
        default=None,
    )
    if (prev.revision if prev else 0) != cmd.expected_revision:
        raise HTTPException(409, "Service revision changed")
    if cmd.service_type == "odometer_observation" and cmd.odometer_km is None:
        raise HTTPException(422, "An odometer observation requires a reading")
    if cmd.serviced_on > today or (cmd.is_void and not prev):
        raise HTTPException(422, "Invalid service date or void")
    if not cmd.is_void and cmd.odometer_km is not None:
        for other in effective_services(rows):
            if other.odometer_km is None or other.record_key == cmd.record_key:
                continue
            days = (cmd.serviced_on - other.serviced_on).days
            delta = cmd.odometer_km - other.odometer_km
            if (
                days * delta < 0
                or (days == 0 and delta < 0)
                or abs(delta) > 500 * (abs(days) + 1)
            ):
                raise HTTPException(422, "Inconsistent physical odometer")
    row = ServiceRecord(
        vehicle_id=sc.vehicle_id,
        partner_id=sc.partner_id,
        actor=actor,
        revision=cmd.expected_revision + 1,
        previous_id=prev.id if prev else None,
        command_hash=fingerprint,
        **cmd.model_dump(exclude={"asset_id", "expected_revision"}),
    )
    db.add(row)
    db.flush()
    return service_view(row)


def meter_command(db, sc, cmd):
    from app.models.programmes import TripMeter, TripMeterRevision, ProgrammeTrip
    from sqlalchemy.exc import IntegrityError

    job = db.scalar(owned(ProgrammeTrip, sc).filter_by(trip_id=cmd.trip_id))
    if not job:
        raise HTTPException(404, "Trip unavailable")
    hashed = digest(cmd.model_dump(mode="json"))
    replay = db.scalar(owned(TripMeterRevision, sc).filter_by(action_id=cmd.action_id))
    if replay:
        if replay.command_hash != hashed:
            raise HTTPException(409, "Action identifier reused")
        return dict(id=replay.id, revision=replay.revision)
    meter = db.scalar(owned(TripMeter, sc).filter_by(job_id=job.job_id))
    if meter and meter.receipt_reference != cmd.receipt_reference:
        raise HTTPException(409, "Dedicated receipt identity changed")
    if not meter:
        if cmd.expected_revision or cmd.is_void:
            raise HTTPException(409, "No dedicated meter evidence")
        meter = TripMeter(
            partner_id=sc.partner_id,
            asset_id=sc.asset_id,
            driver_id=sc.driver_id,
            beneficiary_id=sc.beneficiary_id,
            receipt_reference=cmd.receipt_reference,
            job_id=job.job_id,
        )
        db.add(meter)
        try:
            db.flush()
        except IntegrityError as exc:
            raise HTTPException(409, "Receipt or trip already allocated") from exc
    prev = db.scalar(
        select(TripMeterRevision)
        .filter_by(meter_id=meter.id)
        .order_by(TripMeterRevision.revision.desc())
        .limit(1)
    )
    if cmd.expected_revision != (prev.revision if prev else 0):
        raise HTTPException(409, "Meter revision changed")
    row = TripMeterRevision(
        partner_id=sc.partner_id,
        asset_id=sc.asset_id,
        driver_id=sc.driver_id,
        beneficiary_id=sc.beneficiary_id,
        meter_id=meter.id,
        revision=cmd.expected_revision + 1,
        command_hash=hashed,
        action_id=cmd.action_id,
        wall_kwh=cmd.wall_kwh,
        is_void=cmd.is_void,
    )
    db.add(row)
    db.flush()
    return dict(id=row.id, revision=row.revision)


def credit_state(db, sc, case_id, now):
    rows = list(
        db.scalars(
            owned(Entry, sc)
            .filter_by(kind="credit", subject=case_id)
            .order_by(Entry.created_at, Entry.id)
        )
    )
    if not rows:
        raise HTTPException(404, "Credit case unavailable")
    last = rows[-1].payload
    snapshot = totals(db, sc, rows[-1].day, now)[0]
    from app.models.programmes import ProgrammeTrip

    pending = db.scalar(owned(ProgrammeTrip, sc).filter_by(pending=True).limit(1))
    valid = snapshot["evidence_digest"] == last["digest"]
    return dict(
        **last,
        case_id=case_id,
        current_state="pending_evidence"
        if pending
        else last["state"]
        if valid
        else "evidence_changed",
        issuance_enabled=False,
        sales_enabled=False,
        audit=[dict(id=r.id, posted_at=r.created_at, **r.payload) for r in rows],
    )


def credit(db, sc, actor, cmd, now, *, admin=False):
    if cmd.transition in {"issue", "sell"}:
        raise HTTPException(
            403, "External programme verification and registry execution unavailable"
        )
    if (cmd.transition in {"review", "reject"}) != admin:
        raise HTTPException(403, "Credit transition requires assigned role")
    # Per-owner transaction ordering also serializes corrections and case submission.
    if admin and db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import text

        db.execute(text("SELECT set_config('programme.credit_review','yes',true)"))
        db.execute(text("SELECT programme_review_lock()"))
    else:
        lock_wallet(db, sc.partner_id, sc.beneficiary_id)
    key = "credit/" + actor + "/" + cmd.action_id
    hashed = digest(cmd.model_dump(mode="json"))
    old = db.scalar(owned(Entry, sc).filter_by(action_id=key))
    if old:
        if hashed != old.command_hash:
            raise HTTPException(409, "Action identifier reused")
        return old.payload
    prev = db.scalar(
        owned(Entry, sc)
        .filter_by(kind="credit", subject=cmd.case_id)
        .order_by(Entry.created_at.desc(), Entry.id.desc())
        .limit(1)
    )
    revision = prev.payload["revision"] if prev else 0
    if revision != cmd.expected_revision or prev and prev.day != cmd.month:
        raise HTTPException(409, "Credit revision or month changed")
    carbon, _ = totals(db, sc, cmd.month, now)
    prior = prev.payload["state"] if prev else None
    if prev and prev.payload["digest"] != carbon["evidence_digest"]:
        prior = "evidence_changed"
    allowed = {
        "draft": {None, "evidence_changed", "rejected", "draft"},
        "submit": {"draft"},
        "review": {"submitted"},
        "reject": {"submitted"},
    }
    if prior not in allowed[cmd.transition]:
        raise HTTPException(409, "Credit case transition unavailable")
    if cmd.transition in {"submit", "review"} and (
        carbon["eligible_trips"] == 0 or carbon["pending_trips"]
    ):
        raise HTTPException(409, "Reconciled trip evidence required")
    state = {
        "draft": "draft",
        "submit": "submitted",
        "review": "internally_reviewed",
        "reject": "rejected",
    }[cmd.transition]
    payload = dict(
        state=state,
        revision=revision + 1,
        actor=actor,
        digest=carbon["evidence_digest"],
        month=str(cmd.month),
        evidence_reference=cmd.evidence_reference,
        registry_reference=cmd.registry_reference,
        provenance="internal_pilot_review",
        issued_units=0,
        avoided_kg_co2=carbon["avoided_kg_co2"],
    )
    append(
        db,
        sc,
        kind="credit",
        subject=cmd.case_id,
        action_id=key,
        command_hash=hashed,
        day=cmd.month,
        payload=payload,
    )
    return payload
