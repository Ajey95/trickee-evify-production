"""Pin trip attribution, record as-known queue windows and requalify legacy projections."""

from alembic import op
from app.models.programmes import (
    ProgrammeAttribution,
    ProgrammePendingWindow,
    ProgrammeLegacyPosting,
    ProgrammeTrackingStart,
)
from app.services.programme_history import install_history
from scripts.programme_acl import private_table

revision = "0023_programme_evidence_guards"
down_revision = "0022_operational_programmes"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    for table in (
        ProgrammeAttribution.__table__,
        ProgrammePendingWindow.__table__,
        ProgrammeLegacyPosting.__table__,
        ProgrammeTrackingStart.__table__,
    ):
        table.create(conn)
        if conn.dialect.name == "postgresql":
            conn.exec_driver_sql(f"ALTER TABLE {table.name} ENABLE ROW LEVEL SECURITY")
            private_table(conn, table.name)
    install_history(conn, upgrade=True)
    if conn.dialect.name == "postgresql":
        # Existing 0022 callers stay closed until the operator reprovisions the updated routines and grants.
        for table in (
            "programme_entries",
            "programme_trips",
            "programme_services",
            "programme_policies",
        ):
            for mode in ("select", "insert"):
                conn.exec_driver_sql(
                    f"DROP POLICY IF EXISTS programmes_ui_{mode} ON {table}"
                )
        from sqlalchemy import text

        for login in conn.scalars(text("SELECT login FROM programme_worker_bindings")):
            role = conn.dialect.identifier_preparer.quote_identifier(login)
            conn.exec_driver_sql(
                f"REVOKE ALL ON programme_trips,programme_wallets,programme_entries FROM {role}"
            )
        # A legacy SECURITY DEFINER function could otherwise keep serving raw rows
        # after its old table policies were removed. Restore only reviewed routines.
        acl = conn.execute(
            text("""SELECT p.oid::regprocedure::text signature,a.grantee,r.rolname
            FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
            LEFT JOIN pg_roles r ON r.oid=a.grantee WHERE p.pronamespace=current_schema()::regnamespace
            AND (left(p.proname,10)='programme_' OR p.proname='planner_owned_trip') AND p.prorettype<>'trigger'::regtype
            AND a.grantee<>p.proowner AND a.privilege_type='EXECUTE'""")
        ).all()
        for signature, grantee, login in acl:
            role = (
                conn.dialect.identifier_preparer.quote_identifier(login)
                if grantee
                else "PUBLIC"
            )
            conn.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM {role}")
        # Reapply only after the private-login provisioning has installed budget-purpose restrictions.
        for name, table in (
            ("planner_source_job_read", "finance_earnings_outbox"),
            ("planner_schedule_read", "finance_insurance_plans"),
        ):
            conn.exec_driver_sql(f"DROP POLICY IF EXISTS {name} ON {table}")


def downgrade():
    raise RuntimeError("Retain historical evidence and job attribution")
