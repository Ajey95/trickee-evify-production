"""Exercise 0014 against the exact pre-change schema, in disposable SQLite.

Earlier migrations require Postgres extensions, so do not misrepresent this as
a validation of the entire migration history or of production Postgres.
"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text
    with TemporaryDirectory(prefix='supervisor-migration-') as directory:
        url = 'sqlite:///'+str(Path(directory)/'migration.db')
        os.environ.update(DATABASE_URL=url, ENVIRONMENT='development')
        from app.config import get_settings
        get_settings.cache_clear()
        source = subprocess.check_output(['git', 'show', '904dcd7:production/backend/app/models/entities.py']).decode('utf-8')
        source = source.replace('from app.database import Base',
                                'from sqlalchemy.orm import DeclarativeBase\nclass Base(DeclarativeBase):\n    pass')
        baseline = types.ModuleType('supervisor_migration_baseline')
        sys.modules[baseline.__name__] = baseline
        exec(compile(source, '<pre-change model schema>', 'exec'), baseline.__dict__)
        engine = create_engine(url)
        baseline.Base.metadata.create_all(engine)
        engine.dispose()
        config = Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
        command.stamp(config, '0013_mobile_action_button')
        command.upgrade(config, '0014_prediction_supervisor')
        engine = create_engine(url)
        columns = {column['name']: column for column in inspect(engine).get_columns('telemetry')}
        assert columns['regen_status']['nullable'] and 'input_quality' in columns
        engine.dispose()
        command.downgrade(config, '0013_mobile_action_button')
        command.upgrade(config, '0014_prediction_supervisor')
        engine = create_engine(url)
        assert 'safety_hold_reason' in {column['name'] for column in inspect(engine).get_columns('vehicles')}
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO fleets (id,name,city,created_at,updated_at) VALUES ('f','Fixture','Fixture',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
            connection.execute(text("INSERT INTO vehicles (id,fleet_id,vehicle_code,make,model,battery_capacity_kwh,max_range_km,battery_chemistry,manufacture_year,is_active,created_at,updated_at) VALUES ('v','f','V','Fixture','Fixture',1.824,85,'LFP',2026,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
            connection.execute(text("INSERT INTO telemetry (id,vehicle_id,recorded_at,soc,current,battery_voltage,speed,temp_max,soh,power,power_density,voltage_sag_v,minute_of_day,day_of_week,created_at) VALUES ('t','v','2026-12-07 00:00:00',50,3,52,20,30,95,156,.08,1,500,1,CURRENT_TIMESTAMP)"))
        engine.dispose()
        try:
            command.downgrade(config, '0013_mobile_action_button')
        except RuntimeError as exc:
            assert 'no values were invented' in str(exc)
        else:
            raise AssertionError('Rollback must refuse null evidence')
        engine = create_engine(url)
        with engine.connect() as connection:
            assert connection.execute(text("SELECT regen_status FROM telemetry WHERE id='t'")).scalar() is None
        engine.dispose()
    print('PASS: 0014 upgrade/downgrade/upgrade; destructive rollback refused; null evidence preserved (SQLite only)')


if __name__ == '__main__':
    main()
