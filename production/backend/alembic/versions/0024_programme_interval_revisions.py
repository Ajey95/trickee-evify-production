"""Keep corrected interval verification across subsequent physical reassignment."""

from alembic import op
from app.models.programmes import ProgrammeIntervalRevision
from app.services.programme_interval_history import install_intervals
from scripts.programme_acl import private_table

revision = "0024_programme_interval_evidence"
down_revision = "0023_programme_evidence_guards"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    table = ProgrammeIntervalRevision.__table__
    table.create(conn)
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(f"ALTER TABLE {table.name} ENABLE ROW LEVEL SECURITY")
        private_table(conn, table.name)
        # Retire 0023's live enrollment probes until the updated service is provisioned.
        from sqlalchemy import text

        for login in conn.scalars(text("SELECT login FROM programme_worker_bindings")):
            role = conn.dialect.identifier_preparer.quote_identifier(login)
            for name in ("identity", "points", "statement", "meter", "bill", "events"):
                sig = f"programme_source_{name}(varchar)"
                if conn.scalar(
                    text("SELECT to_regprocedure(:sig) IS NOT NULL"), {"sig": sig}
                ):
                    conn.exec_driver_sql(
                        f"REVOKE EXECUTE ON FUNCTION {sig} FROM {role}"
                    )
    install_intervals(conn, upgrade=True)


def downgrade():
    raise RuntimeError("Retain corrected interval authorization history")
