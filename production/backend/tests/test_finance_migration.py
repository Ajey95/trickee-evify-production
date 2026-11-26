import importlib.util
import io
from pathlib import Path
from sqlalchemy import create_engine, inspect
from alembic.operations import Operations
from alembic.migration import MigrationContext
from app.database import Base


def migration():
    path = Path(__file__).parents[1] / "alembic/versions/0016_finance_workspace.py"
    spec = importlib.util.spec_from_file_location("finance_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_finance_additive_migration_preserves_operational_tables():
    engine = create_engine("sqlite://")
    operational = [
        t for t in Base.metadata.sorted_tables if not t.name.startswith("finance_")
    ]
    Base.metadata.create_all(engine, tables=operational)
    module = migration()
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            assert set(module.FINANCE_TABLES).issubset(
                inspect(connection).get_table_names()
            )
            assert len(module.FINANCE_TABLES) == 11
            module.downgrade()
            assert all(
                t.name in inspect(connection).get_table_names() for t in operational
            )


def test_postgres_migration_protects_every_finance_table():
    module = migration()
    out = io.StringIO()
    with Operations.context(
        MigrationContext.configure(
            dialect_name="postgresql", opts={"as_sql": True, "output_buffer": out}
        )
    ):
        module.upgrade()
    sql = out.getvalue()
    for table in module.FINANCE_TABLES:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in sql
        assert f"REVOKE ALL ON TABLE {table} FROM authenticated" in sql
        assert f"REVOKE ALL ON TABLE {table} FROM anon" in sql
