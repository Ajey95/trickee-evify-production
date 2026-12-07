from pathlib import Path
import io
import importlib.util
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.database import Base
from test_finance_economics_migration import migration as prior


def migration():
    path = Path(__file__).parents[1] / "alembic/versions/0018_finance_charging_costs.py"
    assert path.exists(), "charging migration is missing"
    spec = importlib.util.spec_from_file_location("charge_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_additive_migration_preserves_old_payment_and_round_trips():
    m = migration()
    old = prior()
    engine = sa.create_engine("sqlite://")
    Base.metadata.create_all(
        engine,
        tables=[
            t
            for t in Base.metadata.sorted_tables
            if t.name not in old.TABLES + m.TABLES
        ],
    )
    with engine.begin() as c, Operations.context(MigrationContext.configure(c)):
        c.exec_driver_sql("DROP INDEX IF EXISTS ix_finance_outbox_owner")
        old.upgrade()
        c.exec_driver_sql("""INSERT INTO finance_expenses
        (id,partner_id,asset_id,owner_key,entry_id,revision,local_date,currency,category,amount,note,is_void,action_id,created_by,command_hash,created_at)
        VALUES ('old','p','a','o','bill',1,'2026-12-01','INR','charging',10,'paid',0,'x','u','h',CURRENT_TIMESTAMP)""")
        m.upgrade()
        assert c.exec_driver_sql(
            "SELECT amount,charging_session_id FROM finance_expenses"
        ).one() == (10, None)
        constraints = sa.inspect(c)
        assert any(
            fk["referred_table"] == "mobile_charging_sessions"
            for fk in constraints.get_foreign_keys("finance_expenses")
        )
        assert any(
            "data_tag" in ck["sqltext"]
            for ck in constraints.get_check_constraints("finance_expenses")
        )
        assert set(m.TABLES) <= set(sa.inspect(c).get_table_names())
        m.downgrade()
        assert (
            c.exec_driver_sql("SELECT amount FROM finance_expenses").scalar_one() == 10
        )
        m.upgrade()
        assert (
            c.exec_driver_sql(
                "SELECT charging_session_id FROM finance_expenses"
            ).scalar_one()
            is None
        )


def test_postgres_constraints_and_rls():
    m = migration()
    out = io.StringIO()
    with Operations.context(
        MigrationContext.configure(
            dialect_name="postgresql", opts={"as_sql": True, "output_buffer": out}
        )
    ):
        m.upgrade()
    sql = out.getvalue()
    assert "FOREIGN KEY(partner_id, asset_id) REFERENCES finance_assets" in sql
    for table in m.TABLES:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in sql
        for role in ["PUBLIC", "anon", "authenticated"]:
            assert f"REVOKE ALL ON TABLE {table} FROM {role}" in sql
