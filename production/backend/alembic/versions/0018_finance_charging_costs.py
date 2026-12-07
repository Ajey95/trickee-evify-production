"""Reviewed tariffs, immutable purchase receipts and optional expense linkage."""

from alembic import op
import sqlalchemy as sa

revision = "0018_finance_charging_costs"
down_revision = "0017_finance_economics"
branch_labels = None
depends_on = None
TABLES = ["finance_charging_tariffs", "finance_charging_costs"]


def common():
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column(
            "partner_id",
            sa.String(36),
            sa.ForeignKey("finance_partners.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("data_tag", sa.String(20), nullable=False, server_default="finance"),
        sa.CheckConstraint("data_tag = 'finance'"),
    ]


def upgrade():
    op.create_table(
        TABLES[0],
        *common(),
        sa.Column("action_id", sa.String(80), nullable=False),
        sa.Column(
            "created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column("command_hash", sa.String(64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("retired_by", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("retire_action_id", sa.String(80)),
        sa.Column("retirement", sa.JSON()),
        sa.UniqueConstraint("created_by", "action_id"),
        sa.UniqueConstraint("retired_by", "retire_action_id"),
    )
    op.create_table(
        TABLES[1],
        *common(),
        sa.Column("asset_id", sa.String(36), nullable=False, index=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("mobile_charging_sessions.id"),
            nullable=False,
        ),
        sa.Column(
            "driver_id", sa.String(36), sa.ForeignKey("drivers.id"), nullable=False
        ),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("action_id", sa.String(80)),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("command_hash", sa.String(64)),
        sa.Column("basis", sa.JSON(), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("payment", sa.JSON()),
        sa.Column("correction_note", sa.String(255)),
        sa.ForeignKeyConstraint(
            ["partner_id", "asset_id"],
            ["finance_assets.partner_id", "finance_assets.id"],
        ),
        sa.UniqueConstraint("asset_id", "session_id", "revision"),
        sa.UniqueConstraint("created_by", "action_id"),
        sa.CheckConstraint("revision > 0"),
        sa.CheckConstraint(
            "status IN ('pending','unavailable','estimated','manual','excluded')"
        ),
    )
    op.create_index(
        "ix_finance_charge_day", TABLES[1], ["partner_id", "asset_id", "local_date"]
    )
    # SQLite supports inline REFERENCES for nullable additive columns; avoiding
    # a batch rebuild also preserves the legacy unnamed finance tag check.
    op.execute(
        "ALTER TABLE finance_expenses ADD COLUMN charging_session_id VARCHAR(36) REFERENCES mobile_charging_sessions(id)"
    )
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            for role in ("anon", "authenticated"):
                op.execute(
                    f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN REVOKE ALL ON TABLE {table} FROM {role}; END IF; END $$"
                )


def downgrade():
    op.drop_column("finance_expenses", "charging_session_id")
    for table in reversed(TABLES):
        op.drop_table(table)
