from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import calendar
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models.finance import (
    FinanceRideEarnings,
    FinancePartner,
    FinanceEarningsOutbox,
)
from app.services.finance_access import assert_finance_asset
from app.services.finance_ingest import digest, utc_time


def amount(value):
    if value is None:
        return None
    try:
        d = Decimal(str(value))
        if not d.is_finite() or d < 0 or d > Decimal("999999999999.99"):
            raise ValueError()
        return d.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise HTTPException(422, "Invalid monetary amount")


def accept_bill(
    db, scope, asset_id, bill, *, evidence_level="driver_reported", revision_key=None
):
    asset = assert_finance_asset(db, scope, asset_id)
    # Serialize revisions across webhook/import/retry producers.
    partner = (
        db.query(FinancePartner)
        .filter_by(id=scope.partner_id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    if not partner.is_active:
        raise HTTPException(403, "Finance partner inactive")
    if evidence_level not in {"driver_reported", "documented", "provider_confirmed"}:
        raise HTTPException(422, "Unknown evidence level")
    ride = str(bill.get("ride_id") or "").strip()
    reference = str(bill.get("source_reference") or "").strip()
    if not ride or len(ride) > 128 or not reference or len(reference) > 255:
        raise HTTPException(422, "Ride identity and bill/statement reference required")
    currency = str(bill.get("currency", "INR")).upper()
    if len(currency) != 3 or not currency.isalpha():
        raise HTTPException(422, "Currency must have three letters")
    gross, payout, fees = (amount(bill.get(k)) for k in ("gross", "payout", "fees"))
    if gross is None and payout is None:
        raise HTTPException(422, "Gross fare or payout required")
    try:
        at = utc_time(bill.get("completed_at"))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    normalized = {
        "ride_id": ride,
        "source_reference": reference,
        "currency": currency,
        "gross": str(gross) if gross is not None else None,
        "payout": str(payout) if payout is not None else None,
        "fees": str(fees) if fees is not None else None,
        "completed_at": at.isoformat(),
        "evidence_level": evidence_level,
        "status": bill.get("status", "completed"),
    }
    if normalized["status"] not in {"completed", "cancelled", "refunded"}:
        raise HTTPException(422, "Unknown ride status")
    # Financial edit commands are already idempotent by their stable action ID.
    # A new correction may intentionally restore an older amount.
    h = digest(
        {**normalized, "revision_key": revision_key} if revision_key else normalized
    )
    old = (
        db.query(FinanceRideEarnings)
        .filter_by(
            partner_id=scope.partner_id,
            source=asset.source,
            ride_id=ride,
        )
        .all()
    )
    if any(r.asset_id != asset_id for r in old):
        raise HTTPException(409, "Commercial ride is already assigned to another asset")
    duplicate = next((r for r in old if r.payload_hash == h), None)
    if duplicate:
        return duplicate
    if (
        old
        and evidence_level == "driver_reported"
        and any(r.evidence_level != "driver_reported" for r in old)
    ):
        raise HTTPException(
            409, "A documented bill already exists; correction requires review"
        )
    jobs = (
        db.query(FinanceEarningsOutbox)
        .filter_by(
            partner_id=scope.partner_id,
            asset_id=asset_id,
            source=asset.source,
            ride_id=ride,
        )
        .all()
    )
    snapshots = {(j.driver_reference, j.driver_verified) for j in jobs}
    snapshot = (
        next(iter(snapshots))
        if len(snapshots) == 1
        else (None, False) if jobs else (asset.driver_reference, asset.driver_verified)
    )
    row = FinanceRideEarnings(
        partner_id=scope.partner_id,
        asset_id=asset_id,
        source=asset.source,
        ride_id=ride,
        driver_reference=(
            max(old, key=lambda r: r.revision).driver_reference if old else snapshot[0]
        ),
        driver_verified=(
            max(old, key=lambda r: r.revision).driver_verified if old else snapshot[1]
        ),
        revision=max([r.revision for r in old], default=0) + 1,
        payload_hash=h,
        completed_at=at,
        currency=currency,
        gross=gross,
        payout=payout,
        fees=fees,
        evidence_level=evidence_level,
        status=normalized["status"],
        source_reference=reference,
        raw_payload=bill,
    )
    db.add(row)
    db.flush()
    for job in (
        db.query(FinanceEarningsOutbox)
        .filter_by(
            partner_id=scope.partner_id,
            asset_id=asset_id,
            source=asset.source,
            ride_id=ride,
        )
        .all()
    ):
        job.status = "collected"
        job.resolved_earnings_id = row.id
        job.lease_until = None
        job.lease_owner = None
    return row


def earnings_summary(db, scope, asset_id, start, end, *, driver_reference=None):
    asset = assert_finance_asset(db, scope, asset_id)
    tz = ZoneInfo(db.get(FinancePartner, scope.partner_id).timezone)
    all_rows = (
        db.query(FinanceRideEarnings)
        .filter_by(partner_id=scope.partner_id, asset_id=asset_id, data_tag="finance")
        .all()
    )
    accepted = {}
    for r in all_rows:
        key = (r.source, r.ride_id)
        if key not in accepted or r.revision > accepted[key].revision:
            accepted[key] = r
    rows = [
        r
        for r in accepted.values()
        if start <= r.completed_at < end
        and (
            driver_reference is None
            or (r.driver_verified and r.driver_reference == driver_reference)
        )
    ]
    daily, totals, monthly = {}, {}, {}
    for r in rows:
        # Cancellations/refunds require explicit corrected payout; null does not become an earning.
        if r.status != "completed" and r.payout is None:
            continue
        day = (
            r.completed_at.replace(tzinfo=timezone.utc)
            .astimezone(tz)
            .date()
            .isoformat()
        )
        for store, key in [
            (daily, (day, r.currency, r.evidence_level)),
            (totals, (r.currency, r.evidence_level)),
            (monthly, (day[:7], r.currency, r.evidence_level)),
        ]:
            v = store.setdefault(
                key,
                {
                    "gross": Decimal(0),
                    "payout": Decimal(0),
                    "gross_known": True,
                    "payout_known": True,
                    "ride_count": 0,
                },
            )
            v["ride_count"] += 1
            for field in ("gross", "payout"):
                if getattr(r, field) is None:
                    v[field + "_known"] = False
                else:
                    v[field] += getattr(r, field)

    def serialize(v):
        return {
            "ride_count": v["ride_count"],
            **{
                k: float(v[k]) if v[k + "_known"] else None for k in ("gross", "payout")
            },
        }

    projection = None
    projection_reason = "Verified daily payout source coverage has not been supplied; month-end estimate unavailable"
    coverage = asset.mapping.get("earnings_coverage") or {}
    if not isinstance(coverage, dict):
        coverage = {}
    cutoff = min(end, datetime.utcnow()).replace(tzinfo=timezone.utc).astimezone(tz)
    elapsed = cutoff.day - 1
    expected = {
        (cutoff.date().replace(day=1) + timedelta(days=i)).isoformat()
        for i in range(elapsed)
    }
    if (
        asset.driver_verified
        and elapsed >= 7
        and coverage.get("source_reference")
        and expected.issubset(set(coverage.get("dates", [])))
        and coverage.get("evidence_level") in {"documented", "provider_confirmed"}
    ):
        month_rows = [
            r
            for r in accepted.values()
            if r.completed_at.replace(tzinfo=timezone.utc)
            .astimezone(tz)
            .date()
            .isoformat()
            in expected
            and r.currency == coverage.get("currency")
            and r.evidence_level == coverage["evidence_level"]
            and (
                not coverage.get("driver_reference")
                or (
                    r.driver_verified
                    and r.driver_reference == coverage["driver_reference"]
                )
            )
            and (
                driver_reference is None
                or (r.driver_verified and r.driver_reference == driver_reference)
            )
        ]
        if all(r.payout is not None for r in month_rows):
            value = (
                sum((r.payout for r in month_rows), Decimal(0))
                / elapsed
                * calendar.monthrange(cutoff.year, cutoff.month)[1]
            )
            projection = {
                "value": float(value.quantize(Decimal("0.01"))),
                "currency": coverage["currency"],
                "evidence_level": coverage["evidence_level"],
                "completed_days": elapsed,
                "method": "Recorded payout / fully covered elapsed calendar days × days in month",
                "coverage_reference": coverage["source_reference"],
                "data_through": max(expected),
            }
            projection_reason = "Estimate includes confirmed zero-earning days and excludes the current incomplete day"
    return {
        "asset_id": asset_id,
        "data_tag": "finance",
        "daily": [
            {"date": k[0], "currency": k[1], "evidence_level": k[2], **serialize(v)}
            for k, v in sorted(daily.items())
        ],
        "monthly": [
            {"month": k[0], "currency": k[1], "evidence_level": k[2], **serialize(v)}
            for k, v in sorted(monthly.items())
        ],
        "totals": [
            {"currency": k[0], "evidence_level": k[1], **serialize(v)}
            for k, v in sorted(totals.items())
        ],
        "projection": projection,
        "projection_reason": projection_reason,
        "source_blocker": "Automatic bill/payout provider has not been selected",
        "driver_verified": bool(driver_reference),
        "driver_reference": driver_reference,
        "attribution": "driver" if driver_reference else "asset_profile",
        "collection": [
            {
                "id": j.id,
                "ride_id": j.ride_id,
                "status": j.status,
                "completed_at": j.completed_at.isoformat() + "Z",
                "reason": j.last_error,
            }
            for j in db.query(FinanceEarningsOutbox)
            .filter_by(partner_id=scope.partner_id, asset_id=asset_id)
            .order_by(FinanceEarningsOutbox.completed_at.desc())
            .limit(100)
            .all()
        ],
    }
