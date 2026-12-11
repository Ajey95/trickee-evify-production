"""Retry durable pending charging estimates with python -m app.workers.charging_costs."""

import logging
import os
from sqlalchemy import exists, select
from sqlalchemy.orm import aliased
from app import database
from app.config import get_settings
from app.models import FinanceChargingCost, MobileChargingSession
from app.models.finance import FinanceAsset, FinancePartner
from app.services.finance_charging import resolve_pending
from app.services.charging_sessions import not_cancelled


def resolve_one(receipt_id, actor_id=None):
    if not get_settings().finance_enabled:
        return False
    try:
        if actor_id is None and os.environ.get("CHARGING_WORKER_DATABASE_URL"):
            from app.services.serving_workers import worker_session
            with worker_session("charging", receipt_id) as db:
                return resolve_pending(db, receipt_id)
        with database.SessionLocal() as db:
            if db.get_bind().dialect.name == "postgresql":
                if not actor_id:
                    raise ValueError("Dedicated charging worker identity required")
                from app.services.serving_access import bind_actor
                bind_actor(db, actor_id, "POST:charging-receipt-resolve", receipt_id, receipt=receipt_id)
            return resolve_pending(db, receipt_id)
    except Exception:
        # Completion and its pending revision already committed. Worker retries
        # use a fresh session and never pass provider bodies into application logs.
        logging.getLogger(__name__).warning("Charging receipt resolution deferred")
        return False


def run_once(limit=50):
    if not get_settings().finance_enabled:
        return 0
    if not 1 <= limit <= 1000:
        raise ValueError("Worker batch must be between 1 and 1000")
    if os.environ.get("CHARGING_WORKER_DATABASE_URL"):
        from app.services.serving_workers import candidates
        return sum(resolve_one(receipt) for receipt in candidates("charging", limit))
    cost = FinanceChargingCost
    later = aliased(cost)
    with database.SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql":
            raise ValueError("Dedicated charging worker database is not provisioned")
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
