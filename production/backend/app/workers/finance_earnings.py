"""Run with python -m app.workers.finance_earnings. No production provider selected."""

import logging
import os
from datetime import datetime
from sqlalchemy import or_
from app.database import SessionLocal
from app.config import get_settings
from app.models.finance import FinanceEarningsOutbox
from app.services.finance_completion import collect_job

log = logging.getLogger(__name__)


def run_once():
    if not get_settings().finance_enabled:
        return 0
    if os.environ.get("EARNINGS_WORKER_DATABASE_URL"):
        from app.services.serving_workers import candidates, worker_session
        ids = candidates("earnings", 50)
        for job_id in ids:
            with worker_session("earnings", job_id) as db:
                collect_job(db, job_id, connector=None)
        return len(ids)
    with SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql":
            raise ValueError("Dedicated earnings worker database is not provisioned")
        now = datetime.utcnow()
        ids = [
            r[0]
            for r in db.query(FinanceEarningsOutbox.id)
            .filter(
                FinanceEarningsOutbox.status.in_(
                    [
                        "queued",
                        "retry_wait",
                        "awaiting_bill",
                        "awaiting_reference",
                        "processing",
                    ]
                ),
                FinanceEarningsOutbox.next_attempt_at <= now,
                or_(
                    FinanceEarningsOutbox.lease_until.is_(None),
                    FinanceEarningsOutbox.lease_until <= now,
                ),
            )
            .order_by(FinanceEarningsOutbox.next_attempt_at)
            .limit(50)
            .all()
        ]
    for job_id in ids:
        with SessionLocal() as db:
            collect_job(db, job_id, connector=None)
    return len(ids)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(f"processed={run_once()}")
