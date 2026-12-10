"""Warm bounded pools must fit the managed connector across all processes."""
from types import SimpleNamespace
from pathlib import Path
import runpy
import pytest
from sqlalchemy import event
from test_voice_pilot_postgres_migration import migration_db


@pytest.mark.parametrize('workers',[1,4,8])
def test_pool_reuses_every_slot_within_existing_finite_ceiling(migration_db,monkeypatch,workers):
    settings=SimpleNamespace(sqlalchemy_database_url=migration_db.url.render_as_string(hide_password=False),database_request_wait_ms=100,serving_worker_count=workers)
    monkeypatch.setattr('app.config.get_settings',lambda:settings)
    namespace=runpy.run_path(str(Path(__file__).resolve().parents[1]/'app/database.py'))
    engine=namespace['engine'];connections=[]
    event.listen(engine,'connect',lambda *args:connections.append(True))
    try:
        slots=min(15,96//workers-2)
        assert engine.pool.size()==slots
        assert workers*(engine.pool.size()+2)<=96,'Main and private pools must fit below the managed connector 100-connection ceiling'
        for _ in range(2):
            borrowed=[engine.connect() for _ in range(slots)]
            for connection in borrowed:connection.close()
            assert engine.pool.checkedin()==slots,'The admitted burst must remain warm after returning its connections'
        assert len(connections)==slots,'A second burst must not repeat database handshakes'
        assert engine.pool.timeout()<=.2,'Pool waiting must fit within the decision deadline'
    finally:engine.dispose()


def test_private_planning_pool_reserves_only_its_two_budgeted_slots(migration_db):
    from app.services.planning_access import planner_engine
    engine=planner_engine.__wrapped__(migration_db.url.render_as_string(hide_password=False))
    try:
        assert engine.pool.size()==2
        assert engine.pool._max_overflow==0
        assert engine.pool.timeout()<=.2
    finally:engine.dispose()
