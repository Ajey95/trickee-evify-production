"""Bootstrap only a fresh, explicitly isolated staging database."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from psycopg2 import sql
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.config import get_settings
from app.database import SessionLocal, engine
from app.models import Fleet, Vehicle, Driver, User
from app.services.auth import hash_password
from scripts.ev_demo_data import assert_demo_records, assert_demo_target, DEMO_EMAIL, SCENARIOS


def main():
    settings = get_settings()
    assert_demo_target(settings.environment, engine.url.database)
    password = os.environ['DEMO_LOAD_PASSWORD']
    fresh = not inspect(engine).has_table('fleets')
    config = Config('alembic.ini')
    expected_head = ScriptDirectory.from_config(config).get_current_head()
    if fresh:
        command.upgrade(config, 'head')
    else:
        with engine.connect() as connection:
            if connection.execute(text('SELECT version_num FROM alembic_version')).scalars().all() != [expected_head]:
                raise ValueError('Unexpected demo schema; run the dedicated forward migration before seeding')
    with SessionLocal() as db:
        assert_demo_records(db)
        fleet = db.query(Fleet).first()
        if fleet is None:
            fleet = Fleet(name='DEMO EV Supervisor - SYNTHETIC ONLY', city='Surat'); db.add(fleet); db.flush()
        admin = db.query(User).filter_by(email=DEMO_EMAIL).first()
        if admin is None:
            db.add(User(fleet_id=fleet.id, email=DEMO_EMAIL, full_name='DEMO Load Operator',
                        role='fleet_operator', password_hash=hash_password(password)))
        for index in range(50):
            code = f'DEMO-EV-{index:03d}'
            if db.query(Vehicle).filter_by(vehicle_code=code).first():
                continue
            driver = Driver(fleet_id=fleet.id, driver_code=f'DEMO-DRV-{index:03d}', full_name=f'DEMO Driver {index:03d}')
            db.add(driver); db.flush()
            db.add(Vehicle(fleet_id=fleet.id, vehicle_code=code, make='SYNTHETIC', model='Demo 1.824kWh scooter',
                           battery_capacity_kwh=1.824, max_range_km=85))
            db.add(User(fleet_id=fleet.id, driver_id=driver.id, email=f'driver{index:03d}@demo.trickee.co.in',
                        full_name=f'DEMO Driver {index:03d}', role='driver'))
        db.commit()
        # Give the API a separate ordinary Postgres login, not the bootstrap
        # Cloud SQL administration role. Never interpolate credential text.
        runtime = make_url(os.environ['DEMO_RUNTIME_DATABASE_URL'])
        assert_demo_target(settings.environment, runtime.database)
        if runtime.username != 'ev_supervisor_demo':
            raise ValueError('Unexpected runtime role')
        with engine.begin() as connection:
            cursor = connection.connection.cursor()
            cursor.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (runtime.username,))
            if cursor.fetchone() is None:
                cursor.execute(sql.SQL('CREATE ROLE {} LOGIN NOINHERIT PASSWORD %s').format(sql.Identifier(runtime.username)), (runtime.password,))
            cursor.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(runtime.database), sql.Identifier(runtime.username)))
            cursor.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(sql.Identifier(runtime.username)))
            cursor.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}').format(sql.Identifier(runtime.username)))
            cursor.execute(sql.SQL('REVOKE ALL ON TABLE alembic_version FROM {}').format(sql.Identifier(runtime.username)))
            cursor.execute(sql.SQL('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}').format(sql.Identifier(runtime.username)))
            cursor.close()
        print(json.dumps({'demo_bootstrap': 'complete', 'database': engine.url.database,
                          'fresh_postgres_migration': fresh, 'vehicles': db.query(Vehicle).count(),
                          'scenario_mix': list(SCENARIOS), 'synthetic_only': True}))


if __name__ == '__main__':
    main()
