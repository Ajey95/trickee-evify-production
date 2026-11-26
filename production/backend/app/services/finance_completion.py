"""Durable trip-end collection with leases. No provider is configured by default."""

from datetime import datetime, timedelta
from uuid import uuid4
from fastapi import HTTPException
from app.models.finance import (
    FinanceAsset,
    FinancePartner,
    FinanceEarningsOutbox,
    FinanceRideEarnings,
)
from app.services.finance_access import FinanceScope
from app.services.finance_earnings import accept_bill

RETRY_SECONDS = [60, 300, 900, 3600, 21600, 86400, 259200]


class BillPending(Exception):
    pass


def enqueue_completion(
    db, *, vehicle_id, driver_id, origin, origin_id, completed_at, ride_id=None
):
    if not vehicle_id:
        return []
    assets = (
        db.query(FinanceAsset)
        .join(FinancePartner, FinancePartner.id == FinanceAsset.partner_id)
        .filter(
            FinancePartner.is_active.is_(True),
            FinanceAsset.operational_vehicle_id == vehicle_id,
            FinanceAsset.enrollment_active.is_(True),
            FinanceAsset.data_tag == "finance",
        )
        .all()
    )
    result = []
    for a in assets:
        if a.operational_driver_id and a.operational_driver_id != driver_id:
            continue
        if a.enrolled_at and completed_at < a.enrolled_at:
            continue
        # Serialize event insertion and partner disablement.
        p = db.query(FinancePartner).filter_by(id=a.partner_id).with_for_update().one()
        if not p.is_active:
            continue
        old = (
            db.query(FinanceEarningsOutbox)
            .filter_by(
                partner_id=a.partner_id,
                asset_id=a.id,
                origin=origin,
                origin_id=origin_id,
            )
            .first()
        )
        if old:
            result.append(old)
            continue
        job = FinanceEarningsOutbox(
            partner_id=a.partner_id,
            asset_id=a.id,
            source=a.source,
            driver_reference=a.driver_reference
            if a.driver_verified and a.operational_driver_id == driver_id
            else None,
            driver_verified=bool(
                a.driver_verified
                and a.operational_driver_id == driver_id
                and a.driver_reference
            ),
            origin=origin,
            origin_id=origin_id,
            ride_id=ride_id,
            completed_at=completed_at,
            status="queued" if ride_id else "awaiting_reference",
            next_attempt_at=completed_at,
        )
        db.add(job)
        db.flush()
        result.append(job)
    return result


def collect_job(db, job_id, *, now=None, connector=None):
    now = now or datetime.utcnow()
    candidate = db.get(FinanceEarningsOutbox, job_id)
    if not candidate:
        return
    # All writers acquire partner -> asset -> job, including retries and manual bills.
    partner = (
        db.query(FinancePartner)
        .filter_by(id=candidate.partner_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    asset = (
        db.query(FinanceAsset)
        .filter_by(id=candidate.asset_id, partner_id=candidate.partner_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(id=job_id)
        .with_for_update(skip_locked=True)
        .populate_existing()
        .first()
    )
    if not job or job.status in {"collected", "manual_required"}:
        db.rollback()
        return
    if job.lease_until and job.lease_until > now:
        db.rollback()
        return
    if job.next_attempt_at > now:
        db.rollback()
        return
    if not partner.is_active or not asset.enrollment_active:
        job.last_error = "source_or_partner_disabled"
        job.next_attempt_at = now + timedelta(minutes=5)
        db.commit()
        return
    known = (
        db.query(FinanceRideEarnings)
        .filter_by(
            partner_id=job.partner_id,
            asset_id=job.asset_id,
            source=job.source,
            ride_id=job.ride_id,
        )
        .order_by(FinanceRideEarnings.revision.desc())
        .first()
        if job.ride_id
        else None
    )
    if known:
        job.status = "collected"
        job.resolved_earnings_id = known.id
        db.commit()
        return
    if connector is None:
        job.status = "manual_required"
        job.last_error = "provider_not_selected"
        db.commit()
        return
    if not job.ride_id:
        job.status = "awaiting_reference"
        job.last_error = "commercial_ride_reference_required"
        job.next_attempt_at = now + timedelta(hours=24)
        db.commit()
        return
    owner = str(uuid4())
    job.status = "processing"
    job.lease_owner = owner
    job.lease_until = now + timedelta(seconds=120)
    job.attempt_count += 1
    ride_id = job.ride_id
    db.commit()
    error = None
    bill = None
    try:
        bill = connector(ride_id)
    except BillPending:
        error = "bill_pending"
    except Exception:
        error = "provider_temporary_error"
    # Reacquire in the same lock order as admin disable operations.
    partner = (
        db.query(FinancePartner)
        .filter_by(id=job.partner_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    asset = (
        db.query(FinanceAsset)
        .filter_by(id=job.asset_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(id=job_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    if job.lease_owner != owner or job.status == "collected":
        db.rollback()
        return
    if not partner.is_active or not asset.enrollment_active:
        error = "source_or_partner_disabled"
    if not error and not isinstance(bill, dict):
        error = "invalid_bill_requires_review"
    if isinstance(bill, dict) and str(bill.get("ride_id")) != ride_id:
        error = "bill_identity_mismatch"
    if not error:
        try:
            # Provider connectors are trusted server-side integrations only.
            row = accept_bill(
                db,
                FinanceScope("worker", job.partner_id, True),
                job.asset_id,
                bill,
                evidence_level="provider_confirmed",
            )
            job.status = "collected"
            job.resolved_earnings_id = row.id
            job.last_error = None
        except HTTPException:
            error = "invalid_bill_requires_review"
    if error:
        job.last_error = error
        terminal = error in {
            "bill_identity_mismatch",
            "invalid_bill_requires_review",
        } or job.attempt_count > len(RETRY_SECONDS)
        job.status = (
            "manual_required"
            if terminal
            else "awaiting_bill"
            if error == "bill_pending"
            else "retry_wait"
        )
        if not terminal:
            job.next_attempt_at = now + timedelta(
                seconds=RETRY_SECONDS[
                    min(job.attempt_count - 1, len(RETRY_SECONDS) - 1)
                ]
            )
    job.lease_owner = None
    job.lease_until = None
    db.commit()
