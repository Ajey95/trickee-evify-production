"""The existing fifteen-slot budget must reuse a burst instead of reconnecting."""
from types import SimpleNamespace
from pathlib import Path
import runpy
from sqlalchemy import event
from test_voice_pilot_postgres_migration import migration_db


def test_pool_reuses_every_slot_within_existing_finite_ceiling(migration_db,monkeypatch):
    settings=SimpleNamespace(sqlalchemy_database_url=migration_db.url.render_as_string(hide_password=False),database_request_wait_ms=100)
    monkeypatch.setattr('app.config.get_settings',lambda:settings)
    namespace=runpy.run_path(str(Path(__file__).resolve().parents[1]/'app/database.py'))
    engine=namespace['engine'];connections=[]
    event.listen(engine,'connect',lambda *args:connections.append(True))
    try:
        for _ in range(2):
            borrowed=[engine.connect() for _ in range(15)]
            for connection in borrowed:connection.close()
            assert engine.pool.checkedin()==15,'The admitted burst must remain warm after returning its connections'
        assert len(connections)==15,'A second burst must not repeat database handshakes'
        assert engine.pool.timeout()<=.2,'Pool waiting must fit within the decision deadline'
    finally:engine.dispose()
