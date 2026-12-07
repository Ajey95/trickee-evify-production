"""Retry durable pending charging estimates with python -m app.workers.charging_costs."""

import logging
from sqlalchemy import exists, select
from sqlalchemy.orm import aliased
from app import database
from app.config import get_settings
from app.models import FinanceChargingCost, MobileChargingSession
from app.models.finance import FinanceAsset, FinancePartner
from app.services.finance_charging import resolve_pending
from app.services.charging_sessions import not_cancelled


def resolve_one(receipt_id):
    if not get_settings().finance_enabled:
        return False
    try:
        with database.SessionLocal() as db:
            return resolve_pending(db, receipt_id)
    except Exception:
        # Completion and its pending revision already committed. Worker retries
        # use a fresh session and never pass provider bodies into application logs.
        logging.getLogger(__name__).warning("Charging receipt resolution deferred")
        return False


def run_once(limit=50):
    if not get_settings().finance_enabled:
        return 0
    cost = FinanceChargingCost
    later = aliased(cost)
    with database.SessionLocal() as db:
        ids = (
            db.query(cost.id)
            .join(FinanceAsset, FinanceAsset.id == cost.asset_id)
            .join(FinancePartner, FinancePartner.id == cost.partner_id)
            .join(MobileChargingSession, MobileChargingSession.id == cost.session_id)
            .filter(
                cost.status == "pending",
                not_cancelled(),
                FinanceAsset.enrollment_active.is_(True),
                FinancePartner.is_active.is_(True),
                (
                    FinanceAsset.enrolled_at.is_(None)
                    | (FinanceAsset.enrolled_at <= MobileChargingSession.started_at)
                ),
                FinanceAsset.operational_driver_id == cost.driver_id,
                FinanceAsset.operational_vehicle_id == MobileChargingSession.vehicle_id,
                ~exists(
                    select(later.id).where(
                        later.asset_id == cost.asset_id,
                        later.session_id == cost.session_id,
                        later.revision > cost.revision,
                    )
                ),
            )
            .order_by(cost.created_at, cost.id)
            .limit(limit)
            .all()
        )
    return sum(resolve_one(row.id) for row in ids)


if __name__ == "__main__":
    print(f"Resolved {run_once()} pending charging receipts")
