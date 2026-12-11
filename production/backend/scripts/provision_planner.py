"""Install private planner privileges for one verified, dedicated PostgreSQL LOGIN.

Run as the schema/DDL owner: python -m scripts.provision_planner --login ACTUAL_LOGIN
The DSN is read from PLANNER_DDL_DATABASE_URL and is never printed. Create the LOGIN
and manage its secret through the deployment's normal credential provisioner first.
"""

import argparse
import os
import re
from sqlalchemy import create_engine, text
from app.services.planning_access import SCOPE_QUERY
from app.services.planning_source_queries import QUERIES


def identifier(value):
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", value):
        raise ValueError("Expected a verified lowercase PostgreSQL identifier")
    return '"' + value + '"'


def provision(conn, login):
    role = identifier(login)
    schema_name = conn.scalar(text("SELECT current_schema()"))
    schema = identifier(schema_name)
    row = conn.execute(
        text("""SELECT rolcanlogin AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb
        OR rolreplication) AND NOT EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid)
        AND NOT EXISTS(SELECT 1 FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relowner=r.oid)
        AND NOT has_schema_privilege(r.oid,current_schema(),'CREATE') AND NOT EXISTS
        (SELECT 1 FROM pg_database WHERE datname=current_database() AND datdba=r.oid)
        FROM pg_roles r WHERE rolname=:login"""),
        {"login": login},
    ).scalar()
    if not row:
        raise ValueError(
            "A dedicated non-owner LOGIN without elevated privileges or role membership is required"
        )
    if conn.scalar(
        text("""SELECT EXISTS(SELECT 1 FROM pg_namespace n,
        LATERAL aclexplode(coalesce(n.nspacl,acldefault('n',n.nspowner))) acl WHERE n.nspname=current_schema()
        AND acl.privilege_type='CREATE' AND acl.grantee<>n.nspowner AND acl.grantee NOT IN
        (SELECT oid FROM pg_roles WHERE rolsuper))""")
    ):
        raise ValueError(
            "Planner routines require a schema writable only by its trusted owner"
        )

    def execute(sql):
        conn.exec_driver_sql(sql)

    def routine(
        name, args, signature, returns, body, *, pl=False, volatile=False, definer=True
    ):
        security = "SECURITY DEFINER" if definer else "SECURITY INVOKER"
        execute(
            f"CREATE OR REPLACE FUNCTION {name}({args}) RETURNS {returns} LANGUAGE {'plpgsql' if pl else 'sql'} "
            f"{security} {'VOLATILE' if volatile else 'STABLE'} SET search_path=pg_catalog,{schema},pg_temp AS $planner$ {body} $planner$"
        )
        execute(f"REVOKE ALL ON FUNCTION {name}({signature}) FROM PUBLIC")
        # An installation may have custom default EXECUTE ACLs. Scope-resolving
        # routines accept only this verified backend login, including after rotation.
        grantees = conn.scalars(
            text("""SELECT DISTINCT r.rolname FROM pg_proc p,
            LATERAL aclexplode(p.proacl) a JOIN pg_roles r ON r.oid=a.grantee
            WHERE p.oid=to_regprocedure(:signature) AND a.grantee<>p.proowner AND r.rolname<>:login"""),
            {"signature": f"{name}({signature})", "login": login},
        ).all()
        for grantee in grantees:
            quoted = conn.dialect.identifier_preparer.quote_identifier(grantee)
            execute(f"REVOKE ALL ON FUNCTION {name}({signature}) FROM {quoted}")
        execute(f"GRANT EXECUTE ON FUNCTION {name}({signature}) TO {role}")

    execute(f"GRANT USAGE ON SCHEMA {schema} TO {role}")
    routine(
        "planner_runtime_ready",
        "",
        "",
        "boolean",
        f"SELECT current_user='{login}' AND session_user=current_user AND "
        "NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=current_user AND (rolsuper OR rolbypassrls)) "
        "AND row_security_active('finance_planning_revisions')",
        definer=False,
    )
    ctx = lambda key: f"coalesce(current_setting('planner.{key}',true),'')"
    scope_sql = re.sub(r":([a-z]+)", lambda m: ctx(m[1]), SCOPE_QUERY)
    routine(
        "planner_scope",
        "",
        "",
        "TABLE(partner_id varchar,asset_id varchar,beneficiary_id varchar,driver_id varchar,"
        "vehicle_id varchar,timezone varchar,asset_epoch integer,user_epoch integer,active_assignment boolean)",
        scope_sql,
    )
    routine(
        "planner_lock_owner",
        "",
        "",
        "void",
        f"""
       DECLARE s record;
       BEGIN
         IF {ctx("intent")} NOT IN ('write','revoke') OR {ctx("handle")}<>'' THEN RETURN; END IF;
         SELECT * INTO s FROM planner_scope(); IF NOT FOUND THEN RETURN; END IF;
         PERFORM id FROM finance_partners WHERE id=s.partner_id FOR UPDATE;
         PERFORM id FROM finance_assets WHERE id=s.asset_id FOR UPDATE;
         PERFORM id FROM users WHERE id=s.beneficiary_id FOR UPDATE;
       END
    """,
        pl=True,
        volatile=True,
    )
    scoped = "(partner_id,asset_id,beneficiary_id,driver_id) IN (SELECT partner_id,asset_id,beneficiary_id,driver_id FROM planner_scope())"

    def policy(table, name, mode, condition):
        execute(f"DROP POLICY IF EXISTS {name} ON {table}")
        clause = "WITH CHECK" if mode == "INSERT" else "USING"
        execute(
            f"CREATE POLICY {name} ON {table} FOR {mode} TO {role} {clause} ({condition})"
        )

    planner = "finance_planning_revisions"
    execute(f"GRANT SELECT,INSERT ON {planner} TO {role}")
    policy(
        planner,
        "planner_private_read",
        "SELECT",
        f"{scoped} AND (beneficiary_id={ctx('actor')} OR {ctx('purpose')}='budget_summary' OR (kind='sharing' AND record_key={ctx('purpose')}))",
    )
    policy(
        planner,
        "planner_owner_append",
        "INSERT",
        f"""{scoped} AND beneficiary_id={ctx("actor")}
           AND (asset_epoch,user_epoch) IN (SELECT asset_epoch,user_epoch FROM planner_scope())
           AND (kind<>'sharing' OR record_key={ctx("purpose")})
           AND (({ctx("intent")}='write' AND kind IN ('goal','workday','sharing'))
              OR ({ctx("intent")}='revoke' AND kind='sharing' AND handle IS NULL))""",
    )
    plans = "finance_insurance_plans"
    execute(
        f"GRANT SELECT(id,partner_id,asset_id,currency,loan_monthly,effective_at) ON {plans} TO {role}"
    )
    policy(
        plans,
        "planner_schedule_read",
        "SELECT",
        f"{ctx('purpose')}='budget_summary' AND (partner_id,asset_id) IN (SELECT partner_id,asset_id FROM planner_scope())",
    )
    # Allow actual source identity readback without unrestricted grants to mobile
    # location, statements, household notes or previously ambiguous commercial rows.
    routine(
        "planner_owned_trip",
        "trip varchar",
        "varchar",
        "boolean",
        f"""SELECT EXISTS(SELECT 1 FROM planner_scope() s
       JOIN mobile_trip_sessions t ON s.beneficiary_id=t.user_id AND s.driver_id=t.driver_id
       JOIN finance_earnings_outbox j ON j.asset_id=s.asset_id AND j.partner_id=s.partner_id
       AND j.origin='mobile_session' AND j.origin_id=t.id WHERE t.id=trip AND {ctx("purpose")}='budget_summary')""",
    )
    jobs = "finance_earnings_outbox"
    execute(
        f"GRANT SELECT(id,partner_id,asset_id,origin,origin_id,completed_at) ON {jobs} TO {role}"
    )
    policy(
        jobs,
        "planner_source_job_read",
        "SELECT",
        f"{ctx('purpose')}='budget_summary' AND data_tag='finance' AND (partner_id,asset_id) IN "
        "(SELECT partner_id,asset_id FROM planner_scope()) AND origin='mobile_session' AND planner_owned_trip(origin_id)",
    )
    mapping = dict(
        partner="sc.partner_id",
        asset="sc.asset_id",
        beneficiary="sc.beneficiary_id",
        driver="sc.driver_id",
        start="p_start",
        end="p_end",
        currency="p_currency",
        as_of="p_at",
        lo="((p_start::timestamp AT TIME ZONE sc.timezone) AT TIME ZONE 'UTC')",
        hi="(((p_end+1)::timestamp AT TIME ZONE sc.timezone) AT TIME ZONE 'UTC')",
    )
    for name, sql in QUERIES.items():
        query = re.sub(r":([a-z_]+)", lambda m: mapping[m[1]], sql)
        wrapped = f"""SELECT row_to_json(projected) FROM planner_scope() sc CROSS JOIN LATERAL ({query}) projected
            WHERE {ctx("purpose")}='budget_summary' AND p_end-p_start BETWEEN 0 AND {100 if name == "receipts" else 93}"""
        routine(
            "planner_" + name,
            "p_start date,p_end date,p_currency text,p_at timestamp",
            "date,date,text,timestamp",
            "SETOF json",
            wrapped,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--login", required=True)
    args = parser.parse_args()
    engine = create_engine(os.environ["PLANNER_DDL_DATABASE_URL"], hide_parameters=True)
    try:
        with engine.begin() as conn:
            provision(conn, args.login)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
