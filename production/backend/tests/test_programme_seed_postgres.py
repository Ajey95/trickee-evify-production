from uuid import uuid4
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from alembic import command
from alembic.config import Config
from test_voice_pilot_postgres_migration import migration_db as migration_db
from app.config import get_settings


def test_dedicated_postgres_seed_refuses_other_schema_and_replays(
    migration_db, monkeypatch
):
    from scripts.seed_programmes_demo import seed_postgres, TENANT
    from app.models.programmes import ProgrammeEntry, ProgrammeTrip

    with pytest.raises(ValueError):
        seed_postgres(migration_db, TENANT, "isolated-demo")
    schema = "programme_demo_" + uuid4().hex
    with migration_db.begin() as c:
        c.exec_driver_sql(f"CREATE SCHEMA {schema}")
    eg = create_engine(
        migration_db.url.update_query_dict({"options": f"-csearch_path={schema}"})
    )
    try:
        monkeypatch.setenv("DATABASE_URL", eg.url.render_as_string(hide_password=False))
        get_settings.cache_clear()
        command.upgrade(Config("alembic.ini"), "head")
        assert seed_postgres(eg, TENANT, "isolated-demo") == "seeded"
        assert seed_postgres(eg, TENANT, "isolated-demo") == "already_seeded"
        with Session(eg) as db:
            assert len(db.scalars(select(ProgrammeTrip)).all()) == 3
            assert (
                len(
                    db.scalars(
                        select(ProgrammeEntry).filter_by(kind="trip_reversal")
                    ).all()
                )
                == 1
            )
            assert db.scalar(text("SELECT SUM(balance) FROM programme_wallets")) == 10
    finally:
        eg.dispose()
        get_settings.cache_clear()
        with migration_db.begin() as c:
            c.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
