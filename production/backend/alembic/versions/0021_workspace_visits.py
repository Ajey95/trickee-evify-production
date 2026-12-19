"""Keep the individual foreground intervals behind page totals."""
from alembic import op
import sqlalchemy as sa

revision = "0021_workspace_visits"
down_revision = "0020_workspace_sessions"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "workspace_visits",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspace_sessions.id"), nullable=False, index=True),
        sa.Column("page", sa.String(40), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False, index=True),
        sa.Column("last_seen", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("workspace_visits")
