"""Read immutable purchase revisions once per asset for day and trip projections."""

from datetime import timedelta
from decimal import Decimal, DecimalException, ROUND_HALF_UP
from sqlalchemy import func, null, select, union_all
from app.models import FinanceChargingCost, MobileChargingSession
from app.services.finance_charging import (
    receipt_view,
    enrolled,
    historical_charges,
    initial_receipt,
)
from app.models.finance import FinancePartner
from app.models.finance_economics import FinanceExpense
from app.services.finance_energy import dec
from app.services.charging_sessions import not_cancelled


def purchase_snapshot(db, scope, asset, driver_id, start_date, end_date):
    """Read effective expense and receipt revisions at the same database instant."""
    cost, expense, charge = FinanceChargingCost, FinanceExpense, MobileChargingSession
    cost_revisions = select(
        cost.id,
        cost.session_id,
        func.row_number()
        .over(partition_by=cost.session_id, order_by=cost.revision.desc())
        .label("rank"),
    ).where(cost.partner_id == scope.partner_id, cost.asset_id == asset.id)
    expense_revisions = select(
        expense.id,
        expense.local_date,
        expense.charging_session_id,
        func.row_number()
        .over(
            partition_by=(expense.owner_key, expense.entry_id),
            order_by=expense.revision.desc(),
        )
        .label("rank"),
    ).where(expense.partner_id == scope.partner_id, expense.asset_id == asset.id)
    historical = historical_charges(db, scope.partner_id, asset.id)
    if driver_id:
        cost_revisions = cost_revisions.where(
            cost.driver_id == driver_id, cost.user_id == scope.user_id
        )
        expense_revisions = expense_revisions.where(expense.owner_key == driver_id)
        historical = historical.filter(
            charge.driver_id == driver_id, charge.user_id == scope.user_id
        )
    costs, expenses = cost_revisions.subquery(), expense_revisions.subquery()
    visible_expenses = select(null(), null(), expenses.c.id).where(
        expenses.c.rank == 1, expenses.c.local_date.between(start_date, end_date)
    )
    if driver_id:
        # Apply ownership to the latest revision, including admin-authored
        # payments. An entry can be voided and relinked to another session.
        visible_expenses = visible_expenses.where(
            expenses.c.charging_session_id.is_(None)
            | select(charge.id)
            .where(
                charge.id == expenses.c.charging_session_id,
                charge.user_id == scope.user_id,
                charge.driver_id == driver_id,
            )
            .exists()
        )
    # A compound SELECT takes one statement snapshot even at PostgreSQL's
    # READ COMMITTED isolation. The virtual historical receipt is included in
    # that same snapshot, including when its first payment is being recorded.
    refs = union_all(
        select(
            costs.c.id.label("cost_id"),
            costs.c.session_id.label("session_id"),
            null().label("expense_id"),
        ).where(costs.c.rank == 1),
        visible_expenses,
        historical.with_entities(null(), charge.id, null()).statement,
    ).subquery()
    statement = (
        select(cost, charge, expense)
        .select_from(refs)
        .outerjoin(cost, cost.id == refs.c.cost_id)
        .outerjoin(charge, charge.id == refs.c.session_id)
        .outerjoin(expense, expense.id == refs.c.expense_id)
        .where(refs.c.expense_id.is_not(None) | not_cancelled())
    )
    partner = db.get(FinancePartner, scope.partner_id)
    receipts, payments = [], []
    for row, session, payment in db.execute(statement):
        if payment is not None:
            payments.append(payment)
        else:
            row = row or initial_receipt(partner, asset.id, session)
            current = enrolled(asset, session)
            can_edit = scope.is_admin or bool(driver_id and current)
            receipts.append(
                (row, session, receipt_view(row, can_edit, can_edit and current))
            )
    receipts.sort(key=lambda entry: (entry[1].ended_at, entry[1].id))
    return receipts, payments


def consumption_details(receipts, trip, currency, consumed, distance_km=None):
    if not trip:
        return None
    prior, linked = None, None
    for row, charge, view in receipts:
        if (
            row.driver_id != trip.driver_id
            or row.user_id != trip.user_id
            or charge.vehicle_id != trip.vehicle_id
            or view["currency"] != currency
            or view["status"] not in {"manual", "estimated"}
            or view["amount"] is None
            or not view["energy_kwh"]
            or not view["charging_efficiency"]
        ):
            continue
        if (
            charge.trip_session_id == trip.id
            and trip.ended_at is not None
            and trip.started_at <= charge.started_at <= trip.ended_at
        ):
            linked = view
        elif trip.started_at - timedelta(days=7) <= charge.ended_at <= trip.started_at:
            prior = view
    view = linked or prior
    if view is None:
        return None
    energy_model=None
    if consumed is None:
        model=(view.get('costing') or {}).get('energy',{}).get('inputs')
        if not model or distance_km is None:return None
        from app.services.charging_costing import EnergyInputs,energy_breakdown
        from pydantic import ValidationError
        try:
            inputs={**model,'distance_km':distance_km,'duration_minutes':max(0,(trip.ended_at-trip.started_at).total_seconds()/60),'measured_net_kwh':None,'measured_discharge_kwh':None,'measured_regen_kwh':None}
            energy_model=energy_breakdown(EnergyInputs.model_validate(inputs));consumed=energy_model['net_battery_kwh']
        except (ValidationError,ValueError,TypeError):return None
    # Manual payment JSON and older pricing bases can contain invalid numeric strings.
    try:
        energy = dec(view["energy_kwh"])
        efficiency = dec(view["charging_efficiency"])
        usage = dec(consumed)
        amount = dec(view["amount"])
        if not all(value.is_finite() for value in (energy, efficiency, usage, amount)):
            return None
        if energy <= 0 or efficiency <= 0 or amount < 0:
            return None
        cost = max(usage, 0) * amount / (energy * efficiency)
        return dict(cost=cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),session_id=view["session_id"],energy_kwh=float(usage),energy_model=energy_model)
    except DecimalException:
        return None


def consumption_quote(receipts, trip, currency, consumed):
    detail=consumption_details(receipts,trip,currency,consumed)
    return (detail['cost'],detail['session_id']) if detail else None


def consumption_estimate(receipts, trip, currency, consumed):
    """Preserve the numeric JSON representation used by existing consumers."""
    quote=consumption_quote(receipts,trip,currency,consumed)
    return (float(quote[0]),quote[1]) if quote is not None else None
