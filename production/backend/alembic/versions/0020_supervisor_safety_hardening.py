"""Persist one safety transition per fault observation and rolling notification claims."""

from alembic import op
import sqlalchemy as sa

revision = "0020_supervisor_safety_hardening"
down_revision = "0019_voice_pilot_merge"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "vehicle_safety_fault_events",
        sa.Column("vehicle_id", sa.String(36), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("observation_key", sa.String(64), primary_key=True),
        sa.Column("observed_at", sa.DateTime()),
        sa.Column("latched_at", sa.DateTime(), nullable=False),
        sa.Column("reason", sa.String(80), nullable=False),
    )
    op.create_table(
        "notification_dispatch_windows",
        sa.Column("driver_id", sa.String(36), sa.ForeignKey("drivers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("vehicle_id", sa.String(36), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("alert_type", sa.String(50), primary_key=True),
        sa.Column("suppress_until", sa.DateTime(), nullable=False),
    )
    if op.get_bind().dialect.name == "postgresql":
        for table in ("vehicle_safety_fault_events", "notification_dispatch_windows"):
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            for role in ("anon", "authenticated"):
                op.execute(
                    f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') "
                    f"THEN REVOKE ALL ON TABLE {table} FROM {role}; END IF; END $$"
                )


def downgrade():
    raise RuntimeError("Downgrade refused: removing fault identities could reapply reviewed observations")
