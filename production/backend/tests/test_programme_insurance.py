from datetime import datetime
from types import SimpleNamespace
from decimal import Decimal
from test_finance_economics import env as env
from app.models.finance import FinanceInsurancePlan
from app.services.finance_insurance import assess


def test_stored_energy_archetype_cannot_recommend(env):
    e = env
    rules = dict(
        version="unsafe-import",
        min_samples=5,
        min_days=1,
        require_verified_driver=False,
        conditions=[
            dict(
                metric="archetype_confidence",
                op="gte",
                threshold=0,
                outcome="consider_discount",
                reason="x",
                premium_multiplier=0.9,
            )
        ],
    )
    plan = FinanceInsurancePlan(
        partner_id=e.partner.id,
        asset_id=e.asset.id,
        policy_reference="fixture",
        insurer="demo",
        currency="INR",
        frequency="annual",
        premium=Decimal("3600"),
        effective_at=datetime(2026, 1, 1),
        source_reference="untrusted import",
        rules=rules,
    )
    e.db.add(plan)
    e.db.flush()
    metrics = dict(
        quality={"sample_count": 100},
        metrics={
            "archetype_confidence": {
                "sample_count": 100,
                "observed_days": 4,
                "value": 90,
            }
        },
        input_hash="import-evidence",
        archetype="energy context",
        event_ids=[],
    )
    result = assess(
        e.db,
        SimpleNamespace(partner_id=e.partner.id),
        e.asset,
        metrics,
        plan,
        datetime(2026, 12, 1),
        datetime(2026, 12, 6),
    )
    assert result["proposed_premium"] is None and result["state"] == "insufficient_data"
