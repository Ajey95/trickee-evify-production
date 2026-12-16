"""Browser sign-ins and per-dashboard activity totals."""
from alembic import op
import sqlalchemy as sa

revision = "0020_workspace_sessions"
down_revision = "0019_finance_report_preferences"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "workspace_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("device_key", sa.String(64), unique=True),
        sa.Column("device", sa.String(60), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime()),
        sa.Column("reason", sa.String(20)),
        sa.Column("last_seen", sa.DateTime()),
        sa.Column("dashboard", sa.String(40)),
        sa.Column("usage", sa.JSON(), nullable=False),
    )
    with op.batch_alter_table("refresh_sessions") as batch:
        batch.add_column(sa.Column("workspace_id", sa.String(36)))
        batch.create_foreign_key("fk_refresh_workspace", "workspace_sessions", ["workspace_id"], ["id"])
        batch.create_index("ix_refresh_sessions_workspace_id", ["workspace_id"])


def downgrade():
    with op.batch_alter_table("refresh_sessions") as batch:
        batch.drop_index("ix_refresh_sessions_workspace_id")
        batch.drop_constraint("fk_refresh_workspace", type_="foreignkey")
        batch.drop_column("workspace_id")
    op.drop_table("workspace_sessions")
