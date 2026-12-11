"""Join the independently deployed finance and prediction-supervisor revisions."""

revision = "0019_voice_pilot_merge"
down_revision = ("0018_finance_charging_costs", "0014_prediction_supervisor")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    # The integrated schema is a forward-only deployment boundary.
    raise RuntimeError("Downgrade across the voice pilot merge is unsupported")
