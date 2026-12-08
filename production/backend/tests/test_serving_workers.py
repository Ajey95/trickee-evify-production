from secrets import token_urlsafe
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


def test_bounded_charging_worker_has_no_unscoped_or_private_authority(serving, monkeypatch):
    from scripts.provision_serving_worker import provision_worker
    from app.services.serving_workers import worker_engine
    from app.workers import charging_costs
    from app.config import get_settings

    owner, _, _ = serving
    name, password = "charge_"+uuid4().hex, token_urlsafe(32)
    runtime = create_engine(owner.url.set(username=name, password=password))
    monkeypatch.setenv("CHARGING_WORKER_DATABASE_URL", runtime.url.render_as_string(hide_password=False))
    monkeypatch.setenv("FINANCE_ENABLED", "true")
    monkeypatch.setenv("WORKER_EXPECTED_DATABASE", owner.url.database)
    monkeypatch.setenv("WORKER_EXPECTED_SCHEMA", owner.url.query['options'].split('=',1)[1])
    monkeypatch.setenv("WORKER_EXPECTED_LOGIN", name)
    get_settings.cache_clear()
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD '{password}'")
            c.exec_driver_sql("""UPDATE finance_charging_costs SET inputs=inputs::jsonb || '{"currency":"INR","latitude":null,"longitude":null,"station_place_id":null,"station_name":null}'::jsonb,
              basis=basis::jsonb || '{"currency":"INR"}'::jsonb""")
            c.exec_driver_sql("UPDATE finance_charging_costs SET status='pending' WHERE id='m'")
            provision_worker(c, name, "charging")
        with Session(runtime) as db:
            assert db.scalar(text("SELECT count(*) FROM finance_charging_costs")) == 0
            assert db.scalar(text("SELECT has_table_privilege(current_user,'users','SELECT')")) is False
            assert db.scalar(text("SELECT has_schema_privilege(current_user,current_schema(),'CREATE')")) is False
            ids = db.execute(text("SELECT id FROM serving_worker_candidates('charging',10)")).scalars().all()
            assert ids == ["m"]
        assert charging_costs.run_once(10) == 1
        with owner.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM finance_charging_costs WHERE session_id='c'")) == 3
            assert c.scalar(text("SELECT status FROM finance_charging_costs ORDER BY revision DESC LIMIT 1")) == "unavailable"
        assert charging_costs.run_once(10) == 0
    finally:
        runtime.dispose()
        for eg in list(worker_engine.cache_info() and [worker_engine("charging")]):
            eg.dispose()
        worker_engine.cache_clear()
        get_settings.cache_clear()
        with owner.begin() as c:
            if c.scalar(text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)"), {"r": name}):
                c.exec_driver_sql(f"DROP OWNED BY {name}")
                c.exec_driver_sql(f"DROP ROLE {name}")


def test_earnings_worker_is_distinct_and_commits_only_exact_due_job(serving, monkeypatch):
    from scripts.provision_serving_worker import provision_worker
    from app.services.serving_workers import worker_engine, worker_session
    from app.workers import finance_earnings
    from app.config import get_settings
    from test_voice_pilot_postgres_migration import _insert, STAMPED_AT
    from sqlalchemy.exc import DBAPIError
    owner, _, _ = serving
    name,password='earn_'+uuid4().hex,token_urlsafe(32)
    runtime=create_engine(owner.url.set(username=name,password=password))
    monkeypatch.setenv('EARNINGS_WORKER_DATABASE_URL',runtime.url.render_as_string(hide_password=False))
    monkeypatch.setenv('FINANCE_ENABLED','true')
    monkeypatch.setenv('WORKER_EXPECTED_DATABASE',owner.url.database)
    monkeypatch.setenv('WORKER_EXPECTED_SCHEMA',owner.url.query['options'].split('=',1)[1])
    monkeypatch.setenv('WORKER_EXPECTED_LOGIN',name)
    get_settings.cache_clear()
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD '{password}'")
            _insert(c,'finance_earnings_outbox',id='due-job',partner_id='p',asset_id='a',source='fixture',origin='mobile_session',origin_id='trip',ride_id='ride',driver_verified=False,completed_at=STAMPED_AT,status='queued',next_attempt_at=STAMPED_AT,attempt_count=0,created_at=STAMPED_AT)
            provision_worker(c,name,'earnings')
        with Session(runtime) as db:
            assert db.scalar(text('SELECT count(*) FROM finance_earnings_outbox'))==0
            assert db.execute(text("SELECT id FROM serving_worker_candidates('earnings',50)")).scalars().all()==['due-job']
            assert db.execute(text("SELECT id FROM serving_worker_candidates('charging',50)")).scalars().all()==[]
            with pytest.raises(DBAPIError):
                db.execute(text('SELECT serving_charging_capability()'))
        with worker_session('earnings','due-job') as db:
            assert db.scalar(text('SELECT id FROM finance_assets'))=='a'
            with pytest.raises(DBAPIError):
                db.execute(text("UPDATE finance_assets SET enrollment_active=false WHERE id='a'"));db.commit()
        assert finance_earnings.run_once()==1
        with owner.connect() as c:
            assert c.execute(text("SELECT status,last_error FROM finance_earnings_outbox WHERE id='due-job'")).one()==('manual_required','provider_not_selected')
        assert finance_earnings.run_once()==0
    finally:
        runtime.dispose()
        if worker_engine.cache_info().currsize:
            worker_engine('earnings').dispose()
        worker_engine.cache_clear();get_settings.cache_clear()
        with owner.begin() as c:
            if c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':name}):
                c.exec_driver_sql(f'DROP OWNED BY {name}')
                c.exec_driver_sql(f'DROP ROLE {name}')


def test_immediate_api_resolver_keeps_actual_actor_in_fresh_nonowner_session(serving,monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.orm import sessionmaker
    from scripts.provision_serving import provision
    from app.workers.charging_costs import resolve_one
    from app.config import get_settings
    owner,runtime,login=serving
    command.upgrade(Config('alembic.ini'),'head')
    with owner.begin() as c:
        c.exec_driver_sql("UPDATE finance_charging_costs SET inputs=inputs::jsonb || '{\"currency\":\"INR\",\"latitude\":null,\"longitude\":null,\"station_place_id\":null,\"station_name\":null}'::jsonb,basis=basis::jsonb || '{\"currency\":\"INR\"}'::jsonb")
        c.exec_driver_sql("UPDATE finance_charging_costs SET status='pending' WHERE id='m'")
        provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0026_programme_statement_clock',apply=True)
    monkeypatch.setenv('FINANCE_ENABLED','true')
    monkeypatch.setenv('CHARGING_GOOGLE_SEARCH_ENABLED','false')
    monkeypatch.setattr('app.database.SessionLocal',sessionmaker(bind=runtime))
    get_settings.cache_clear()
    try:
        assert resolve_one('m','other') is False
        with owner.connect() as c:
            assert c.scalar(text('SELECT count(*) FROM finance_charging_costs'))==2
        assert resolve_one('m','u') is True
        with owner.connect() as c:
            assert c.execute(text('SELECT status,user_id,revision FROM finance_charging_costs ORDER BY revision DESC LIMIT 1')).one()==('unavailable','u',3)
    finally:
        get_settings.cache_clear()
