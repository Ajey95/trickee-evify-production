"""Preview/apply the native worker's exact function-only capability."""

import argparse
import json
import os
from sqlalchemy import create_engine, text
from scripts.provision_serving import verify_login, _strict_schema, _grant_options
from scripts.provision_planner import identifier
from scripts.road_acl import HEAD, verify_schema, schema_predicate

FUNCTIONS = {
    "road_claim": "text",
    "road_complete": "text,text,jsonb,text",
    "road_worker_state": "",
}


def provision(
    c, login, *, expected_database, expected_schema, expected_head, apply=False
):
    s, r = identifier(expected_schema), identifier(login)
    if (
        expected_head not in {HEAD, '0028_finance_reports'}
        or c.scalar(text("SELECT current_database()")) != expected_database
        or c.scalar(text("SELECT current_schema()")) != expected_schema
        or c.exec_driver_sql(f"SELECT version_num FROM {s}.alembic_version")
        .scalars()
        .all()
        != [expected_head]
    ):
        raise ValueError("Unexpected native worker target/head")
    verify_schema(c, expected_schema)
    verify_login(c, login, expected_schema)
    _strict_schema(c, expected_schema)
    if c.scalar(
        text(
            "SELECT EXISTS(SELECT FROM pg_class x WHERE x.relnamespace=to_regnamespace(:s) AND x.relkind IN ('r','p','v','m','f') AND (has_any_column_privilege(:r,x.oid,'SELECT,INSERT,UPDATE,REFERENCES') OR has_table_privilege(:r,x.oid,'DELETE,TRUNCATE,TRIGGER')))"
        ),
        {"s": expected_schema, "r": login},
    ):
        raise ValueError(
            "Native worker must not share direct API/private/worker authority"
        )
    if c.scalar(
        text(
            "SELECT EXISTS(SELECT FROM pg_proc p WHERE p.pronamespace=to_regnamespace(:s) AND p.proname NOT IN ('road_claim','road_complete','road_worker_state') AND has_function_privilege(:r,p.oid,'EXECUTE'))"
        ),
        {"s": expected_schema, "r": login},
    ):
        raise ValueError("Native worker has unrelated routine authority")
    relations, routines = _grant_options(c, login, expected_schema)
    if relations or routines:
        raise ValueError("Native worker grant option forbidden")
    if c.scalar(
        text(
            "SELECT EXISTS(SELECT FROM pg_default_acl d,LATERAL aclexplode(d.defaclacl) a WHERE d.defaclnamespace IN (0,to_regnamespace(:s)) AND a.grantee<>d.defaclrole)"
        ),
        {"s": expected_schema},
    ):
        raise ValueError("Reviewed default ACL required")
    plan = dict(
        database=expected_database,
        schema=expected_schema,
        head=expected_head,
        login=login,
        apply=apply,
        objects=[],
        routines=[k + "(" + v + ")" for k, v in FUNCTIONS.items()],
        fleet_slots=2,
        lease_seconds=30,
        queue_seconds=120,
        attempt_limit=3,
    )
    if not apply:
        return plan
    road_shape = schema_predicate(expected_schema)
    with c.begin_nested():
        c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": "voice-serving-acl:" + expected_database},
        )
        c.exec_driver_sql(f"""CREATE OR REPLACE FUNCTION {s}.road_worker_state() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
          SELECT jsonb_build_object('database',current_database(),'schema','{expected_schema}','login',session_user,'head',(SELECT version_num FROM {s}.alembic_version),
          'restricted',({road_shape}) AND EXISTS(SELECT FROM pg_roles r WHERE r.rolname=session_user AND r.rolcanlogin AND NOT (r.rolsuper OR r.rolbypassrls OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication)
           AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
           AND NOT has_schema_privilege(r.oid,'{expected_schema}','CREATE') AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
           AND NOT EXISTS(SELECT FROM pg_class x WHERE x.relnamespace='{s}'::regnamespace AND (x.relowner=r.oid OR (x.relkind IN ('r','p','v','m','f') AND has_any_column_privilege(r.oid,x.oid,'SELECT,INSERT,UPDATE,REFERENCES'))))
           AND has_function_privilege(r.oid,'{s}.road_claim(text)','EXECUTE') AND has_function_privilege(r.oid,'{s}.road_complete(text,text,jsonb,text)','EXECUTE')
           AND NOT EXISTS(SELECT FROM pg_proc p WHERE p.pronamespace='{s}'::regnamespace AND p.proname NOT IN ('road_claim','road_complete','road_worker_state') AND has_function_privilege(r.oid,p.oid,'EXECUTE'))))
        $$""")
        c.exec_driver_sql(f"REVOKE ALL ON FUNCTION {s}.road_worker_state() FROM PUBLIC")
        for name, sig in FUNCTIONS.items():
            c.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {s}.{name}({sig}) TO {r}")
        c.exec_driver_sql(f"GRANT USAGE ON SCHEMA {s} TO {r}")
        c.exec_driver_sql(
            f"GRANT CONNECT ON DATABASE {identifier(expected_database)} TO {r}"
        )
    return plan


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("login", "database", "schema", "head"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    e = create_engine(os.environ["SERVING_DDL_DATABASE_URL"], hide_parameters=True)
    try:
        with e.begin() as c:
            if not a.apply:
                c.exec_driver_sql("SET TRANSACTION READ ONLY")
            plan = provision(
                c,
                a.login,
                expected_database=a.database,
                expected_schema=a.schema,
                expected_head=a.head,
                apply=a.apply,
            )
        print(json.dumps(plan, sort_keys=True))
    finally:
        e.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(json.dumps({"state": "road_worker_provision_unavailable"}))
        raise SystemExit(1) from None
