"""One serialized forward migration with pinned target and finance invariant checks."""
import argparse
import json
import os

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from scripts.provision_planner import identifier


def upgrade_locked(url, database, schema, expected_from, expected_to):
    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql" or parsed.database != database:
        raise ValueError("Unexpected migration database")
    engine = create_engine(parsed, hide_parameters=True, isolation_level="AUTOCOMMIT")
    config = Config("alembic.ini")
    if ScriptDirectory.from_config(config).get_current_head() != expected_to:
        raise ValueError("Migration artifact head differs from manifest")
    key = "voice-forward:"+database+":"+schema
    s = identifier(schema)
    try:
        with engine.connect() as lock:
            if lock.scalar(text("SELECT current_schema()")) != schema:
                raise ValueError("Unexpected migration schema")
            if not lock.scalar(text("SELECT pg_try_advisory_lock(hashtextextended(:key,0))"), {"key": key}):
                raise ValueError("Another release migration is already active")
            try:
                heads = lock.exec_driver_sql(f"SELECT version_num FROM {s}.alembic_version").scalars().all()
                if heads != [expected_from] or expected_from == expected_to:
                    raise ValueError("Unexpected source migration head")
                names = [t for t in inspect(lock).get_table_names(schema=schema) if t.startswith("finance_") and not t.startswith("finance_plann")]
                def counts():
                    return {t: lock.exec_driver_sql(f"SELECT count(*) FROM {s}.{identifier(t)}").scalar() for t in sorted(names)}
                before = counts()
                # env.py honors this explicit existing connection. The same
                # session-level mutex spans head precheck, all DDL and postcheck.
                config.attributes["connection"] = lock
                # AUTOCOMMIT is only for the session mutex; the migration uses a
                # separate transaction on the same pinned database/schema.
                with engine.connect().execution_options(isolation_level="READ COMMITTED") as migration:
                    config.attributes["connection"] = migration
                    command.upgrade(config, expected_to)
                after = counts()
                heads = lock.exec_driver_sql(f"SELECT version_num FROM {s}.alembic_version").scalars().all()
                if heads != [expected_to] or before != after:
                    raise ValueError("Post-migration finance/head invariant failed; retain bridge and fix forward")
                return {"database": database, "schema": schema, "head": heads[0], "finance_counts": after}
            finally:
                lock.execute(text("SELECT pg_advisory_unlock(hashtextextended(:key,0))"), {"key": key})
    finally:
        engine.dispose()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database", required=True)
    p.add_argument("--schema", required=True)
    p.add_argument("--from-head", required=True)
    p.add_argument("--to-head", required=True)
    args = p.parse_args()
    result = upgrade_locked(os.environ["SERVING_DDL_DATABASE_URL"], args.database, args.schema, args.from_head, args.to_head)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
