"""Append programme histories and transactional source invalidation."""

from alembic import op
from importlib import import_module
from app.models.programmes import TABLES
from app.services.programme_invalidation import install

revision = "0022_operational_programmes"
down_revision = "0021_financial_planning"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    import sqlalchemy as sa

    op.create_table(
        "programme_worker_bindings",
        sa.Column("login", sa.String(63), primary_key=True),
        sa.Column("partner_id", sa.String(36), nullable=False),
    )
    if conn.dialect.name == "postgresql":
        op.execute("ALTER TABLE programme_worker_bindings ENABLE ROW LEVEL SECURITY")
        import_module("scripts.programme_acl").private_table(
            conn, "programme_worker_bindings"
        )
    for table in TABLES:
        table.create(conn)
        if conn.dialect.name == "postgresql":
            op.execute(f"ALTER TABLE {table.name} ENABLE ROW LEVEL SECURITY")
            import_module("scripts.programme_acl").private_table(conn, table.name)
    install(conn, backfill=True)


def downgrade():
    raise RuntimeError(
        "Programme evidence, service and wallet histories must be retained"
    )
