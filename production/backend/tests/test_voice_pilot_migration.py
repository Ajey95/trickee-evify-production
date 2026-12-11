from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from app.config import get_settings


def test_initial_revision_does_not_precreate_later_tables_or_supervisor_columns(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'initial.db'}"
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "0001_initial")
        engine = create_engine(url)
        try:
            inspector = inspect(engine)
            assert inspector.has_table("telemetry")
            assert not inspector.has_table("finance_charging_costs")
            assert not inspector.has_table("mobile_location_points")
            columns = {column["name"]: column for column in inspector.get_columns("telemetry")}
            assert "input_quality" not in columns
            assert columns["regen_status"]["nullable"] is False
        finally:
            engine.dispose()
    finally:
        get_settings.cache_clear()


def test_finance_and_supervisor_share_one_forward_upgrade_target():
    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    head = scripts.get_current_head()
    merge = scripts.get_revision("0019_voice_pilot_merge")
    if head != merge.revision:
        assert merge.revision in {rev.revision for rev in scripts.iterate_revisions(head, "base")}
    assert set(merge.down_revision) == {
        "0018_finance_charging_costs", "0014_prediction_supervisor",
    }
