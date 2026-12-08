"""Use source-statement time for new PostgreSQL programme interval proofs."""

from alembic import op
from app.services.programme_interval_clock import install_clock_guard

revision = "0026_programme_statement_clock"
down_revision = "0025_programme_interval_clock"
branch_labels = None
depends_on = None


def upgrade():
    install_clock_guard(op.get_bind(), refresh_pg_functions=True)


def downgrade():
    raise RuntimeError("Retain statement-time programme interval verification")
