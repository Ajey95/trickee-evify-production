"""Self-service partner report opt-in and durable provider idempotency receipts."""
from alembic import op
import sqlalchemy as sa

revision = "0028_finance_reports"
down_revision = "0027_road_authority"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("finance_report_subscriptions",
        sa.Column("partner_id", sa.String(36), sa.ForeignKey("finance_partners.id"), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("cadence", sa.String(10), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("cadence IN ('daily','weekly')"))
    op.create_table("finance_report_deliveries",
        sa.Column("partner_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), primary_key=True),
        sa.Column("period_key", sa.String(40), primary_key=True),
        sa.Column("provider_key", sa.String(64), unique=True, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("first_attempt_at", sa.DateTime(), nullable=False),
        sa.Column("retry_after", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["partner_id", "user_id"], ["finance_report_subscriptions.partner_id", "finance_report_subscriptions.user_id"]),
        sa.CheckConstraint("attempts >= 0"),
        sa.CheckConstraint("status IN ('pending','sent','retry','review_required')"))
    if op.get_bind().dialect.name == "postgresql":
        for table in ("finance_report_subscriptions", "finance_report_deliveries"):
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            for role in ("anon", "authenticated"):
                op.execute(f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN REVOKE ALL ON TABLE {table} FROM {role}; END IF; END $$")


def downgrade():
    raise RuntimeError("Preserve opt-in and email dispatch history; use a forward migration")
