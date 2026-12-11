"""Finite private reconciliation before enabling current-head authority."""
import argparse
import json
import os

from sqlalchemy import create_engine, text
from scripts.provision_planner import identifier


def reconcile(c, *, database, schema, batch=1000):
    if not 1 <= batch <= 5000 or c.scalar(text("SELECT current_database()")) != database or c.scalar(text("SELECT current_schema()")) != schema:
        raise ValueError("Unexpected reconciliation target/batch")
    s = identifier(schema)
    if c.exec_driver_sql(f"SELECT version_num FROM {s}.alembic_version").scalars().all() not in (["0026_programme_statement_clock"],["0027_road_authority"],["0028_finance_reports"]):
        raise ValueError("Current migration head required")
    pending = f"""FROM {s}.security_events e JOIN {s}.vehicles v ON v.id=e.metadata->>'vehicle_id'
      WHERE e.event_type='bridge_vehicle_fault_v1' AND NOT EXISTS(SELECT FROM {s}.vehicle_safety_fault_events f
       WHERE f.vehicle_id=v.id AND f.observation_key=e.metadata->>'observation_key')"""
    ids = c.execute(text("SELECT e.id "+pending+" ORDER BY e.created_at,e.id LIMIT :batch"), {"batch":batch}).scalars().all()
    for event_id in ids:
        if not c.scalar(text(f"SELECT {s}.serving_bridge_apply_fault(:event)"), {"event":event_id}):
            raise ValueError("Fault reconciliation failed closed")
    return {"processed":len(ids), "remaining":c.scalar(text("SELECT count(*) "+pending))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",required=True)
    parser.add_argument("--schema",required=True)
    parser.add_argument("--batch",type=int,default=1000)
    args=parser.parse_args()
    engine=create_engine(os.environ["SERVING_DDL_DATABASE_URL"],hide_parameters=True)
    try:
        with engine.begin() as c:
            result=reconcile(c,database=args.database,schema=args.schema,batch=args.batch)
        print(json.dumps(result,sort_keys=True))
        if result["remaining"]:
            raise SystemExit(1)
    finally:
        engine.dispose()


if __name__=="__main__":
    main()
