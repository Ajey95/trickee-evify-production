"""Bind programme interval authority to an elapsed source clock."""

from alembic import op
from app.services.programme_interval_clock import install_clock_guard

revision = "0025_programme_interval_clock"
down_revision = "0024_programme_interval_evidence"
branch_labels = None
depends_on = None


def upgrade():
    install_clock_guard(op.get_bind())


def downgrade():
    raise RuntimeError("Retain interval verification and corrective evidence")
