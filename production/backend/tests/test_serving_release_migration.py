import pytest
from sqlalchemy import text
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


def test_one_locked_forward_migration_keeps_populated_finance(serving):
    from scripts.release_migrate import upgrade_locked
    owner, _, _ = serving
    schema = owner.url.query["options"].split("=", 1)[1]
    with pytest.raises(ValueError,match="artifact head differs"):
        upgrade_locked(owner.url, owner.url.database, schema, "0018_finance_charging_costs", "0027_road_authority")
    with owner.connect() as lock:
        lock.execute(text("SELECT pg_advisory_lock(hashtextextended(:key,0))"), {"key": "voice-forward:"+owner.url.database+":"+schema})
        try:
            with pytest.raises(ValueError, match="already active"):
                upgrade_locked(owner.url, owner.url.database, schema, "0018_finance_charging_costs", "0028_finance_reports")
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(hashtextextended(:key,0))"), {"key": "voice-forward:"+owner.url.database+":"+schema})
    result = upgrade_locked(owner.url, owner.url.database, schema, "0018_finance_charging_costs", "0028_finance_reports")
    assert result["head"] == "0028_finance_reports"
    assert result["finance_counts"]["finance_charging_costs"] == 2
    assert result["finance_counts"]["finance_expenses"] == 2
    with owner.connect() as c:
        assert c.scalar(text("SELECT amount FROM finance_expenses WHERE id='expense-2'")) == 18
        assert c.scalar(text("SELECT count(*) FROM finance_charging_costs WHERE revision=2 AND status='manual'")) == 1
