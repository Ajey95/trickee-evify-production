"""Install one finance worker capability under a dedicated LOGIN, private DDL runner only."""
import argparse
import json
import os
from sqlalchemy import create_engine, text, inspect
from scripts.provision_planner import identifier
from scripts.provision_serving import verify_login, _strict_schema

SUPPORTED_HEADS = {"0018_finance_charging_costs", "0026_programme_statement_clock", "0027_road_authority", "0028_finance_reports"}


def _provision_worker(c, login, kind, *, expected_database, expected_schema, expected_head, apply=False):
    if kind not in {"charging", "earnings"}:
        raise ValueError("Named worker required")
    if c.scalar(text("SELECT current_database()")) != expected_database or c.scalar(text("SELECT current_schema()")) != expected_schema:
        raise ValueError("Unexpected worker database/schema")
    schema_name = expected_schema
    if expected_head not in SUPPORTED_HEADS:
        raise ValueError("Unsupported worker migration head")
    if c.exec_driver_sql(f"SELECT version_num FROM {identifier(schema_name)}.alembic_version").scalars().all() != [expected_head]:
        raise ValueError("Unexpected worker migration head")
    verify_login(c, login, schema_name)
    _strict_schema(c, schema_name)
    s, role = identifier(schema_name), identifier(login)
    run = lambda sql: c.execute(text(sql))
    reads = {"finance_partners", "finance_assets", "finance_earnings_outbox", "finance_ride_earnings"} if kind == "earnings" else {"finance_partners", "finance_assets", "finance_charging_costs", "mobile_charging_sessions", "finance_rate_cards", "finance_charging_tariffs", "telemetry", "vehicles"}
    for tab in inspect(c).get_table_names(schema=schema_name):
        relation = f"{s}.{identifier(tab)}"
        if c.scalar(text("SELECT has_table_privilege(:r,:t,'DELETE,TRUNCATE,TRIGGER,REFERENCES')"), {"r": login, "t": relation}):
            raise ValueError("Worker has destructive/unrelated authority")
        if tab not in reads and c.scalar(text("SELECT has_any_column_privilege(:r,:t,'SELECT,INSERT,UPDATE,REFERENCES')"), {"r": login, "t": relation}):
            raise ValueError("Worker has direct private/unrelated table authority")
    if c.scalar(text("""SELECT EXISTS(SELECT FROM pg_default_acl d,LATERAL aclexplode(d.defaclacl) a
      WHERE d.defaclnamespace IN (0,to_regnamespace(:s)) AND a.grantee<>d.defaclrole)"""), {"s": schema_name}):
        raise ValueError("Worker installation requires reviewed default ACLs")
    if c.scalar(text("""SELECT EXISTS(SELECT FROM pg_proc p WHERE p.pronamespace=to_regnamespace(:s)
      AND (p.proname LIKE 'planner_%' OR p.proname LIKE 'planning_%' OR p.proname LIKE 'programme_%' OR p.proname IN ('serving_runtime_state','road_claim','road_complete',:other))
      AND has_function_privilege(:r,p.oid,'EXECUTE'))"""), {"s": schema_name, "r": login, "other": "serving_"+("earnings" if kind == "charging" else "charging")+"_capability"}):
        raise ValueError("Worker cannot share API/private/other worker authority")
    updates = {"finance_partners": {"is_active"}, "finance_assets": {"enrollment_active"}, "finance_earnings_outbox": {"status", "next_attempt_at", "last_error", "lease_owner", "lease_until", "attempt_count", "resolved_earnings_id"}}
    insert_table = "finance_charging_costs" if kind == "charging" else "finance_ride_earnings"
    for row in c.execute(text("""SELECT x.relname,a.attname,has_column_privilege(:r,x.oid,a.attnum,'SELECT') sel,
      has_column_privilege(:r,x.oid,a.attnum,'INSERT') ins,has_column_privilege(:r,x.oid,a.attnum,'UPDATE') upd
      FROM pg_class x JOIN pg_attribute a ON a.attrelid=x.oid AND a.attnum>0 AND NOT a.attisdropped
      WHERE x.relnamespace=to_regnamespace(:s) AND x.relkind IN ('r','p')"""), {"r": login, "s": schema_name}):
        if (row.sel and row.relname == "telemetry" and row.attname not in {"recorded_at", "current", "battery_voltage", "charge_plug", "driver_id", "vehicle_id"}) or (row.ins and row.relname != insert_table) or (row.upd and row.attname not in updates.get(row.relname, set())):
            raise ValueError("Worker has unsupported column authority")
    for row in c.execute(text("""SELECT x.relname,p.polname FROM pg_policy p JOIN pg_class x ON x.oid=p.polrelid
      WHERE x.relnamespace=to_regnamespace(:s) AND (0=ANY(p.polroles) OR (SELECT oid FROM pg_roles WHERE rolname=:r)=ANY(p.polroles)) AND p.polname NOT LIKE 'worker_%'"""), {"s": schema_name, "r": login}):
        if row.relname in reads:
            raise ValueError("Unexpected worker-applicable policy")
    objects, policies = [], []
    for tab in sorted(reads):
        columns = sorted(col['name'] for col in inspect(c).get_columns(tab, schema=schema_name))
        selected = sorted({"recorded_at", "current", "battery_voltage", "charge_plug", "driver_id", "vehicle_id"}) if tab == "telemetry" else columns
        changed = sorted(updates.get(tab, set()))
        inserted = columns if tab == insert_table else []
        objects.append({"table": tab, "select": selected, "insert": inserted, "update": changed, "rls": True})
        predicate = f"{s}.serving_worker_row('{tab}',to_jsonb({identifier(tab)}))"
        policies.append({"table": tab, "name": "worker_read_"+login[:28], "operation": "SELECT", "using": predicate, "check": None})
        if changed:
            policies.append({"table": tab, "name": "worker_update_"+login[:28], "operation": "UPDATE", "using": predicate, "check": predicate if tab == 'finance_earnings_outbox' else 'false'})
        if inserted:
            policies.append({"table": tab, "name": "worker_insert_"+login[:28], "operation": "INSERT", "using": None, "check": predicate})
    plan = {"database": expected_database, "schema": schema_name, "head": expected_head, "login": login, "kind": kind, "apply": apply,
            "objects": objects, "policies": policies,
            "routines": ["serving_"+kind+"_capability()", "serving_worker_state()", "serving_worker_target()", "serving_worker_candidates(text,integer)", "serving_worker_row(text,jsonb)"],
            "schema_privileges": ["USAGE"], "database_privileges": ["CONNECT"], "candidate_limit": 1000, "telemetry_hours": 24}
    plan['routine_definitions'] = [{"routine": name, "operation": "create_or_replace", "execute_to_login": True} for name in plan['routines']]
    other = 'earnings' if kind == 'charging' else 'charging'
    if not c.scalar(text("SELECT to_regprocedure(:name) IS NOT NULL"), {"name": f"{s}.serving_{other}_capability()"}):
        plan['routine_definitions'].append({"routine": f"serving_{other}_capability()", "operation": "create", "execute_to_login": False})
    if not apply:
        return plan
    c.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": "voice-serving-acl:" + expected_database})
    def fn(name, args, sig, returns, body, *, grant=True):
        run(f"CREATE OR REPLACE FUNCTION {s}.{name}({args}) RETURNS {returns} LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$ {body} $$")
        run(f"REVOKE ALL ON FUNCTION {s}.{name}({sig}) FROM PUBLIC")
        if grant:
            run(f"GRANT EXECUTE ON FUNCTION {s}.{name}({sig}) TO {role}")
    # Capability is bound to real session_user through EXECUTE ACL. Sharing the
    # implementation across dedicated workers never shares the capability ACL.
    ready = f"""SELECT EXISTS(SELECT FROM pg_roles r WHERE r.rolname=session_user AND r.rolcanlogin
      AND NOT (r.rolsuper OR r.rolbypassrls OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication)
      AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
      AND NOT has_schema_privilege(r.oid,'{schema_name}','CREATE') AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
      AND NOT EXISTS(SELECT FROM pg_class x WHERE x.relnamespace='{s}'::regnamespace AND x.relowner=r.oid))"""
    fn("serving_"+kind+"_capability", "", "", "boolean", ready)
    for other in {"charging", "earnings"}-{kind}:
        if not c.scalar(text("SELECT to_regprocedure(:name) IS NOT NULL"), {"name": f"{s}.serving_{other}_capability()"}):
            fn("serving_"+other+"_capability", "", "", "boolean", ready, grant=False)
    fn("serving_worker_state", "", "", "jsonb", f"SELECT jsonb_build_object('database',current_database(),'schema','{schema_name}','login',session_user,'head',(SELECT version_num FROM {s}.alembic_version))")
    permitted = lambda k: f"has_function_privilege(session_user,'{s}.serving_{k}_capability()','EXECUTE')"
    charging = f"""SELECT z.id,z.partner_id,z.asset_id,z.session_id,z.user_id,z.driver_id,a.operational_vehicle_id vehicle_id,t.started_at,t.ended_at
      FROM {s}.finance_charging_costs z JOIN {s}.finance_assets a ON a.id=z.asset_id AND a.partner_id=z.partner_id
      JOIN {s}.finance_partners p ON p.id=a.partner_id JOIN {s}.mobile_charging_sessions t ON t.id=z.session_id
      WHERE {permitted('charging')} AND z.id=nullif(current_setting('serving.receipt',true),'')
      AND z.status='pending' AND p.is_active AND a.enrollment_active AND a.data_tag='finance'
      AND a.operational_driver_id=z.driver_id AND a.operational_vehicle_id=t.vehicle_id
      AND z.user_id=t.user_id AND z.driver_id=t.driver_id AND (a.enrolled_at IS NULL OR a.enrolled_at<=t.started_at)
      AND t.ended_at IS NOT NULL AND t.context->>'cancelled_at' IS NULL
      AND NOT EXISTS(SELECT FROM {s}.finance_charging_costs n WHERE n.partner_id=z.partner_id AND n.asset_id=z.asset_id AND n.session_id=z.session_id AND n.revision>z.revision)"""
    earnings = f"""SELECT j.id,j.partner_id,j.asset_id,NULL::varchar session_id,NULL::varchar user_id,a.operational_driver_id driver_id,a.operational_vehicle_id vehicle_id,j.completed_at started_at,j.completed_at ended_at
      FROM {s}.finance_earnings_outbox j JOIN {s}.finance_assets a ON a.id=j.asset_id AND a.partner_id=j.partner_id
      JOIN {s}.finance_partners p ON p.id=j.partner_id WHERE {permitted('earnings')} AND j.id=nullif(current_setting('serving.job',true),'') AND p.is_active AND a.enrollment_active AND a.data_tag='finance'"""
    fn("serving_worker_target", "", "", "TABLE(id varchar,partner_id varchar,asset_id varchar,session_id varchar,user_id varchar,driver_id varchar,vehicle_id varchar,started_at timestamp,ended_at timestamp)", charging+" UNION ALL "+earnings)
    fn("serving_worker_candidates", "kind text,batch integer", "text,integer", "TABLE(id varchar)", f"""
      SELECT z.id FROM {s}.finance_charging_costs z JOIN {s}.finance_assets a ON a.id=z.asset_id AND a.partner_id=z.partner_id
      JOIN {s}.finance_partners p ON p.id=z.partner_id JOIN {s}.mobile_charging_sessions t ON t.id=z.session_id
      WHERE kind='charging' AND batch BETWEEN 1 AND 1000 AND {permitted('charging')} AND z.status='pending'
      AND p.is_active AND a.enrollment_active AND a.data_tag='finance' AND a.operational_driver_id=z.driver_id AND a.operational_vehicle_id=t.vehicle_id
      AND (a.enrolled_at IS NULL OR a.enrolled_at<=t.started_at) AND t.ended_at IS NOT NULL AND t.context->>'cancelled_at' IS NULL
      AND z.user_id=t.user_id AND z.driver_id=t.driver_id
      AND NOT EXISTS(SELECT FROM {s}.finance_charging_costs n WHERE n.partner_id=z.partner_id AND n.asset_id=z.asset_id AND n.session_id=z.session_id AND n.revision>z.revision)
      UNION ALL SELECT j.id FROM {s}.finance_earnings_outbox j JOIN {s}.finance_assets a ON a.id=j.asset_id AND a.partner_id=j.partner_id JOIN {s}.finance_partners p ON p.id=j.partner_id
      WHERE kind='earnings' AND batch BETWEEN 1 AND 1000 AND {permitted('earnings')} AND p.is_active AND a.enrollment_active AND a.data_tag='finance'
      AND j.status IN ('queued','retry_wait','awaiting_bill','awaiting_reference','processing') AND j.next_attempt_at<=timezone('UTC',statement_timestamp())
      AND (j.lease_until IS NULL OR j.lease_until<=timezone('UTC',statement_timestamp())) ORDER BY id LIMIT greatest(0,least(batch,1000))
    """)
    fn("serving_worker_row", "tab text,r jsonb", "text,jsonb", "boolean", f"""
      SELECT EXISTS(SELECT FROM {s}.serving_worker_target() w WHERE CASE
       WHEN tab='finance_partners' THEN r->>'id'=w.partner_id
       WHEN tab='finance_assets' THEN r->>'id'=w.asset_id AND r->>'partner_id'=w.partner_id
       WHEN tab='vehicles' THEN r->>'id'=w.vehicle_id
       WHEN tab='mobile_charging_sessions' THEN r->>'id'=w.session_id AND r->>'user_id'=w.user_id
       WHEN tab='telemetry' THEN r->>'vehicle_id'=w.vehicle_id AND r->>'driver_id'=w.driver_id AND (r->>'recorded_at')::timestamp BETWEEN greatest(w.started_at,w.ended_at-interval '24 hours') AND w.ended_at
       WHEN tab IN ('finance_rate_cards','finance_charging_tariffs') THEN r->>'partner_id'=w.partner_id AND (r->>'asset_id' IS NULL OR r->>'asset_id'=w.asset_id)
       WHEN tab='finance_charging_costs' THEN r->>'partner_id'=w.partner_id AND r->>'asset_id'=w.asset_id AND r->>'session_id'=w.session_id AND r->>'user_id'=w.user_id
       WHEN tab='finance_earnings_outbox' THEN r->>'id'=w.id AND r->>'partner_id'=w.partner_id AND r->>'asset_id'=w.asset_id
       WHEN tab='finance_ride_earnings' THEN r->>'partner_id'=w.partner_id AND r->>'asset_id'=w.asset_id AND EXISTS(SELECT FROM {s}.finance_earnings_outbox j WHERE j.id=w.id AND j.ride_id=r->>'ride_id' AND j.source=r->>'source')
       ELSE false END)
    """)
    run(f"GRANT USAGE ON SCHEMA {s} TO {role}")
    run(f"GRANT CONNECT ON DATABASE {identifier(c.engine.url.database)} TO {role}")
    for tab in sorted(reads):
        relation = f"{s}.{identifier(tab)}"
        pred = f"{s}.serving_worker_row('{tab}',to_jsonb({identifier(tab)}))"
        run(f"ALTER TABLE {relation} ENABLE ROW LEVEL SECURITY")
        columns = " (recorded_at,current,battery_voltage,charge_plug,driver_id,vehicle_id)" if tab == "telemetry" else ""
        run(f"GRANT SELECT{columns} ON {relation} TO {role}")
        policy = identifier("worker_read_"+login[:28])
        run(f"DROP POLICY IF EXISTS {policy} ON {relation}")
        run(f"CREATE POLICY {policy} ON {relation} FOR SELECT TO {role} USING ({pred})")
        if tab in {"finance_partners", "finance_assets", "finance_earnings_outbox"}:
            cols = "is_active" if tab == "finance_partners" else "enrollment_active" if tab == "finance_assets" else "status,next_attempt_at,last_error,lease_owner,lease_until,attempt_count,resolved_earnings_id"
            run(f"GRANT UPDATE ({cols}) ON {relation} TO {role}")
            policy = identifier("worker_update_"+login[:28])
            run(f"DROP POLICY IF EXISTS {policy} ON {relation}")
            run(f"CREATE POLICY {policy} ON {relation} FOR UPDATE TO {role} USING ({pred}) WITH CHECK ({pred if tab=='finance_earnings_outbox' else 'false'})")
        if tab == ("finance_charging_costs" if kind == "charging" else "finance_ride_earnings"):
            run(f"GRANT INSERT ON {relation} TO {role}")
            policy = identifier("worker_insert_"+login[:28])
            run(f"DROP POLICY IF EXISTS {policy} ON {relation}")
            run(f"CREATE POLICY {policy} ON {relation} FOR INSERT TO {role} WITH CHECK ({pred})")
    return plan


def provision_worker(c, login, kind, *, expected_database, expected_schema, expected_head, apply=False):
    target = dict(expected_database=expected_database, expected_schema=expected_schema, expected_head=expected_head, apply=apply)
    if apply:
        with c.begin_nested():
            return _provision_worker(c, login, kind, **target)
    return _provision_worker(c, login, kind, **target)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--login", required=True)
    p.add_argument("--kind", required=True, choices=["charging", "earnings"])
    p.add_argument("--database", required=True)
    p.add_argument("--schema", default="public")
    p.add_argument("--head", required=True, choices=sorted(SUPPORTED_HEADS))
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    engine = create_engine(os.environ["SERVING_DDL_DATABASE_URL"], hide_parameters=True)
    try:
        with engine.begin() as c:
            if not a.apply:
                c.exec_driver_sql("SET TRANSACTION READ ONLY")
            plan = provision_worker(c, a.login, a.kind, expected_database=a.database, expected_schema=a.schema, expected_head=a.head, apply=a.apply)
        print(json.dumps(plan, sort_keys=True))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
