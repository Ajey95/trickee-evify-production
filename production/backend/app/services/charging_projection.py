"""Read immutable purchase revisions once per asset for day and trip projections."""

from datetime import timedelta
from sqlalchemy import func
from app.models import FinanceChargingCost, MobileChargingSession
from app.services.finance_charging import (
    receipt_view,
    enrolled,
    historical_charges,
    initial_receipt,
)
from app.models.finance import FinancePartner
from app.services.finance_energy import dec, money


def charging_rows(db, scope, asset, driver_id=None):
    c = FinanceChargingCost
    query = db.query(c.session_id, func.max(c.revision).label("revision")).filter_by(
        partner_id=scope.partner_id, asset_id=asset.id
    )
    if driver_id:
        query = query.filter_by(driver_id=driver_id, user_id=scope.user_id)
    latest = query.group_by(c.session_id).subquery()
    rows = (
        db.query(c, MobileChargingSession)
        .join(
            latest,
            (latest.c.session_id == c.session_id) & (latest.c.revision == c.revision),
        )
        .join(MobileChargingSession, MobileChargingSession.id == c.session_id)
        .filter(c.partner_id == scope.partner_id, c.asset_id == asset.id)
        .order_by(MobileChargingSession.ended_at, c.session_id)
        .all()
    )
    historical = historical_charges(db, scope.partner_id, asset.id)
    if driver_id:
        historical = historical.filter(
            MobileChargingSession.driver_id == driver_id,
            MobileChargingSession.user_id == scope.user_id,
        )
    partner = db.get(FinancePartner, scope.partner_id)
    rows.extend(
        (initial_receipt(partner, asset.id, charge), charge) for charge in historical
    )
    rows.sort(key=lambda pair: (pair[1].ended_at, pair[1].id))
    return [
        (
            row,
            charge,
            receipt_view(
                row, scope.is_admin or bool(driver_id and enrolled(asset, charge))
            ),
        )
        for row, charge in rows
    ]


def consumption_estimate(receipts, trip, currency, consumed):
    if consumed is None or not trip:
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
        if charge.trip_session_id == trip.id:
            linked = view
        elif trip.started_at - timedelta(days=7) <= charge.ended_at <= trip.started_at:
            prior = view
    view = linked or prior
    if view is None:
        return None
    battery_kwh = dec(view["energy_kwh"]) * dec(view["charging_efficiency"])
    return money(max(dec(consumed), 0) * dec(view["amount"]) / battery_kwh), view[
        "session_id"
    ]
