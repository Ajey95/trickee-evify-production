import importlib.util
from pathlib import Path

import pytest

from app.models import Fleet, Vehicle


def test_rollback_cannot_drop_an_active_safety_hold(db_session, monkeypatch):
    path = Path(__file__).parents[1]/'alembic/versions/0014_prediction_supervisor.py'
    spec = importlib.util.spec_from_file_location('supervisor_migration', path)
    migration = importlib.util.module_from_spec(spec); spec.loader.exec_module(migration)
    vehicle = Vehicle(fleet=Fleet(name='Rollback fixture', city='Fixture'), vehicle_code='HOLD', safety_hold_reason='hot_battery')
    db_session.add(vehicle); db_session.commit()
    monkeypatch.setattr(migration.op, 'get_bind', lambda: db_session.connection())
    def forbidden(*args, **kwargs):
        raise AssertionError('Attempted schema deletion while a safety hold is active')
    monkeypatch.setattr(migration.op, 'drop_column', forbidden)
    with pytest.raises(RuntimeError, match='active safety holds'):
        migration.downgrade()
