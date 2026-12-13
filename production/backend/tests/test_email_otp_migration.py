import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_otp_migration_round_trip_preserves_users_and_financial_sentinel():
    engine=sa.create_engine('sqlite:///:memory:')
    with engine.begin() as connection:
        connection.execute(sa.text('CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, role VARCHAR(50), google_sub VARCHAR(128))'))
        connection.execute(sa.text("INSERT INTO users VALUES ('existing','fleet_operator','preserved-google-sub')"))
        connection.execute(sa.text('CREATE TABLE financial_sentinel (id INTEGER PRIMARY KEY, amount NUMERIC(14,2))'))
        connection.execute(sa.text('INSERT INTO financial_sentinel VALUES (1,1234.56)'))
        original=list(connection.execute(sa.text('SELECT * FROM users')))
        path=Path(__file__).parents[1]/'alembic/versions/0020_email_otp.py'
        spec=importlib.util.spec_from_file_location('email_otp_migration',path)
        migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
        migration.op=Operations(MigrationContext.configure(connection))
        migration.upgrade()
        assert {'auth_email_otp_challenges','auth_email_otp_limits'}.issubset(sa.inspect(connection).get_table_names())
        assert list(connection.execute(sa.text('SELECT * FROM users')))==original
        assert float(connection.execute(sa.text('SELECT amount FROM financial_sentinel')).scalar_one())==1234.56
        migration.downgrade()
        assert set(sa.inspect(connection).get_table_names())=={'users','financial_sentinel'}
        assert list(connection.execute(sa.text('SELECT * FROM users')))==original
