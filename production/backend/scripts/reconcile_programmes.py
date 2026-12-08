"""Consume a finite number of queued trips for one isolated worker tenant."""

import argparse
import os
from sqlalchemy import create_engine, select, func
from app.models.programmes import ProgrammeTrip
from sqlalchemy.orm import Session
from app.services.programme_worker import reconcile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tenant", required=True)
    p.add_argument("--limit", type=int, default=100)
    args = p.parse_args()
    engine = create_engine(
        os.environ["PROGRAMME_WORKER_DATABASE_URL"], hide_parameters=True
    )
    try:
        with Session(engine) as db:
            count = reconcile(db, args.tenant, args.limit)
            remaining = db.scalar(
                select(func.count())
                .select_from(ProgrammeTrip)
                .filter_by(partner_id=args.tenant, pending=True)
            )
            print(f"processed={count} remaining_pending={remaining}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
