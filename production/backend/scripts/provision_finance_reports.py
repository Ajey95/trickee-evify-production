"""Preview/apply one tenant-bound mail worker; never grant it consent or safety writes."""
import argparse
import hashlib
import json
import os
import re
from sqlalchemy import create_engine,inspect,text
from scripts.provision_planner import identifier
from scripts.provision_serving import verify_login,_strict_schema,_grant_options

READS={"finance_ingest_batches","finance_partners","finance_partner_memberships","finance_assets","finance_daily_metrics","finance_report_subscriptions","finance_report_deliveries","users"}
USER_COLUMNS={"id","email","role","is_active","deleted_at"}
DELIVERY_UPDATES={"status","attempts","retry_after"}


def provision(c,login,tenant,*,expected_database,expected_schema,apply=False):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,36}",tenant):
        raise ValueError("A bounded tenant identifier is required")
    if c.scalar(text("SELECT current_database()"))!=expected_database or c.scalar(text("SELECT current_schema()"))!=expected_schema:
        raise ValueError("Unexpected worker database/schema")
    s,role=identifier(expected_schema),identifier(login)
    if c.exec_driver_sql(f"SELECT version_num FROM {s}.alembic_version").scalars().all()!=["0028_finance_reports"]:
        raise ValueError("Migrate the exact report schema before provisioning")
    verify_login(c,login,expected_schema);_strict_schema(c,expected_schema)
    if any(_grant_options(c,login,expected_schema)):
        raise ValueError("Report worker grant options are forbidden")
    if c.scalar(text("SELECT EXISTS(SELECT FROM pg_proc p WHERE p.pronamespace=to_regnamespace(:s) AND p.prosecdef AND has_function_privilege(:r,p.oid,'EXECUTE'))"),{"s":expected_schema,"r":login}):
        raise ValueError("Report worker cannot inherit private or operational definer capabilities")
    if not c.scalar(text(f"SELECT EXISTS(SELECT FROM {s}.finance_partners WHERE id=:tenant AND is_active)"),{"tenant":tenant}):
        raise ValueError("An active authorised tenant is required")
    columns={table:{col["name"] for col in inspect(c).get_columns(table,schema=expected_schema)} for table in inspect(c).get_table_names(schema=expected_schema)}
    for table,names in columns.items():
        relation=f"{s}.{identifier(table)}"
        if c.scalar(text("SELECT has_table_privilege(:r,:t,'DELETE,TRUNCATE,TRIGGER,REFERENCES')"),{"r":login,"t":relation}):
            raise ValueError("Worker has destructive/unrelated grants")
        for column in names:
            for action in ("SELECT","INSERT","UPDATE"):
                allowed=(action=="SELECT" and table in READS and (table!="users" or column in USER_COLUMNS)) or (table=="finance_report_deliveries" and (action=="INSERT" or action=="UPDATE" and column in DELIVERY_UPDATES)) or (table=='finance_ingest_batches' and action=='INSERT')
                if not allowed and c.scalar(text("SELECT has_column_privilege(:r,:t,:column,:action)"),{"r":login,"t":relation,"column":column,"action":action}):
                    raise ValueError("Worker has unrelated or sensitive column authority")
    suffix=hashlib.sha256(login.encode()).hexdigest()[:12]
    policy_prefix="report_"+suffix
    existing=c.execute(text("SELECT x.relname,p.polname FROM pg_policy p JOIN pg_class x ON x.oid=p.polrelid WHERE x.relnamespace=to_regnamespace(:s) AND (0=ANY(p.polroles) OR (SELECT oid FROM pg_roles WHERE rolname=:r)=ANY(p.polroles))"),{"s":expected_schema,"r":login}).all()
    if any(table in READS and not name.startswith(policy_prefix) for table,name in existing):
        raise ValueError("Unexpected applicable mail worker policy")
    plan=dict(database=expected_database,schema=expected_schema,login=login,tenant=tenant,head="0028_finance_reports",apply=apply,reads=sorted(READS),writes={"finance_report_deliveries":sorted(DELIVERY_UPDATES)},inserts=["finance_ingest_batches","finance_report_deliveries"],user_columns=sorted(USER_COLUMNS))
    if not apply:return plan
    c.exec_driver_sql(f"GRANT USAGE ON SCHEMA {s} TO {role}")
    for table in sorted(READS):
        relation=f"{s}.{identifier(table)}"
        selected=USER_COLUMNS if table=="users" else columns[table]
        c.exec_driver_sql(f"ALTER TABLE {relation} ENABLE ROW LEVEL SECURITY")
        c.exec_driver_sql(f"GRANT SELECT ({','.join(identifier(x) for x in sorted(selected))}) ON {relation} TO {role}")
        predicate=f"partner_id='{tenant}'" if table not in {"users","finance_partners"} else f"id='{tenant}'" if table=="finance_partners" else f"users.is_active AND users.deleted_at IS NULL AND users.role='finance_partner' AND EXISTS(SELECT FROM {s}.finance_report_subscriptions r JOIN {s}.finance_partner_memberships m ON m.partner_id=r.partner_id AND m.user_id=r.user_id JOIN {s}.finance_partners p ON p.id=r.partner_id WHERE r.partner_id='{tenant}' AND r.user_id=users.id AND r.enabled AND m.is_active AND p.is_active)"
        if table=="finance_ingest_batches":predicate+=f" AND (source='finance-emi-statement' OR (source='finance-report-payload' AND EXISTS(SELECT FROM {s}.finance_report_subscriptions r JOIN {s}.finance_partner_memberships m ON m.partner_id=r.partner_id AND m.user_id=r.user_id WHERE r.partner_id='{tenant}' AND r.user_id=imported_by AND r.enabled AND m.is_active)))"
        operations=["SELECT"]
        if table=='finance_ingest_batches':
            c.exec_driver_sql(f'GRANT INSERT ON {relation} TO {role}')
            operations.append('INSERT')
        if table=="finance_report_deliveries":
            c.exec_driver_sql(f"GRANT INSERT ON {relation} TO {role}")
            c.exec_driver_sql(f"GRANT UPDATE ({','.join(identifier(x) for x in sorted(DELIVERY_UPDATES))}) ON {relation} TO {role}")
            operations += ["INSERT","UPDATE"]
        for operation in operations:
            name=identifier(policy_prefix+"_"+operation.lower())
            c.exec_driver_sql(f"DROP POLICY IF EXISTS {name} ON {relation}")
            write_predicate=(f"partner_id='{tenant}' AND source='finance-report-payload' AND mapping_version='digest-v1' AND summary->>'recipient_user_id'=imported_by AND EXISTS(SELECT FROM {s}.finance_report_subscriptions r JOIN {s}.finance_partner_memberships m ON m.partner_id=r.partner_id AND m.user_id=r.user_id WHERE r.partner_id='{tenant}' AND r.user_id=imported_by AND r.enabled AND m.is_active)" if table=='finance_ingest_batches' else predicate)
            clause=f"WITH CHECK ({write_predicate})" if operation=="INSERT" else f"USING ({predicate})"+(f" WITH CHECK ({predicate})" if operation=="UPDATE" else "")
            c.exec_driver_sql(f"CREATE POLICY {name} ON {relation} FOR {operation} TO {role} {clause}")
    return plan


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for field in ("login","tenant","database","schema"):p.add_argument("--"+field,required=True)
    p.add_argument("--apply",action="store_true");args=p.parse_args()
    engine=create_engine(os.environ["REPORT_WORKER_DDL_DATABASE_URL"],hide_parameters=True)
    try:
        with engine.begin() as c:
            print(json.dumps(provision(c,args.login,args.tenant,expected_database=args.database,expected_schema=args.schema,apply=args.apply)))
    finally:engine.dispose()
