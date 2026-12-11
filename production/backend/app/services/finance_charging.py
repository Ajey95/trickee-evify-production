"""Charging receipt lifecycle. Every writer takes partner then asset locks."""

from datetime import timezone
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy.orm import object_session
from app.models import (
    FinanceChargingCost,
    MobileChargingSession,
    MobileTripSession,
    User,
)
from app.models.finance import FinanceAsset, FinancePartner, FinanceEarningsOutbox
from app.models.finance_economics import FinanceExpense
from app.schemas.finance_charging import has_charging_reason
from app.schemas.finance_economics import ExpenseCommand
from app.services.charging_evidence import (
    empty_basis,
    estimate,
    location_view,
    purchased_energy,
)
from app.services.charging_tariffs import select_tariff
from app.services.charging_sessions import charging_status, not_cancelled
from app.services import charging_price_lookup
from app.services.finance_access import FinanceScope
from app.services.finance_economics import (
    check_revision,
    lock_asset,
    lock_financial_asset,
    replay,
)
from app.services.finance_energy import dec, money
from app.services.finance_ingest import digest


def latest_receipt(db, partner_id, asset_id, session_id):
    return (
        db.query(FinanceChargingCost)
        .filter_by(partner_id=partner_id, asset_id=asset_id, session_id=session_id)
        .join(
            MobileChargingSession,
            MobileChargingSession.id == FinanceChargingCost.session_id,
        )
        .filter(not_cancelled())
        .order_by(FinanceChargingCost.revision.desc())
        .first()
    )


def enrolled(asset, charge):
    return bool(
        asset.enrollment_active
        and asset.operational_vehicle_id == charge.vehicle_id
        and asset.operational_driver_id == charge.driver_id
        and (not asset.enrolled_at or asset.enrolled_at <= charge.started_at)
    )


def enqueue_charging(db, charge):
    if charging_status(charge) != "completed" or not charge.vehicle_id:
        return []
    assets = (
        db.query(FinanceAsset.partner_id, FinanceAsset.id)
        .join(FinancePartner)
        .filter(
            FinanceAsset.operational_driver_id == charge.driver_id,
            FinanceAsset.operational_vehicle_id == charge.vehicle_id,
            FinanceAsset.enrollment_active.is_(True),
            FinancePartner.is_active.is_(True),
        )
        .order_by(FinanceAsset.partner_id, FinanceAsset.id)
        .all()
    )
    jobs = []
    for partner_id, asset_id in assets:
        try:
            asset = lock_asset(db, FinanceScope(charge.user_id, partner_id), asset_id)
        except HTTPException:
            continue
        if not enrolled(asset, charge):
            continue
        old = latest_receipt(db, partner_id, asset_id, charge.id)
        if old:
            continue
        partner = db.get(FinancePartner, partner_id)
        row = initial_receipt(partner, asset_id, charge, queued=True)
        db.add(row)
        db.flush()
        jobs.append(row.id)
    return jobs


def initial_receipt(partner, asset_id, charge, *, queued=False):
    local_day = (
        charge.ended_at.replace(tzinfo=timezone.utc)
        .astimezone(ZoneInfo(partner.timezone))
        .date()
    )
    inputs = dict(
        latitude=charge.lat,
        longitude=charge.lng,
        station_name=charge.charger_name,
        station_place_id=charge.charger_place_id,
        charged_kwh=(charge.context or {}).get("charged_kwh"),
        currency="INR",
    )
    status = "pending" if queued else "unavailable"
    reason = (
        "Charging price review queued"
        if queued
        else "Historical trip-linked charge awaits review"
    )
    return FinanceChargingCost(
        partner_id=partner.id,
        asset_id=asset_id,
        session_id=charge.id,
        user_id=charge.user_id,
        driver_id=charge.driver_id,
        local_date=local_day,
        revision=1 if queued else 0,
        status=status,
        inputs=inputs,
        basis=empty_basis(inputs, reason, status),
    )


def historical_charges(db, partner_id, asset_id):
    # Only a completed, confirmed finance trip can attribute an old charge.
    # Keep standalone legacy charges unassigned after vehicle/driver changes.
    charge, trip = MobileChargingSession, MobileTripSession
    return (
        db.query(charge)
        .join(trip, trip.id == charge.trip_session_id)
        .join(FinanceEarningsOutbox, FinanceEarningsOutbox.origin_id == trip.id)
        .filter(
            FinanceEarningsOutbox.partner_id == partner_id,
            FinanceEarningsOutbox.asset_id == asset_id,
            FinanceEarningsOutbox.origin == "mobile_session",
            trip.status == "completed",
            not_cancelled(),
            charge.driver_id == trip.driver_id,
            charge.user_id == trip.user_id,
            charge.vehicle_id == trip.vehicle_id,
            charge.started_at >= trip.started_at,
            charge.ended_at >= charge.started_at,
            charge.ended_at <= trip.ended_at,
            ~db.query(FinanceChargingCost.id)
            .filter(FinanceChargingCost.session_id == charge.id)
            .exists(),
        )
    )


def pricing_inputs_changed(basis, inputs):
    location = basis["location"]
    return (
        inputs.get("currency", "INR") != basis["currency"]
        or any(
            inputs.get(key) != location.get(field)
            for key, field in (
                ("latitude", "latitude"),
                ("longitude", "longitude"),
                ("station_place_id", "place_id"),
            )
        )
        or bool(
            inputs.get("station_name")
            and inputs["station_name"] != location.get("station_name")
        )
        or bool(
            inputs.get("tariff_id") and inputs["tariff_id"] != basis.get("tariff_id")
        )
    )


POSITION_FIELDS = {"latitude", "longitude", "station_name"}
CHARGING_INPUT_FIELDS = POSITION_FIELDS | {
    "station_place_id",
    "charged_kwh",
    "tariff_id",
    "currency",
}


def changed_inputs(before, after, fields=CHARGING_INPUT_FIELDS):
    return any(before.get(field) != after.get(field) for field in fields)


def meter_matches(basis, inputs):
    meter = inputs.get("charged_kwh")
    if basis["energy_source"] == "driver_reported":
        return meter is not None and meter == basis["energy_kwh"]
    return meter is None


def checked_basis(basis, inputs):
    if pricing_inputs_changed(basis, inputs) or not meter_matches(basis, inputs):
        return empty_basis(
            inputs, "Corrected charging inputs need a reviewed estimate."
        )
    return basis


def original_estimate(row):
    basis = row.basis
    if "original_estimated_currency" in basis:
        return basis["original_estimated_amount"], basis["original_estimated_currency"]
    # Reconstruct pre-lineage receipts from their immutable history, including
    # receipts whose latest legacy correction erased or changed the estimate.
    db = object_session(row)
    if db is not None and row.revision > 1:
        first = (
            db.query(FinanceChargingCost)
            .filter_by(
                session_id=row.session_id,
                partner_id=row.partner_id,
                asset_id=row.asset_id,
                status="estimated",
            )
            .filter(FinanceChargingCost.revision <= row.revision)
            .order_by(FinanceChargingCost.revision)
            .first()
        )
        if first is not None:
            return first.basis["estimated_amount"], first.basis["currency"]
    amount = basis.get("original_estimated_amount", basis["estimated_amount"])
    return amount, basis["currency"] if amount is not None else None


def historical_pricing_basis(db, row, inputs):
    # Compare the recorded input fields, including explicit clears, at the
    # revision that actually froze the review. Manual/excluded revisions can
    # carry an older automatic basis alongside a different set of inputs.
    history = (
        db.query(FinanceChargingCost)
        .filter_by(
            partner_id=row.partner_id, asset_id=row.asset_id, session_id=row.session_id
        )
        .filter(FinanceChargingCost.revision <= row.revision)
        .order_by(FinanceChargingCost.revision.desc())
    )
    pricing_fields = CHARGING_INPUT_FIELDS - {"charged_kwh"}
    selected = None
    meter = inputs.get("charged_kwh")
    for revision in history:
        if changed_inputs(revision.inputs, inputs, pricing_fields):
            continue
        if revision.status == "manual":
            basis = (revision.payment or {}).get("pricing_basis")
        elif revision.status in {"estimated", "unavailable"}:
            basis = revision.basis
        else:
            continue
        if (
            not basis
            or basis["source"] != "reviewed_tariff"
            or pricing_inputs_changed(basis, inputs)
        ):
            continue
        if selected is None:
            selected = basis
        elif basis["tariff_id"] != selected["tariff_id"]:
            # Don't apply an older review's calibration to the selected tariff.
            continue
        if meter is not None:
            return selected | {"energy_kwh": meter, "energy_source": "driver_reported"}
        if (
            basis["energy_source"] in {"battery_capacity_soc", "charging_telemetry", "engineering_model"}
            and basis["energy_kwh"] is not None
        ):
            return selected | {
                "energy_kwh": basis["energy_kwh"],
                "energy_source": basis["energy_source"],
            }
    if selected is not None:
        return selected | {"energy_kwh": None, "energy_source": None}
    return empty_basis(
        inputs, "No applicable frozen estimate for this historical charge."
    )


def manual_pricing_basis(db, partner, asset, charge, row, inputs):
    if not enrolled(asset, charge):
        return historical_pricing_basis(db, row, inputs)
    previous = (row.payment or {}).get("pricing_basis") or row.basis
    pricing_fields = CHARGING_INPUT_FIELDS - {"charged_kwh"}
    if changed_inputs(row.inputs, inputs, pricing_fields) or pricing_inputs_changed(
        previous, inputs
    ):
        return estimate(db, partner, asset, charge, row.local_date, inputs)
    if not meter_matches(previous, inputs):
        quantity, source = purchased_energy(
            db, asset, charge, row.local_date, inputs, previous["charging_efficiency"]
        )
        return previous | {"energy_kwh": quantity, "energy_source": source}
    return previous


def receipt_view(row, can_edit=False, can_estimate=False):
    basis = row.basis
    status = row.status
    amount = None
    payment = row.payment or {}
    if status == "estimated":
        # Older void revisions may still carry a superseded automatic basis.
        basis = checked_basis(basis, row.inputs)
        status = basis["status"]
        amount = basis["estimated_amount"]
    elif status == "manual":
        amount = payment["amount"]
        basis = checked_basis(payment.get("pricing_basis") or basis, row.inputs) | {
            "currency": payment["currency"],
            "source": "manual",
            "reason": None,
        }
    elif status == "excluded":
        basis = checked_basis(basis, row.inputs) | {"reason": row.correction_note}
    if status=='manual' and payment.get('bill'):
        basis={**basis,'bill':payment['bill']}
    if basis.get('costing') and status=='manual':
        snapshot=dict(basis['costing'])
        snapshot['ledger_amount_differs']=Decimal(str(snapshot['amount']))!=Decimal(str(amount))
        snapshot['original_reported_amount']=snapshot['amount']
        snapshot['amount']=str(Decimal(str(amount)).quantize(Decimal('.01')))
        basis={**basis,'costing':snapshot}
    original_amount, original_currency = original_estimate(row)
    public_basis = {
        key: value
        for key, value in basis.items()
        if key not in {"original_estimated_amount", "original_estimated_currency", "report_hash"}
    }
    return public_basis | dict(
        session_id=row.session_id,
        asset_id=row.asset_id,
        owner_key=row.driver_id,
        revision=row.revision,
        local_date=row.local_date.isoformat(),
        status=status,
        amount=amount,
        estimated_amount=original_amount,
        estimated_currency=original_currency,
        can_edit=can_edit,
        can_estimate=can_estimate,
        linked_expense_id=payment.get("entry_id"),
        correction_note=row.correction_note,
    )


def require_receipt(db, scope, asset_id, sid, user):
    row = latest_receipt(db, scope.partner_id, asset_id, sid)
    if not row:
        charge = (
            historical_charges(db, scope.partner_id, asset_id)
            .filter(MobileChargingSession.id == sid)
            .first()
        )
        if charge:
            row = initial_receipt(
                db.get(FinancePartner, scope.partner_id), asset_id, charge
            )
    if not row or (
        user.role == "driver"
        and (row.user_id != user.id or row.driver_id != user.driver_id)
    ):
        raise HTTPException(404, "Charging receipt not found")
    return row


def append_revision(
    db,
    previous,
    *,
    status,
    basis=None,
    inputs=None,
    payment=None,
    note=None,
    user_id=None,
    action_id=None,
    hashed=None,
):
    basis = previous.basis if basis is None else basis
    original_amount, original_currency = original_estimate(previous)
    if original_amount is None and status == "estimated":
        original_amount, original_currency = (
            basis["estimated_amount"],
            basis["currency"],
        )
    basis = basis | {
        "original_estimated_amount": original_amount,
        "original_estimated_currency": original_currency,
    }
    row = FinanceChargingCost(
        partner_id=previous.partner_id,
        asset_id=previous.asset_id,
        session_id=previous.session_id,
        driver_id=previous.driver_id,
        user_id=previous.user_id,
        local_date=previous.local_date,
        revision=previous.revision + 1,
        status=status,
        basis=basis,
        inputs=previous.inputs if inputs is None else inputs,
        payment=payment,
        correction_note=note,
        created_by=user_id,
        action_id=action_id,
        command_hash=hashed,
    )
    db.add(row)
    db.flush()
    return row


def expense_link(db, scope, asset, user, owner, command, previous):
    session_id = command.charging_session_id
    if previous and previous.charging_session_id:
        if not previous.is_void and session_id not in (
            None,
            previous.charging_session_id,
        ):
            raise HTTPException(
                409, "Void the existing linked payment before switching sessions"
            )
        session_id = session_id or previous.charging_session_id
    if not session_id:
        return None
    if (
        user.role == "driver"
        and previous
        and previous.charging_session_id
        and previous.charging_session_id != session_id
    ):
        require_receipt(db, scope, asset.id, previous.charging_session_id, user)
    row = require_receipt(db, scope, asset.id, session_id, user)
    if user.role == "driver" and not enrolled(
        asset, db.get(MobileChargingSession, session_id)
    ):
        raise HTTPException(
            403, "This charge is outside your current finance enrollment"
        )
    if (
        row.driver_id != owner
        or command.category != "charging"
        or command.local_date != row.local_date
    ):
        raise HTTPException(
            422, "Charging payment must match the receipt driver, day and category"
        )
    if (
        row.payment
        or row.basis.get("tariff_id")
        or original_estimate(row)[0] is not None
    ) and command.currency != receipt_view(row)["currency"]:
        raise HTTPException(422, "Keep the currency of the charging receipt")
    if row.payment and row.payment["entry_id"] != command.entry_id:
        raise HTTPException(409, "This session already has a linked payment")
    if not has_charging_reason(command.note):
        raise HTTPException(
            422, "Enter a reason for creating, editing or voiding this linked payment"
        )
    return row


def payment_snapshot(expense, charged_kwh=None, pricing_basis=None):
    return dict(
        entry_id=expense.entry_id,
        revision=expense.revision,
        amount=float(expense.amount),
        currency=expense.currency,
        charged_kwh=charged_kwh,
        pricing_basis=pricing_basis,
    )


def basis_after_void(row):
    pricing = checked_basis(
        (row.payment or {}).get("pricing_basis") or row.basis, row.inputs
    )
    if pricing == row.basis:
        return row.basis
    quantity, unit_price, fee = (
        pricing["energy_kwh"],
        pricing["unit_price_per_kwh"],
        pricing["session_fee"],
    )
    # A frozen review remains valid evidence for this receipt even if the
    # tariff was later retired for future matching.
    if pricing["source"] == "reviewed_tariff" and None not in (
        quantity,
        unit_price,
        fee,
    ):
        active = dict(
            status="estimated",
            estimated_amount=money(dec(quantity) * dec(unit_price) + dec(fee)),
            reason=None,
        )
    else:
        active = dict(
            status="unavailable",
            estimated_amount=None,
            reason=pricing["reason"] or "Corrected charging cost needs review.",
        )
    return pricing | active


def apply_linked_expense(db, row, expense):
    if expense.is_void:
        basis = basis_after_void(row)
        if basis["status"] == "pending" and not enrolled(
            db.get(FinanceAsset, row.asset_id),
            db.get(MobileChargingSession, row.session_id),
        ):
            basis = empty_basis(
                row.inputs,
                "No frozen estimate is available for this historical charge.",
            )
        status = "excluded" if row.inputs.get("excluded") else basis["status"]
        return append_revision(
            db,
            row,
            status=status,
            basis=basis,
            note=expense.note,
            user_id=expense.created_by,
        )
    previous = row.payment or {}
    snapshot = payment_snapshot(
        expense, previous.get("charged_kwh"), previous.get("pricing_basis")
    )
    return append_revision(
        db,
        row,
        status="manual",
        note=expense.note,
        payment=snapshot,
        user_id=expense.created_by,
    )


def investigated(db, partner, row, inputs):
    # A reviewed match requires no external call. Re-evaluate even this match
    # under lock at apply time in case a reviewer retired/replaced its tariff.
    match, _ = select_tariff(
        db,
        partner,
        row.local_date,
        location_view(inputs),
        inputs["currency"],
        inputs.get("tariff_id"),
    )
    if match or inputs.get("latitude") is None or inputs.get("tariff_id"):
        return None
    lat, lng = inputs["latitude"], inputs["longitude"]
    db.commit()
    try:
        return charging_price_lookup.lookup_charging_price(
            latitude=lat,
            longitude=lng,
            station_place_id=inputs.get("station_place_id"),
            station_name=inputs.get("station_name"),
        )
    except Exception:
        return {
            "status": "unavailable",
            "reason": "Station lookup failed. Use a reviewed tariff or enter the paid amount.",
        }


def merged_inputs(row, command):
    updates = command.model_dump(
        mode="json", include=CHARGING_INPUT_FIELDS, exclude_unset=True
    )
    if command.mode == "manual":
        updates["currency"] = command.currency
    if command.charged_kwh is not None:
        updates["charged_kwh"] = float(command.charged_kwh)
    inputs = row.inputs | updates
    if (
        row.inputs.get("station_place_id")
        and "station_place_id" not in updates
        and changed_inputs(row.inputs, inputs, POSITION_FIELDS)
    ):
        raise HTTPException(
            422,
            "Confirm or clear the station reference when changing the financial location",
        )
    return inputs


def validate_estimate_reason(row, command, inputs):
    if (
        row.status in {"manual", "excluded"} or changed_inputs(row.inputs, inputs)
    ) and not has_charging_reason(command.note):
        raise HTTPException(422, "Enter a reason for changing the charging estimate")


def record_charging(db, scope, sid, command, user):
    from app.services.finance_economics import record_expense

    row = require_receipt(db, scope, command.asset_id, sid, user)
    payload = command.model_dump(mode="json") | {"session_id": sid}
    # Keep unchanged historical command hashes while distinguishing an explicit
    # clear from a previously equivalent omitted optional field.
    cleared = sorted(
        field
        for field in CHARGING_INPUT_FIELDS & command.model_fields_set
        if payload[field] is None
    )
    if cleared:
        payload["cleared_fields"] = cleared
    presence_matters = command.mode == "estimate" and command.currency == "INR"
    legacy_hash = digest(payload)
    currency_supplied = "currency" in command.model_fields_set
    if presence_matters:
        payload["currency_supplied"] = currency_supplied
    hashed = digest(payload) if presence_matters else legacy_hash
    asset = db.get(FinanceAsset, command.asset_id)
    charge = db.get(MobileChargingSession, sid)
    if user.role == "driver" and not enrolled(
        db.get(FinanceAsset, command.asset_id), db.get(MobileChargingSession, sid)
    ):
        raise HTTPException(
            403, "This charge is outside your current finance enrollment"
        )

    def accepts_legacy_currency(stored):
        if not presence_matters or stored.command_hash != legacy_hash:
            return False
        resolved = command.currency
        if not currency_supplied and command.expected_revision:
            # A legacy hash lacks the distinction. Compare the requested
            # currency with the stored result using the action's own predecessor.
            previous = (
                db.query(FinanceChargingCost)
                .filter_by(
                    partner_id=scope.partner_id,
                    asset_id=command.asset_id,
                    session_id=sid,
                    revision=command.expected_revision,
                )
                .first()
            )
            if previous is None:
                return False
            resolved = previous.inputs.get("currency", "INR")
        return stored.inputs.get("currency", "INR") == resolved

    def previous_action():
        return replay(
            db,
            FinanceChargingCost,
            user.id,
            command.action_id,
            hashed,
            command.asset_id,
            accepts_legacy=accepts_legacy_currency,
        )

    # Avoid external requests on replays, stale revisions or guarded decisions.
    old = previous_action()
    if old:
        return receipt_view(old, True, enrolled(asset, charge))
    check_revision(row, command.expected_revision)
    if command.mode in {"manual", "exclude"} and not has_charging_reason(command.note):
        raise HTTPException(422, "Enter a reason for correcting this charging receipt")
    inputs = merged_inputs(row, command) if command.mode != "exclude" else row.inputs
    investigation = None
    if (
        command.mode == "estimate"
        and not row.payment
        and (row.status != "excluded" or command.replace_manual)
    ):
        if not enrolled(asset, charge):
            raise HTTPException(
                403, "Charge no longer belongs to the current enrollment"
            )
        validate_estimate_reason(row, command, inputs)
        investigation = investigated(
            db, db.get(FinancePartner, scope.partner_id), row, inputs
        )
    asset = lock_financial_asset(db, scope, command.asset_id, user)
    actor = (
        db.query(User)
        .filter_by(id=scope.user_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    expected_role = "trickee_admin" if scope.is_admin else "driver"
    if (
        not actor
        or actor.role != expected_role
        or actor.access_mode == "read_only"
        or not actor.is_active
        or actor.deleted_at
    ):
        raise HTTPException(403, "Finance account access has changed")
    user = actor
    if user.role == "driver" and not enrolled(asset, charge):
        raise HTTPException(
            403, "This charge is outside your current finance enrollment"
        )
    old = previous_action()
    if old:
        return receipt_view(old, True, enrolled(asset, charge))
    row = require_receipt(db, scope, asset.id, sid, user)
    check_revision(row, command.expected_revision)
    inputs = merged_inputs(row, command) if command.mode != "exclude" else row.inputs
    kwargs = dict(
        note=command.note if has_charging_reason(command.note) else row.correction_note,
        user_id=user.id,
        action_id=command.action_id,
        hashed=hashed,
    )
    if command.mode == "manual":
        payment = row.payment or {}
        # Active payments keep their entry. A later payment gets a new entry
        # even if an earlier one has since been voided or moved to another charge.
        entry_id = payment["entry_id"] if payment else "charge-" + str(uuid4())
        expense_command = ExpenseCommand(
            asset_id=asset.id,
            charging_session_id=sid,
            local_date=row.local_date,
            currency=command.currency,
            category="charging",
            amount=command.amount,
            note=command.note,
            entry_id=entry_id,
            expected_revision=payment.get("revision", 0),
            action_id="charge-" + digest([user.id, command.action_id])[:64],
        )
        expense = record_expense(
            db, scope, expense_command, user, row.driver_id, sync_receipt=False
        )
        row = append_revision(
            db,
            row,
            status="manual",
            payment=payment_snapshot(
                db.get(FinanceExpense, expense["id"]),
                inputs.get("charged_kwh"),
                manual_pricing_basis(
                    db,
                    db.get(FinancePartner, scope.partner_id),
                    asset,
                    charge,
                    row,
                    inputs,
                ),
            ),
            inputs=inputs,
            **kwargs,
        )
    else:
        if row.payment:
            raise HTTPException(
                409, "Void the linked payment before changing this estimate"
            )
        if command.mode == "exclude":
            row = append_revision(
                db,
                row,
                status="excluded",
                inputs=row.inputs | {"excluded": True},
                **kwargs,
            )
        else:
            if row.status in {"manual", "excluded"} and not command.replace_manual:
                raise HTTPException(409, "Confirm replacement of this human decision")
            if not enrolled(asset, charge):
                raise HTTPException(
                    403, "Charge no longer belongs to the current enrollment"
                )
            validate_estimate_reason(row, command, inputs)
            inputs.pop("excluded", None)
            basis = estimate(
                db,
                db.get(FinancePartner, scope.partner_id),
                asset,
                charge,
                row.local_date,
                inputs,
                investigation,
            )
            row = append_revision(
                db, row, status=basis["status"], basis=basis, inputs=inputs, **kwargs
            )
    return receipt_view(row, True, enrolled(asset, charge))


def resolve_pending(db, receipt_id):
    initial = db.get(FinanceChargingCost, receipt_id)
    if not initial:
        return False
    scope = FinanceScope(initial.user_id, initial.partner_id)
    row = latest_receipt(db, initial.partner_id, initial.asset_id, initial.session_id)
    if not row or row.id != initial.id or row.status != "pending":
        return False
    asset = db.get(FinanceAsset, row.asset_id)
    charge = db.get(MobileChargingSession, row.session_id)
    partner = db.get(FinancePartner, row.partner_id)
    if not partner.is_active or not enrolled(asset, charge):
        return False
    investigation = investigated(db, partner, row, row.inputs)
    asset = lock_asset(db, scope, initial.asset_id)
    row = latest_receipt(db, scope.partner_id, asset.id, initial.session_id)
    if (
        not row
        or row.id != initial.id
        or row.status != "pending"
        or not enrolled(asset, charge)
    ):
        return False
    basis = estimate(
        db, partner, asset, charge, row.local_date, row.inputs, investigation
    )
    append_revision(db, row, status=basis["status"], basis=basis)
    db.commit()
    return True
