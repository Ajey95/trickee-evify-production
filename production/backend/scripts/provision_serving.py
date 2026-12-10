"""Version-aware explicit runtime ACLs; owner URL exists only on this private runner."""
import argparse
import json
import os
import hashlib

from sqlalchemy import create_engine, inspect, text
from scripts.provision_planner import identifier

SUPPORTED_HEADS = {"0014_prediction_supervisor", "0018_finance_charging_costs", "0026_programme_statement_clock", "0027_road_authority", "0028_finance_reports"}
ROAD_HEADS = {"0027_road_authority", "0028_finance_reports"}
PRIVATE_PREFIXES = ("programme_", "finance_plann")
ORDINARY_TABLES = set("access_requests ai_interaction_logs alerts assistant_messages charging_decision_records device_push_tokens driver_behavior_snapshots driver_coaching_events driver_profile_snapshots drivers finance_assessments finance_assets finance_charging_costs finance_charging_tariffs finance_daily_metrics finance_day_coverage finance_earnings_outbox finance_expenses finance_ingest_batches finance_insurance_decisions finance_insurance_plans finance_partner_memberships finance_partners finance_rate_cards finance_ride_earnings finance_telemetry_events finance_trip_statements fleet_summary_logs fleets mobile_charging_sessions mobile_issue_events mobile_location_points mobile_trip_sessions mobile_wait_events notification_personalization_logs nudge_events order_assignment_decisions predictions refresh_sessions security_events telemetry tool_call_logs trips users vehicles wait_events vehicle_safety_fault_events notification_dispatch_windows".split())
PROTECTED = {"users": {"id", "email", "google_sub", "firebase_uid", "supabase_user_id", "auth_provider", "password_hash", "role", "access_mode", "capabilities", "fleet_id", "driver_id", "is_active", "deleted_at"}}
ORDINARY_TABLES.add("finance_report_subscriptions")
SUBJECTS = {"user_id", "driver_id", "vehicle_id", "partner_id", "asset_id", "beneficiary_id", "created_by", "owner_key", "data_tag", "fleet_id", "assigned_driver_id"}
OWNED_ROUTINES = {
    ("serving_replay_state", "text"), ("road_current_snapshot", "text"),
    ("serving_actor", ""), ("serving_runtime_state", ""), ("serving_guard", ""),
    ("serving_asset", "text, text"), ("serving_row", "text, jsonb, boolean"),
    ("serving_signup_options", ""), ("serving_push_scopes", "text[], text, text, text"),
    ("serving_fault_updates", "text[]"),
    ("serving_trip_events", "text, text, text"), ("serving_bridge_apply_fault", "text"),
    ("serving_bridge_fault", "text, text, timestamp without time zone, timestamp without time zone, boolean, double precision, double precision, double precision, double precision"),
}


def _grant_options(c, login, schema):
    # Effective checks include PUBLIC, implicit ownership and column ACLs;
    # relacl alone misses SELECT(column) WITH GRANT OPTION.
    relations = c.scalar(text("""SELECT EXISTS(SELECT FROM pg_class x WHERE x.relnamespace=to_regnamespace(:s)
      AND CASE WHEN x.relkind='S' THEN has_sequence_privilege(:r,x.oid,
      'USAGE WITH GRANT OPTION,SELECT WITH GRANT OPTION,UPDATE WITH GRANT OPTION')
      WHEN x.relkind IN ('r','p','v','m','f') THEN (has_table_privilege(:r,x.oid,
      'SELECT WITH GRANT OPTION,INSERT WITH GRANT OPTION,UPDATE WITH GRANT OPTION,DELETE WITH GRANT OPTION,TRUNCATE WITH GRANT OPTION,REFERENCES WITH GRANT OPTION,TRIGGER WITH GRANT OPTION')
      OR has_any_column_privilege(:r,x.oid,'SELECT WITH GRANT OPTION,INSERT WITH GRANT OPTION,UPDATE WITH GRANT OPTION,REFERENCES WITH GRANT OPTION'))
      ELSE false END)"""), {"s": schema, "r": login})
    routines = c.execute(text("""SELECT p.proname,oidvectortypes(p.proargtypes) args,p.proowner=current_user::regrole owned
      FROM pg_proc p WHERE p.pronamespace=to_regnamespace(:s) AND has_function_privilege(:r,p.oid,'EXECUTE WITH GRANT OPTION')"""), {"s": schema, "r": login}).all()
    return relations, routines


def verify_login(c, login, schema):
    if not c.scalar(text("""SELECT rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls OR rolreplication)
      AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
      AND NOT has_schema_privilege(r.oid,:schema,'CREATE')
      AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
      AND NOT EXISTS(SELECT FROM pg_class WHERE relnamespace=to_regnamespace(:schema) AND relowner=r.oid)
      AND NOT EXISTS(SELECT FROM pg_database WHERE datname=current_database() AND datdba=r.oid)
      FROM pg_roles r WHERE rolname=:login"""), {"login": login, "schema": schema}):
        raise ValueError("Dedicated non-owner LOGIN without membership/CREATE/elevated rights required")


def _strict_schema(c, schema):
    if c.scalar(text("""SELECT EXISTS(SELECT FROM pg_namespace n,
      LATERAL aclexplode(coalesce(n.nspacl,acldefault('n',n.nspowner))) a
      WHERE n.nspname=:s AND a.privilege_type='CREATE' AND a.grantee<>n.nspowner
      AND a.grantee NOT IN (SELECT oid FROM pg_roles WHERE rolsuper))"""), {"s": schema}):
        raise ValueError("Trusted schema has an unexpected CREATE grantee")


def normalize_owner_create(c, *, expected_database, expected_schema, apply=False, expected_proof=None):
    """Remove exactly redundant explicit datdba CREATE; transaction caller owns rollback."""
    if c.scalar(text("SELECT current_database()")) != expected_database:
        raise ValueError("Unexpected database")
    c.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": "voice-serving-acl:" + expected_database})
    def snapshot():
        owners = c.execute(text("""SELECT n.oid schema_oid,n.nspowner,d.datdba,
          (SELECT oid FROM pg_roles WHERE rolname='pg_database_owner') predefined
          FROM pg_namespace n CROSS JOIN pg_database d WHERE n.nspname=:s AND d.datname=current_database()"""), {"s": expected_schema}).mappings().one()
        acl = c.execute(text("""SELECT a.grantor,a.grantee,a.privilege_type,a.is_grantable FROM pg_namespace n,
          LATERAL aclexplode(coalesce(n.nspacl,acldefault('n',n.nspowner))) a WHERE n.nspname=:s
          ORDER BY 1,2,3,4"""), {"s": expected_schema}).all()
        members = c.execute(text("SELECT roleid,member,grantor,admin_option,inherit_option,set_option FROM pg_auth_members ORDER BY 1,2,3")).all()
        writers = c.execute(text("""SELECT r.oid FROM pg_roles r WHERE has_schema_privilege(r.oid,:s,'CREATE')
          OR EXISTS(SELECT FROM pg_roles t WHERE pg_has_role(r.oid,t.oid,'SET') AND has_schema_privilege(t.oid,:s,'CREATE')) ORDER BY 1"""), {"s": expected_schema}).scalars().all()
        owner_set = c.execute(text("""SELECT r.oid FROM pg_roles r WHERE r.rolsuper OR r.oid IN (:owner,:schema_owner)
          OR pg_has_role(r.oid,:owner,'USAGE') OR pg_has_role(r.oid,:owner,'SET')
          OR pg_has_role(r.oid,:schema_owner,'USAGE') OR pg_has_role(r.oid,:schema_owner,'SET') ORDER BY 1"""), {"owner": owners["datdba"], "schema_owner": owners["nspowner"]}).scalars().all()
        defaults = c.execute(text("SELECT defaclrole,defaclnamespace,defaclobjtype,defaclacl::text FROM pg_default_acl WHERE defaclnamespace IN (0,:schema_oid) ORDER BY 1,2,3"), {"schema_oid": owners["schema_oid"]}).all()
        return dict(owners), acl, members, writers, owner_set, defaults
    before = snapshot()
    proof = hashlib.sha256(json.dumps(before, default=list, sort_keys=True).encode()).hexdigest()
    owners, acl, _, writers, owner_set, _ = before
    if owners["nspowner"] != owners["predefined"] or not set(writers).issubset(set(owner_set)):
        raise ValueError("Schema/database owner closure differs from reviewed arrangement")
    extra = [r for r in acl if r.privilege_type == "CREATE" and r.grantee != owners["nspowner"] and r.grantee not in c.scalars(text("SELECT oid FROM pg_roles WHERE rolsuper"))]
    if any(r.grantee != owners["datdba"] or r.is_grantable for r in extra):
        raise ValueError("Unexpected CREATE grant or grant option")
    delta = {"normalization": "revoke_redundant_owner_create" if extra else "unchanged", "schema_oid": owners["schema_oid"], "writer_oids": writers, "proof_sha256": proof}
    if not apply or not extra:
        return delta
    if expected_proof != proof:
        raise ValueError("Owner closure changed since the reviewed dry-run")
    owner_name = c.scalar(text("SELECT rolname FROM pg_roles WHERE oid=:oid"), {"oid": owners["datdba"]})
    with c.begin_nested():
        c.exec_driver_sql(f"REVOKE CREATE ON SCHEMA {identifier(expected_schema)} FROM {identifier(owner_name)} RESTRICT")
        after = snapshot()
        expected_acl = [r for r in acl if r not in extra]
        if after[0] != before[0] or after[1] != expected_acl or after[2:] != before[2:]:
            raise ValueError("Normalization changed owner/membership/writer closure or unexpected ACL")
        _strict_schema(c, expected_schema)
    return delta


def _provision(c, login, *, expected_database, expected_schema, expected_head, apply=False, reconcile_legacy=False):
    schema = identifier(expected_schema)
    role = identifier(login)
    if c.scalar(text("SELECT current_database()")) != expected_database or c.scalar(text("SELECT current_schema()")) != expected_schema:
        raise ValueError("Unexpected database/schema")
    heads = c.exec_driver_sql(f"SELECT version_num FROM {schema}.alembic_version").scalars().all()
    if expected_head not in SUPPORTED_HEADS or heads != [expected_head]:
        raise ValueError("Unexpected migration head")
    verify_login(c, login, expected_schema)
    _strict_schema(c, expected_schema)
    tables = {t: {col["name"] for col in inspect(c).get_columns(t, schema=expected_schema)} for t in inspect(c).get_table_names(schema=expected_schema)}
    from scripts.road_acl import API_TABLES, verify_schema
    if expected_head in ROAD_HEADS: verify_schema(c, expected_schema)
    allowed = set(tables) & (ORDINARY_TABLES | (API_TABLES if expected_head in ROAD_HEADS else set()))
    denied = set(tables) - allowed
    applicable = c.execute(text("""SELECT c.relname,p.polname FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid
      WHERE c.relnamespace=to_regnamespace(:s) AND (0=ANY(p.polroles) OR (SELECT oid FROM pg_roles WHERE rolname=:r)=ANY(p.polroles))
      AND p.polname NOT LIKE 'serving_%'"""), {"s": expected_schema, "r": login}).all()
    if any(t in allowed for t, _ in applicable):
        raise ValueError("Unexpected applicable permissive policy")
    if c.scalar(text("""SELECT EXISTS(SELECT FROM pg_default_acl d,LATERAL aclexplode(d.defaclacl) a WHERE
      (d.defaclnamespace=0 OR d.defaclnamespace=to_regnamespace(:s)) AND (a.grantee=0 OR a.grantee=(SELECT oid FROM pg_roles WHERE rolname=:r)))"""), {"s": expected_schema, "r": login}):
        raise ValueError("Unexpected runtime/PUBLIC default ACL; review independently")
    existing_private = [t for t in denied if c.scalar(text("SELECT has_any_column_privilege(:r,:t,'SELECT,INSERT,UPDATE,REFERENCES') OR has_table_privilege(:r,:t,'DELETE,TRUNCATE,TRIGGER')"), {"r": login, "t": f"{schema}.{identifier(t)}"})]
    if existing_private and not reconcile_legacy:
        raise ValueError("Runtime has unexpected private/migration grants; explicit legacy reconciliation required")
    if c.scalar(text("""SELECT EXISTS(SELECT FROM pg_proc p WHERE p.pronamespace=to_regnamespace(:s)
      AND (p.proname LIKE 'planner_%' OR p.proname LIKE 'planning_%' OR p.proname LIKE 'programme_%' OR p.proname IN ('serving_charging_capability','serving_earnings_capability','road_claim','road_complete'))
      AND has_function_privilege(:r,p.oid,'EXECUTE'))"""), {"s": expected_schema, "r": login}):
        raise ValueError("Ordinary API must not have private/worker routine authority")
    relation_options, routine_options = _grant_options(c, login, expected_schema)
    if (relation_options or routine_options) and not reconcile_legacy:
        raise ValueError("Runtime grant option is forbidden; explicit legacy reconciliation required")
    if any(not row.owned or (row.proname, row.args) not in OWNED_ROUTINES for row in routine_options):
        raise ValueError("Unsupported routine grant option; review independently")
    plan = {"database": expected_database, "schema": expected_schema, "head": expected_head, "login": login, "tables": sorted(allowed), "denied": sorted(denied), "apply": apply}
    if not apply:
        return plan
    c.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": "voice-serving-acl:" + expected_database})
    if reconcile_legacy:
        # Reconcile only the explicitly supplied runtime role, including old
        # column grants; unrelated grantees and default ACLs are not changed.
        for t, columns in tables.items():
            relation = f"{schema}.{identifier(t)}"
            c.exec_driver_sql(f"REVOKE ALL ON TABLE {relation} FROM {role}")
            for privilege in ("SELECT", "INSERT", "UPDATE", "REFERENCES"):
                c.exec_driver_sql(f"REVOKE {privilege} ({','.join(identifier(x) for x in sorted(columns))}) ON {relation} FROM {role}")
        for seq in c.execute(text("SELECT c.relname FROM pg_class c WHERE c.relnamespace=to_regnamespace(:s) AND c.relkind='S'"), {"s": expected_schema}).scalars():
            c.exec_driver_sql(f"REVOKE ALL ON SEQUENCE {schema}.{identifier(seq)} FROM {role}")
        for row in routine_options:
            # Only our exact installer-owned signatures are normalized. RESTRICT
            # refuses an existing downstream grant instead of cascading it away.
            c.exec_driver_sql(f"REVOKE GRANT OPTION FOR EXECUTE ON FUNCTION {schema}.{identifier(row.proname)}({row.args}) FROM {role} RESTRICT")
    from scripts.serving_acl import install
    install(c, login, expected_schema, tables, allowed)
    verify_login(c, login, expected_schema)
    for t in tables:
        rel = f"{schema}.{identifier(t)}"
        if c.scalar(text("SELECT has_table_privilege(:r,:t,'DELETE,TRUNCATE,TRIGGER,REFERENCES')"), {"r": login, "t": rel}):
            raise ValueError("Unexpected effective destructive/propagating table privilege")
        if t in denied and c.scalar(text("SELECT has_any_column_privilege(:r,:t,'SELECT,INSERT,UPDATE,REFERENCES')"), {"r": login, "t": rel}):
            raise ValueError("Unexpected effective private table/column privilege")
    relation_options, routine_options = _grant_options(c, login, expected_schema)
    if relation_options or routine_options:
        raise ValueError("Runtime grant option is forbidden")
    return plan


def provision(c, login, *, expected_database, expected_schema, expected_head, apply=False, reconcile_legacy=False):
    # A caller may catch a failed reconciliation inside a larger owner job.
    # Its ACL changes must still roll back as one unit before that job continues.
    arguments = dict(expected_database=expected_database, expected_schema=expected_schema,
                     expected_head=expected_head, apply=apply, reconcile_legacy=reconcile_legacy)
    if apply:
        with c.begin_nested():
            return _provision(c, login, **arguments)
    return _provision(c, login, **arguments)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--login", required=True)
    p.add_argument("--database", required=True)
    p.add_argument("--schema", default="public")
    p.add_argument("--head", required=True, choices=sorted(SUPPORTED_HEADS))
    p.add_argument("--apply", action="store_true")
    p.add_argument("--reconcile-legacy", action="store_true")
    p.add_argument("--normalize-owner-create", action="store_true")
    p.add_argument("--expected-closure-sha256")
    args = p.parse_args()
    engine = create_engine(os.environ["SERVING_DDL_DATABASE_URL"], hide_parameters=True)
    try:
        with engine.begin() as c:
            if args.normalize_owner_create:
                normalization = normalize_owner_create(c, expected_database=args.database, expected_schema=args.schema, apply=args.apply, expected_proof=args.expected_closure_sha256)
                if not args.apply:
                    print(json.dumps(normalization, sort_keys=True))
                    return
            result = provision(c, args.login, expected_database=args.database, expected_schema=args.schema, expected_head=args.head, apply=args.apply, reconcile_legacy=args.reconcile_legacy)
        print(json.dumps(result, sort_keys=True))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
