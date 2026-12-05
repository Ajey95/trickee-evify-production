import importlib.util
import io
from pathlib import Path
from sqlalchemy import create_engine, inspect
from alembic.operations import Operations
from alembic.migration import MigrationContext
from app.database import Base
from app import models


def migration():
    path = Path(__file__).parents[1] / "alembic/versions/0017_finance_economics.py"
    assert path.exists(), "Additive net-earnings migration is missing"
    spec = importlib.util.spec_from_file_location("economics_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_economics_additive_migration_round_trip():
    module = migration()
    engine = create_engine("sqlite://")
    tables = [t for t in Base.metadata.sorted_tables if t.name not in module.TABLES]
    Base.metadata.create_all(engine, tables=tables)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP INDEX IF EXISTS ix_finance_outbox_owner")
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            assert set(module.TABLES).issubset(inspect(connection).get_table_names())
            module.downgrade()
            assert all(t.name in inspect(connection).get_table_names() for t in tables)


def test_economics_postgres_tables_deny_direct_access():
    module = migration()
    out = io.StringIO()
    with Operations.context(
        MigrationContext.configure(
            dialect_name="postgresql", opts={"as_sql": True, "output_buffer": out}
        )
    ):
        module.upgrade()
    sql = out.getvalue()
    for table in module.TABLES:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in sql
        assert f"REVOKE ALL ON TABLE {table} FROM PUBLIC" in sql
        assert f"REVOKE ALL ON TABLE {table} FROM authenticated" in sql
