"""Install the private UI and one tenant-bound worker LOGIN. DDL URL via PLANNER_DDL_DATABASE_URL."""

import argparse
import os
import re
from sqlalchemy import create_engine, text
from scripts.provision_planner import identifier
from app.services.programme_sources import queries
from app.services.programme_views import VEHICLE_QUERY
from app.routers.programmes import ADMIN_SCOPE


def verified(conn, login):
    if not conn.scalar(
        text("""SELECT rolcanlogin AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication)
        AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
        AND NOT has_schema_privilege(r.oid,current_schema(),'CREATE')
        AND NOT EXISTS(SELECT FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relowner=r.oid)
        AND NOT EXISTS(SELECT FROM pg_database WHERE datname=current_database() AND datdba=r.oid)
        FROM pg_roles r WHERE rolname=:login"""),
        {"login": login},
    ):
        raise ValueError("Dedicated non-owner LOGIN required")


def provision(conn, login, worker, tenant):
    from scripts.provision_planner import provision as planner

    if login == worker:
        raise ValueError("Distinct logins required")
    verified(conn, worker)
    if conn.scalar(
        text("""SELECT EXISTS(SELECT 1 FROM pg_class c WHERE c.relnamespace=current_schema()::regnamespace
        AND c.relkind IN ('r','p') AND (has_table_privilege(:login,c.oid,'DELETE,TRUNCATE,TRIGGER,REFERENCES')
        OR (c.relname NOT IN ('programme_policies','programme_trips','programme_wallets','programme_entries')
        AND has_any_column_privilege(:login,c.oid,'SELECT,INSERT,UPDATE,REFERENCES'))))"""),
        {"login": worker},
    ):
        raise ValueError(
            "Worker login must not have direct source or unrelated table privileges"
        )
    if not conn.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM finance_partners WHERE id=:tenant AND is_active)"
        ),
        {"tenant": tenant},
    ):
        raise ValueError("Active worker tenant required")
    planner(conn, login)
    role, runner = identifier(login), identifier(worker)
    run = conn.exec_driver_sql
    schema = identifier(conn.scalar(text("SELECT current_schema()")))
    run(f"GRANT USAGE ON SCHEMA {schema} TO {runner}")
    current = conn.scalar(
        text("SELECT partner_id FROM programme_worker_bindings WHERE login=:login"),
        dict(login=worker),
    )
    if current and current != tenant:
        raise ValueError("Provision a distinct LOGIN for each tenant")
    conn.execute(
        text(
            "INSERT INTO programme_worker_bindings(login,partner_id) VALUES (:login,:tenant) ON CONFLICT DO NOTHING"
        ),
        dict(login=worker, tenant=tenant),
    )

    def routine(name, args, types, returns, body, grant, *, volatile=False):
        run(f"""CREATE OR REPLACE FUNCTION {name}({args}) RETURNS {returns} LANGUAGE sql SECURITY DEFINER
            {"VOLATILE" if volatile else "STABLE"} SET search_path=pg_catalog,{schema},pg_temp AS $$ {body} $$""")
        sig = f"{name}({types})"
        run(f"REVOKE ALL ON FUNCTION {sig} FROM PUBLIC")
        # Preserve only previously registered tenant worker ACLs for worker routines.
        for other in conn.scalars(
            text("""SELECT DISTINCT r.rolname FROM pg_proc p,LATERAL aclexplode(p.proacl) a
          JOIN pg_roles r ON r.oid=a.grantee WHERE p.oid=to_regprocedure(:sig) AND a.grantee<>p.proowner
          AND r.rolname<>:login AND (:worker=false OR NOT EXISTS(SELECT 1 FROM programme_worker_bindings b WHERE b.login=r.rolname))"""),
            dict(
                sig=sig,
                login=worker if grant == runner else login,
                worker=grant == runner,
            ),
        ):
            run(
                f"REVOKE ALL ON FUNCTION {sig} FROM {conn.dialect.identifier_preparer.quote_identifier(other)}"
            )
        run(f"GRANT EXECUTE ON FUNCTION {sig} TO {grant}")

    def policy(table, name, mode, check, grant, with_check=None):
        run(f"DROP POLICY IF EXISTS {name} ON {table}")
        clause = "WITH CHECK" if mode == "INSERT" else "USING"
        extra = f" WITH CHECK ({with_check})" if with_check else ""
        run(
            f"CREATE POLICY {name} ON {table} FOR {mode} TO {grant} {clause} ({check}){extra}"
        )

    ctx = lambda k: f"coalesce(current_setting('planner.{k}',true),'')"
    purpose = f"{ctx('purpose')}='programme_summary'"
    mine = f"{purpose} AND {ctx('handle')}='' AND {ctx('actor')}=beneficiary_id"
    write = f"{mine} AND {ctx('intent')}='write'"
    admin_query = re.sub(
        r":([a-z]+)",
        lambda m: f"coalesce(current_setting('programme.{m[1]}',true),'')",
        ADMIN_SCOPE,
    )
    routine(
        "programme_admin_scope",
        "",
        "",
        "json",
        f"SELECT row_to_json(s) FROM ({admin_query}) s",
        role,
    )
    admin_asset = "asset_id=(programme_admin_scope()->>'asset_id') AND partner_id=(programme_admin_scope()->>'partner_id')"
    scoped = "(partner_id,asset_id,beneficiary_id,driver_id) IN (SELECT partner_id,asset_id,beneficiary_id,driver_id FROM planner_scope())"
    asset = f"{purpose} AND (partner_id,asset_id) IN (SELECT partner_id,asset_id FROM planner_scope())"
    wallet = "(partner_id,beneficiary_id) IN (SELECT partner_id,beneficiary_id FROM planner_scope())"
    asset_vehicle = f"({purpose} AND vehicle_id IN (SELECT vehicle_id FROM planner_scope() WHERE active_assignment)) OR vehicle_id=(programme_admin_scope()->>'vehicle_id')"
    review = f"{purpose} AND {ctx('handle')}<>'' AND EXISTS(SELECT FROM users WHERE id={ctx('actor')} AND role='trickee_admin' AND is_active AND deleted_at IS NULL)"
    routine("programme_is_reviewer", "", "", "boolean", "SELECT " + review, role)
    review = "(programme_is_reviewer() AND current_setting('programme.credit_review',true)='yes')"
    owner_vehicle = f"{purpose} AND {ctx('handle')}='' AND vehicle_id IN (SELECT vehicle_id FROM planner_scope() WHERE active_assignment AND beneficiary_id={ctx('actor')})"
    admin_vehicle = "vehicle_id=(programme_admin_scope()->>'vehicle_id') AND partner_id=(programme_admin_scope()->>'partner_id')"
    from app.services.programme_aggregates import (
        MONTHLY_SQL,
        QUEUE_SQL,
        SERVICE_SQL,
        CONDITION_SQL,
    )
    from app.config import get_settings

    routine(
        "programme_monthly",
        "p_month date,p_at timestamp",
        "date,timestamp",
        "json",
        MONTHLY_SQL,
        role,
    )
    routine("programme_queue_status", "", "", "json", QUEUE_SQL, role)
    routine("programme_service_schedule", "", "", "json", SERVICE_SQL, role)
    run(f"""CREATE OR REPLACE FUNCTION programme_observed_timestamp(value text) RETURNS timestamp
        LANGUAGE plpgsql IMMUTABLE STRICT SET search_path=pg_catalog,{schema},pg_temp AS $$
        BEGIN
          IF length(value)>64 OR value !~ '(Z|[+-][0-9][0-9]:[0-9][0-9])$' THEN RETURN NULL; END IF;
          RETURN timezone('UTC',value::timestamptz);
        EXCEPTION WHEN data_exception THEN RETURN NULL; END $$""")
    run("REVOKE ALL ON FUNCTION programme_observed_timestamp(text) FROM PUBLIC")
    settings = get_settings()
    query = CONDITION_SQL.replace(
        "__HOT__", str(float(settings.supervisor_hot_battery_c))
    ).replace("__AGE__", str(float(settings.supervisor_max_age_seconds)))
    routine("programme_condition", "", "", "json", query, role)
    allowed_vehicle = asset_vehicle.replace("vehicle_id IN", "p_vehicle IN").replace(
        "OR vehicle_id=", "OR p_vehicle="
    )
    from app.services.programme_service_validation import validation_sql

    validation_access = f"""({purpose} AND {ctx("handle")}='' AND {ctx("intent")}='write' AND EXISTS(
        SELECT 1 FROM planner_scope() s WHERE active_assignment AND s.vehicle_id=p_vehicle AND s.beneficiary_id={ctx("actor")}))
        OR p_vehicle=(programme_admin_scope()->>'vehicle_id')"""
    routine(
        "programme_service_validation",
        "p_vehicle varchar,p_key varchar,p_day date,p_km numeric",
        "varchar,varchar,date,numeric",
        "json",
        f"SELECT row_to_json(v) FROM ({validation_sql(True)}) v WHERE ({validation_access})",
        role,
    )

    from app.services.programme_insurance import PLAN_SQL

    q = (
        PLAN_SQL.replace(":partner", "sc.partner_id")
        .replace(":asset", "sc.asset_id")
        .replace(":at", "p_at")
        .replace("p.premium,", "p.premium::text AS premium,")
    )
    routine(
        "programme_driver_plan",
        "p_at timestamp",
        "timestamp",
        "json",
        f"SELECT row_to_json(result) FROM planner_scope() sc CROSS JOIN LATERAL ({q}) result WHERE {purpose} AND {ctx('handle')}='' AND sc.active_assignment",
        role,
    )
    # Existing private source helpers are limited to owner/admin contexts.
    allowed_vehicle = f"({allowed_vehicle}) AND {ctx('handle')}=''"
    sql = VEHICLE_QUERY.replace(":vehicle", "p_vehicle")
    from app.services.programme_views import HEALTH_QUERY

    hq = HEALTH_QUERY.replace(":vehicle", "p_vehicle")
    routine(
        "programme_health",
        "p_vehicle varchar",
        "varchar",
        "SETOF json",
        f"SELECT row_to_json(r) FROM ({hq}) r WHERE ({allowed_vehicle})",
        role,
    )
    routine(
        "programme_vehicle_status",
        "p_vehicle varchar",
        "varchar",
        "json",
        f"SELECT row_to_json(v) FROM ({sql}) v WHERE ({allowed_vehicle})",
        role,
    )
    routine(
        "programme_lock_vehicle",
        "p_vehicle varchar",
        "varchar",
        "void",
        f"""SELECT pg_advisory_xact_lock(hashtextextended(p_vehicle,9292))
        WHERE ({allowed_vehicle})""",
        role,
        volatile=True,
    )
    routine(
        "programme_review_lock",
        "",
        "",
        "void",
        f"""SELECT 1 FROM programme_wallets w JOIN planner_scope() s
        ON w.partner_id=s.partner_id AND w.beneficiary_id=s.beneficiary_id WHERE {review} FOR UPDATE OF w""",
        role,
        volatile=True,
    )
    ui = {
        "programme_policies": {
            "SELECT": f"(({asset}) AND {ctx('handle')}='') OR ({admin_asset})",
            "INSERT": admin_asset,
        },
        "programme_trips": {"SELECT": f"{mine} AND {scoped}"},
        "programme_wallets": {
            "SELECT": f"{mine} AND {wallet}",
            "INSERT": f"{write} AND {wallet} AND balance=0",
            "UPDATE": f"{write} AND {wallet}",
        },
        "programme_entries": {
            "SELECT": f"({mine} AND {wallet}) OR ({purpose} AND {scoped} AND kind='credit' AND {review})",
            "INSERT": f"{scoped} AND (({write} AND kind IN ('reserve','release','consume','credit')) OR ({review} AND kind='credit'))",
        },
        "programme_services": {
            "SELECT": f"({owner_vehicle}) OR ({admin_vehicle})",
            "INSERT": f"(({owner_vehicle}) AND actor={ctx('actor')} AND {ctx('intent')}='write' AND partner_id IN (SELECT partner_id FROM planner_scope())) OR (({admin_vehicle}) AND actor<>'' AND actor=current_setting('programme.actor',true))",
        },
    }
    ui["programme_meters"] = {
        "SELECT": f"{mine} AND {scoped}",
        "INSERT": f"{write} AND {scoped} AND job_id IN (SELECT t.job_id FROM programme_trips t WHERE t.beneficiary_id={ctx('actor')} AND t.asset_id={ctx('asset')})",
    }
    ui["programme_meter_revisions"] = {
        "SELECT": f"{mine} AND {scoped}",
        "INSERT": f"{write} AND {scoped} AND meter_id IN (SELECT id FROM programme_meters)",
    }
    for table, modes in ui.items():
        run(f"GRANT {','.join(modes)} ON {table} TO {role}")
        for mode, check in modes.items():
            policy(table, "programmes_ui_" + mode.lower(), mode, check, role)
    routine(
        "programme_worker_tenant",
        "",
        "",
        "varchar",
        "SELECT b.partner_id FROM programme_worker_bindings b JOIN pg_roles r ON r.rolname=b.login WHERE b.login=session_user AND NOT(r.rolsuper OR r.rolbypassrls)",
        runner,
    )
    for name, q in queries(True).items():
        q = q.replace(":job", "p_job").replace(":tenant", "programme_worker_tenant()")
        routine(
            "programme_source_" + name,
            "p_job varchar",
            "varchar",
            "SETOF json",
            f"SELECT row_to_json(projection) FROM ({q}) projection",
            runner,
        )
    worker_check = "partner_id=programme_worker_tenant()"
    for table, modes in {
        "programme_policies": ["SELECT"],
        "programme_trips": ["SELECT", "UPDATE"],
        "programme_wallets": ["SELECT", "UPDATE", "INSERT"],
        "programme_entries": ["SELECT", "INSERT"],
    }.items():
        run(f"REVOKE ALL ON {table} FROM {runner}")
        # A table-level REVOKE does not remove privileges granted on individual columns.
        cols = conn.scalars(
            text("""SELECT a.attname FROM pg_attribute a
            WHERE a.attrelid=to_regclass(:table) AND a.attnum>0 AND NOT a.attisdropped AND EXISTS(
            SELECT 1 FROM aclexplode(a.attacl) acl JOIN pg_roles r ON r.oid=acl.grantee WHERE r.rolname=:worker)"""),
            dict(table=table, worker=worker),
        ).all()
        if cols:
            names = ",".join(
                conn.dialect.identifier_preparer.quote_identifier(col) for col in cols
            )
            run(f"REVOKE ALL ({names}) ON {table} FROM {runner}")
        modes_granted = list(modes)
        if table == "programme_trips":
            modes_granted[modes_granted.index("UPDATE")] = (
                "UPDATE(processed,pending,policy_id,digest,source_through,snapshot)"
            )
        if table == "programme_wallets":
            modes_granted[modes_granted.index("UPDATE")] = "UPDATE(balance)"
        run(f"GRANT {','.join(modes_granted)} ON {table} TO {runner}")
        for mode in modes:
            # One policy per tenant LOGIN. Its check restricts all partner rows to the permanent binding.
            import hashlib

            suffix = hashlib.sha256(worker.encode()).hexdigest()[:12]
            check = worker_check
            if table == "programme_entries" and mode == "INSERT":
                check += " AND kind IN ('trip','trip_reversal')"
            policy(
                table, "programmes_worker_" + mode.lower() + suffix, mode, check, runner
            )

    # A direct REVOKE cannot remove permissions inherited from PUBLIC.
    unsafe = conn.scalar(
        text("""SELECT EXISTS(SELECT FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
        WHERE c.relnamespace=current_schema()::regnamespace AND a.attnum>0 AND NOT a.attisdropped
        AND c.relname IN ('programme_trips','programme_policies','programme_wallets','programme_entries')
        AND ((has_column_privilege(:worker,c.oid,a.attnum,'UPDATE') AND NOT (
             (c.relname='programme_wallets' AND a.attname='balance') OR
             (c.relname='programme_trips' AND a.attname IN ('processed','pending','policy_id','digest','source_through','snapshot'))))
          OR (c.relname IN ('programme_trips','programme_policies') AND has_column_privilege(:worker,c.oid,a.attnum,'INSERT'))))"""),
        dict(worker=worker),
    )
    if unsafe:
        raise ValueError(
            "Inherited worker column privileges exceed the materializer contract"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for param in ("login", "worker", "tenant"):
        parser.add_argument("--" + param, required=True)
    args = parser.parse_args()
    with create_engine(
        os.environ["PLANNER_DDL_DATABASE_URL"], hide_parameters=True
    ).begin() as conn:
        provision(conn, args.login, args.worker, args.tenant)


if __name__ == "__main__":
    main()
