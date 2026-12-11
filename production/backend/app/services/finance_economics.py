from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models import FinanceChargingCost, MobileTripSession
from app.models.finance import (
    FinancePartner,
    FinanceAsset,
    FinanceEarningsOutbox,
    FinanceRideEarnings,
)
from app.models.finance_economics import (
    FinanceRateCard,
    FinanceTripStatement,
    FinanceExpense,
    FinanceDayCoverage,
)
from app.services.finance_access import FinanceScope
from app.services.finance_ingest import digest
from app.services.finance_metrics import accepted_events
from app.services.finance_earnings import accept_bill
from app.services.finance_energy import (
    integrate_energy,
    price_fare,
    energy_cost,
    dec,
    reported_fare,
)
from app.config import get_settings


def rate_dict(row):
    return {
        key: getattr(row, key)
        for key in (
            "id",
            "partner_id",
            "name",
            "region",
            "work_type",
            "vehicle_type",
            "currency",
            "source_url",
            "rates",
            "is_active",
        )
    } | {
        key: getattr(row, key).isoformat()
        for key in ("valid_from", "valid_to", "source_checked_on")
    }


def statement_dict(row):
    return dict(
        id=row.id,
        job_id=row.job_id,
        asset_id=row.asset_id,
        revision=row.revision,
        mode=row.command["mode"],
        calculation=row.result,
        created_at=row.created_at.isoformat() + "Z",
    )


def driver_scope(db, user, asset_id, *, write=False):
    if not get_settings().finance_enabled:
        raise HTTPException(404, "Finance workspace is not enabled")
    if (
        user.role != "driver"
        or not user.driver_id
        or not user.is_active
        or user.deleted_at
    ):
        raise HTTPException(403, "An approved driver account is required")
    asset = db.get(FinanceAsset, asset_id)
    partner = db.get(FinancePartner, asset.partner_id) if asset else None
    if not partner or not partner.is_active:
        raise HTTPException(404, "Finance enrollment is unavailable")
    mapped = asset.enrollment_active and asset.operational_driver_id == user.driver_id
    historical = (
        not write
        and db.query(MobileTripSession.id)
        .join(
            FinanceEarningsOutbox,
            FinanceEarningsOutbox.origin_id == MobileTripSession.id,
        )
        .filter(
            FinanceEarningsOutbox.partner_id == partner.id,
            FinanceEarningsOutbox.asset_id == asset.id,
            FinanceEarningsOutbox.origin == "mobile_session",
            MobileTripSession.driver_id == user.driver_id,
            MobileTripSession.user_id == user.id,
        )
        .first()
    )
    if not mapped and not historical and not write:
        historical = (
            db.query(FinanceChargingCost.id)
            .filter_by(
                partner_id=partner.id,
                asset_id=asset.id,
                user_id=user.id,
                driver_id=user.driver_id,
            )
            .first()
        )
    if not mapped and not historical:
        raise HTTPException(403, "This finance asset is not assigned to you")
    from app.services.serving_access import narrow_scope
    narrow_scope(db, partner=partner.id, asset=asset.id)
    return FinanceScope(user.id, partner.id)


def lock_asset(db, scope, asset_id):
    partner = (
        db.query(FinancePartner)
        .filter_by(id=scope.partner_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not partner or not partner.is_active:
        raise HTTPException(403, "Company access is unavailable")
    asset = (
        db.query(FinanceAsset)
        .filter_by(id=asset_id, partner_id=scope.partner_id, data_tag="finance")
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not asset:
        raise HTTPException(404, "Finance asset not found")
    return asset


def lock_financial_asset(db, scope, asset_id, user):
    asset = lock_asset(db, scope, asset_id)
    # Mapping/enrollment can change while a request waits for the write lock.
    if user.role == "driver" and (
        not asset.enrollment_active or asset.operational_driver_id != user.driver_id
    ):
        raise HTTPException(403, "Finance enrollment is no longer assigned to you")
    return asset


def replay(db, model, user_id, action_id, command_hash, asset_id, *, accepts_legacy=None):
    row = db.query(model).filter_by(created_by=user_id, action_id=action_id).first()
    if row and (
        row.asset_id != asset_id
        or (
            row.command_hash != command_hash
            and (accepts_legacy is None or not accepts_legacy(row))
        )
    ):
        raise HTTPException(
            409, "This submission ID was already used for different values"
        )
    return row


def check_revision(previous, expected):
    revision = previous.revision if previous else 0
    if expected != revision:
        raise HTTPException(
            409, "This record changed. Refresh and review before saving again"
        )
    return revision + 1


def publish_rate(db, command, user):
    now = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if command.source_checked_on > now or command.source_checked_on < now - timedelta(
        days=90
    ):
        raise HTTPException(422, "Review the tariff source within the last 90 days")
    row = FinanceRateCard(
        **command.model_dump(exclude={"rates"}),
        rates=command.rates.model_dump(mode="json"),
        created_by=user.id
    )
    db.add(row)
    db.flush()
    return rate_dict(row)


def usable_card(db, scope, asset, command, local_day):
    if not command.rate_card_id:
        if command.mode == "local_rate":
            raise HTTPException(422, "Select an assigned local rate card")
        return None
    row = (
        db.query(FinanceRateCard)
        .filter_by(id=command.rate_card_id, partner_id=scope.partner_id, is_active=True)
        .first()
    )
    if not row or row.id not in asset.mapping.get("economics_rate_card_ids", []):
        raise HTTPException(404, "This rate card is not assigned to this asset")
    if (
        not row.valid_from <= local_day <= row.valid_to
        or row.currency != command.currency
    ):
        raise HTTPException(
            422, "No matching currency/date tariff is available for this trip"
        )
    if command.mode == "local_rate" and (
        row.region.casefold() != command.region.casefold()
        or row.work_type != command.work_type
        or row.vehicle_type != command.vehicle_type
    ):
        raise HTTPException(
            422, "Locality, vehicle and work type must match the assigned tariff"
        )
    return row


def trip_distance(rows, start, end):
    distance = covered = 0.0
    for a, b in zip(rows, rows[1:]):
        seconds = (b.event_at - a.event_at).total_seconds()
        lo, hi = max(start, a.event_at), min(end, b.event_at)
        x, y = a.values.get("odometer_km"), b.values.get("odometer_km")
        if (
            not 0 < seconds <= 600
            or hi <= lo
            or x is None
            or y is None
            or not 0 <= y - x <= 120 * seconds / 3600
        ):
            continue
        span = (hi - lo).total_seconds()
        distance += (y - x) * span / seconds
        covered += span
    if len(rows) < 5 or end <= start or covered / (end - start).total_seconds() < 0.9:
        return None
    return round(distance, 6)


def calculate_trip(db, scope, asset, trip, command, card):
    rows = accepted_events(db, scope, asset.id, trip_id=trip.id)
    relevant = [
        r
        for r in rows
        if trip.started_at - timedelta(minutes=10)
        <= r.event_at
        <= trip.ended_at + timedelta(minutes=10)
    ]
    observed_distance = trip_distance(relevant, trip.started_at, trip.ended_at)
    distance = (
        observed_distance
        if observed_distance is not None
        else float(command.distance_km) if command.distance_km is not None else None
    )
    distance_source = (
        "finance_odometer"
        if observed_distance is not None
        else "driver_reported" if distance is not None else "unavailable"
    )
    rates = card.rates if card else {}
    evidence = integrate_energy(
        [dict(event_at=r.event_at, values=r.values) for r in relevant],
        trip.started_at,
        trip.ended_at,
        rates.get("positive_current", "unknown"),
    )
    net = evidence["net_kwh"]
    source = "telemetry_estimate" if net is not None else "unavailable"
    if net is None and command.energy_kwh is not None:
        net = float(command.energy_kwh)
        source = "driver_reported"
    if (
        net is None
        and distance is not None
        and rates.get("benchmark_wh_per_km") is not None
    ):
        net = float(dec(rates["benchmark_wh_per_km"]) * dec(distance) / 1000)
        source = "rate_card_model"
    cost = energy_cost(
        net, rates.get("energy_price_per_kwh"), rates.get("charging_efficiency", 1)
    )
    cost_source = source if cost is not None else "unavailable"
    if command.energy_cost is not None:
        cost = float(command.energy_cost)
        cost_source = "driver_reported"
    efficiency = dict(
        state="insufficient_data",
        wh_per_km=(
            round(net / distance * 1000, 3)
            if net is not None and distance and distance > 0
            else None
        ),
        benchmark_wh_per_km=(
            float(rates["benchmark_wh_per_km"])
            if rates.get("benchmark_wh_per_km")
            else None
        ),
        extra_energy_cost=None,
        reason="Comparable benchmark, observed distance and adequate signed-power coverage are required",
    )
    if (
        source == "telemetry_estimate"
        and observed_distance is not None
        and distance >= 1
        and net >= 0
        and rates.get("benchmark_wh_per_km")
        and rates.get("benchmark_context")
    ):
        expected = dec(distance) * dec(rates["benchmark_wh_per_km"]) / 1000
        ratio = dec(net) / expected
        efficiency.update(
            state=(
                "efficient"
                if ratio <= dec("1.1")
                else "needs_improvement" if ratio > dec("1.2") else "within_benchmark"
            ),
            reason=rates["benchmark_context"],
            extra_energy_cost=energy_cost(
                max(dec(net) - expected, Decimal(0)),
                rates.get("energy_price_per_kwh"),
                rates.get("charging_efficiency", 1),
            ),
        )
    prices = dict(gross=0.0, fees=0.0, payout=0.0)
    if command.mode == "local_rate":
        if distance is None:
            raise HTTPException(
                422, "Trip distance is unavailable. Enter the paid-trip kilometres"
            )
        prices = price_fare(
            rates, distance, (trip.ended_at - trip.started_at).total_seconds() / 60
        )
    elif command.mode == "manual":
        prices = reported_fare(
            command.amount, command.amount_basis, command.platform_fee
        )
    return dict(
        **prices,
        currency=command.currency,
        income_source=(
            "local_rate_estimate"
            if command.mode == "local_rate"
            else "driver_reported" if command.mode == "manual" else "unpaid_work"
        ),
        energy_cost=cost,
        energy_cost_source=cost_source,
        energy_kwh=net,
        energy_source=source,
        regen_kwh=evidence["regen_kwh"],
        discharge_kwh=evidence["discharge_kwh"],
        energy_coverage=evidence["coverage_fraction"],
        distance_km=distance,
        distance_source=distance_source,
        efficiency=efficiency,
        rate_card=rate_dict(card) if card else None,
        operating_cost_note="Regeneration is included once; extra-energy comparison is not an additional expense"
    )


def current_bill(db, job):
    row = (
        db.get(FinanceRideEarnings, job.resolved_earnings_id)
        if job.resolved_earnings_id
        else None
    )
    ride = row.ride_id if row else job.ride_id
    if not ride:
        return None
    return (
        db.query(FinanceRideEarnings)
        .filter_by(
            partner_id=job.partner_id,
            asset_id=job.asset_id,
            source=job.source,
            ride_id=ride,
        )
        .order_by(FinanceRideEarnings.revision.desc())
        .first()
    )


def record_statement(db, scope, job_id, command, user, driver_id=None):
    asset = lock_financial_asset(db, scope, command.asset_id, user)
    hashed = digest({"job_id": job_id, **command.model_dump(mode="json")})
    old = replay(db, FinanceTripStatement, user.id, command.action_id, hashed, asset.id)
    if old:
        return statement_dict(old)
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(
            id=job_id,
            partner_id=scope.partner_id,
            asset_id=asset.id,
            origin="mobile_session",
        )
        .with_for_update()
        .first()
    )
    trip = db.get(MobileTripSession, job.origin_id) if job else None
    if (
        not trip
        or trip.status != "completed"
        or not trip.ended_at
        or trip.ended_at <= trip.started_at
        or (driver_id and (trip.driver_id != driver_id or trip.user_id != user.id))
    ):
        raise HTTPException(404, "Your completed finance trip was not found")
    previous = (
        db.query(FinanceTripStatement)
        .filter_by(job_id=job.id)
        .order_by(FinanceTripStatement.revision.desc())
        .first()
    )
    revision = check_revision(previous, command.expected_revision)
    bill = current_bill(db, job)
    if bill and command.mode != "manual":
        raise HTTPException(
            409,
            "A recorded amount exists. Use a manual correction or administrator review",
        )
    if bill and bill.evidence_level != "driver_reported":
        raise HTTPException(
            409,
            "A documented bill already exists; correction requires administrator review",
        )
    local_day = (
        trip.ended_at.replace(tzinfo=timezone.utc)
        .astimezone(ZoneInfo(db.get(FinancePartner, scope.partner_id).timezone))
        .date()
    )
    card = usable_card(db, scope, asset, command, local_day)
    result = calculate_trip(db, scope, asset, trip, command, card)
    if command.mode != "unpaid":
        ride = command.ride_reference or job.ride_id or "trip-" + trip.id
        if job.ride_id and job.ride_id != ride:
            raise HTTPException(409, "Ride reference does not match the trip")
        if (
            command.ride_reference
            and db.query(FinanceEarningsOutbox.id)
            .filter(
                FinanceEarningsOutbox.partner_id == scope.partner_id,
                FinanceEarningsOutbox.asset_id == asset.id,
                FinanceEarningsOutbox.ride_id == ride,
                FinanceEarningsOutbox.id != job.id,
            )
            .first()
        ):
            raise HTTPException(
                409, "That ride reference is already linked to another completed trip"
            )
        job.ride_id = ride
    if command.mode == "manual":
        row = accept_bill(
            db,
            scope,
            asset.id,
            dict(
                ride_id=job.ride_id,
                completed_at=trip.ended_at.isoformat() + "Z",
                gross=result["gross"],
                payout=result["payout"],
                fees=result["fees"],
                currency=command.currency,
                source_reference="Driver declaration / " + trip.id,
            ),
            evidence_level="driver_reported",
            revision_key=user.id + ":" + command.action_id,
        )
        job.resolved_earnings_id = row.id
    else:
        job.status = "estimated" if command.mode == "local_rate" else "unpaid_work"
        job.last_error = "automatic_provider_not_selected"
    row = FinanceTripStatement(
        partner_id=scope.partner_id,
        asset_id=asset.id,
        job_id=job.id,
        driver_id=trip.driver_id,
        revision=revision,
        action_id=command.action_id,
        created_by=user.id,
        command_hash=hashed,
        command=command.model_dump(mode="json"),
        result=result,
    )
    db.add(row)
    db.flush()
    return statement_dict(row)


def validate_owner(db, scope, asset, owner):
    if owner == "asset" or owner == asset.operational_driver_id:
        return
    found = (
        db.query(MobileTripSession.id)
        .join(
            FinanceEarningsOutbox,
            FinanceEarningsOutbox.origin_id == MobileTripSession.id,
        )
        .filter(
            FinanceEarningsOutbox.partner_id == scope.partner_id,
            FinanceEarningsOutbox.asset_id == asset.id,
            FinanceEarningsOutbox.origin == "mobile_session",
            MobileTripSession.driver_id == owner,
        )
        .first()
    )
    if not found:
        found = (
            db.query(FinanceChargingCost.id)
            .filter_by(partner_id=scope.partner_id, asset_id=asset.id, driver_id=owner)
            .first()
        )
    if not found:
        raise HTTPException(422, "Driver is not associated with this finance asset")


def record_expense(db, scope, command, user, owner, *, sync_receipt=True):
    from app.services.finance_charging import expense_link, apply_linked_expense

    asset = lock_financial_asset(db, scope, command.asset_id, user)
    validate_owner(db, scope, asset, owner)
    payload = command.model_dump(mode="json")
    if command.charging_session_id is None:
        payload.pop("charging_session_id")  # Preserve pre-0018 retry hashes.
    hashed = digest({"owner": owner, **payload})
    old = replay(db, FinanceExpense, user.id, command.action_id, hashed, asset.id)
    if old:
        return expense_dict(old)
    previous = (
        db.query(FinanceExpense)
        .filter_by(asset_id=asset.id, owner_key=owner, entry_id=command.entry_id)
        .order_by(FinanceExpense.revision.desc())
        .first()
    )
    revision = check_revision(previous, command.expected_revision)
    receipt = expense_link(db, scope, asset, user, owner, command, previous)
    row = FinanceExpense(
        charging_session_id=receipt.session_id if receipt else None,
        partner_id=scope.partner_id,
        asset_id=asset.id,
        owner_key=owner,
        entry_id=command.entry_id,
        revision=revision,
        local_date=command.local_date,
        currency=command.currency,
        category=command.category,
        amount=command.amount,
        note=command.note,
        is_void=command.is_void,
        action_id=command.action_id,
        created_by=user.id,
        command_hash=hashed,
    )
    db.add(row)
    db.flush()
    if receipt and sync_receipt:
        apply_linked_expense(db, receipt, row)
    return expense_dict(row)


def expense_dict(row):
    return dict(
        id=row.id,
        asset_id=row.asset_id,
        owner_key=row.owner_key,
        entry_id=row.entry_id,
        charging_session_id=row.charging_session_id,
        revision=row.revision,
        local_date=row.local_date.isoformat(),
        currency=row.currency,
        category=row.category,
        amount=float(row.amount),
        note=row.note,
        is_void=row.is_void,
    )


def record_coverage(db, scope, command, user, owner):
    asset = lock_financial_asset(db, scope, command.asset_id, user)
    validate_owner(db, scope, asset, owner)
    hashed = digest({"owner": owner, **command.model_dump(mode="json")})
    old = replay(db, FinanceDayCoverage, user.id, command.action_id, hashed, asset.id)
    if old:
        return dict(id=old.id, revision=old.revision)
    previous = (
        db.query(FinanceDayCoverage)
        .filter_by(
            asset_id=asset.id,
            owner_key=owner,
            local_date=command.local_date,
            currency=command.currency,
        )
        .order_by(FinanceDayCoverage.revision.desc())
        .first()
    )
    revision = check_revision(previous, command.expected_revision)
    row = FinanceDayCoverage(
        partner_id=scope.partner_id,
        asset_id=asset.id,
        owner_key=owner,
        local_date=command.local_date,
        currency=command.currency,
        revision=revision,
        payload={**command.model_dump(mode="json"), "declared_by_role": user.role},
        action_id=command.action_id,
        created_by=user.id,
        command_hash=hashed,
    )
    db.add(row)
    db.flush()
    return dict(id=row.id, revision=row.revision)


def record_admin_amount(db, scope, job_id, command, user):
    asset = lock_financial_asset(db, scope, command.asset_id, user)
    hashed = digest({"job_id": job_id, **command.model_dump(mode="json")})
    old = replay(db, FinanceTripStatement, user.id, command.action_id, hashed, asset.id)
    if old:
        return statement_dict(old)
    job = (
        db.query(FinanceEarningsOutbox)
        .filter_by(
            id=job_id,
            partner_id=scope.partner_id,
            asset_id=asset.id,
            origin="mobile_session",
        )
        .with_for_update()
        .first()
    )
    trip = db.get(MobileTripSession, job.origin_id) if job else None
    if not trip or trip.status != "completed" or not trip.ended_at:
        raise HTTPException(404, "Completed finance trip not found")
    previous = (
        db.query(FinanceTripStatement)
        .filter_by(job_id=job.id)
        .order_by(FinanceTripStatement.revision.desc())
        .first()
    )
    revision = check_revision(previous, command.expected_revision)
    bill = current_bill(db, job)
    check_revision(bill, command.expected_bill_revision)
    if previous and previous.result["currency"] != command.currency:
        raise HTTPException(
            422, "Keep the trip currency so its saved costs remain comparable"
        )
    if bill and bill.currency != command.currency:
        raise HTTPException(422, "Keep the recorded bill currency")
    # An income correction preserves the original energy and tariff snapshot.
    result = (
        dict(previous.result)
        if previous
        else dict(
            energy_cost=None,
            energy_cost_source="unavailable",
            energy_kwh=None,
            energy_source="unavailable",
            regen_kwh=None,
            discharge_kwh=None,
            energy_coverage=0,
            distance_km=None,
            distance_source="unavailable",
            efficiency=dict(
                state="insufficient_data",
                wh_per_km=None,
                benchmark_wh_per_km=None,
                extra_energy_cost=None,
                reason="Observed evidence unavailable",
            ),
            rate_card=None,
        )
    )
    result.update(
        reported_fare(command.amount, command.amount_basis, command.platform_fee),
        currency=command.currency,
        income_source="documented",
    )
    job.ride_id = job.ride_id or "trip-" + trip.id
    row = accept_bill(
        db,
        scope,
        asset.id,
        dict(
            ride_id=job.ride_id,
            completed_at=trip.ended_at.isoformat() + "Z",
            gross=result["gross"],
            payout=result["payout"],
            fees=result["fees"],
            currency=command.currency,
            source_reference=command.source_reference,
        ),
        evidence_level="documented",
        revision_key=user.id + ":" + command.action_id,
    )
    job.resolved_earnings_id = row.id
    row = FinanceTripStatement(
        partner_id=scope.partner_id,
        asset_id=asset.id,
        job_id=job.id,
        driver_id=trip.driver_id,
        revision=revision,
        action_id=command.action_id,
        created_by=user.id,
        command_hash=hashed,
        command={**command.model_dump(mode="json"), "mode": "manual"},
        result=result,
    )
    db.add(row)
    db.flush()
    return statement_dict(row)
