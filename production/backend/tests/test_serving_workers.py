from secrets import token_urlsafe
from uuid import uuid4
import json
import os
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


@pytest.mark.parametrize('kind',['charging','earnings'])
@pytest.mark.parametrize('head',['0018_finance_charging_costs','0026_programme_statement_clock','0027_road_authority'])
def test_worker_plan_is_read_only_pinned_and_cli_requires_explicit_apply(serving,kind,head):
    from alembic import command
    from alembic.config import Config
    from scripts.provision_serving_worker import provision_worker
    from test_serving_access import _acl_snapshot
    owner,_,_=serving
    schema=owner.url.query['options'].split('=',1)[1]
    target=dict(expected_database=owner.url.database,expected_schema=schema,expected_head=head)
    name='preview_'+uuid4().hex
    password=token_urlsafe(32)
    runtime=create_engine(owner.url.set(username=name,password=password))
    if head!='0018_finance_charging_costs':command.upgrade(Config('alembic.ini'),head)
    try:
        with owner.begin() as c:
            c.exec_driver_sql(f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD '{password}'")
            before=_acl_snapshot(c)
            plan=provision_worker(c,name,kind,**target)
            assert plan['apply'] is False and plan['head']==head and plan['kind']==kind
            telemetry=next((t for t in plan['objects'] if t['table']=='telemetry'),None)
            if kind=='charging':
                assert telemetry['select']==['battery_voltage','charge_plug','current','driver_id','recorded_at','vehicle_id']
            else:assert telemetry is None
            assert all(t['table'] not in {'users','alembic_version','programme_statement_runs'} for t in plan['objects'])
            assert any(p['operation']=='UPDATE' and p['check']=='false' for p in plan['policies'])
            assert _acl_snapshot(c)==before
            for bad in [dict(target,expected_database='wrong'),dict(target,expected_schema='wrong'),dict(target,expected_head='future')]:
                with pytest.raises(ValueError,match='database|schema|head'):
                    provision_worker(c,name,kind,apply=True,**bad)
                assert _acl_snapshot(c)==before
            c.exec_driver_sql("UPDATE alembic_version SET version_num='future_unreviewed'")
            future_before=_acl_snapshot(c)
            with pytest.raises(ValueError,match='head'):
                provision_worker(c,name,kind,apply=True,**dict(target,expected_head='future_unreviewed'))
            assert _acl_snapshot(c)==future_before
            c.execute(text('UPDATE alembic_version SET version_num=:head'),{'head':head})
        args=[sys.executable,'-m','scripts.provision_serving_worker','--login',name,'--kind',kind,'--database',owner.url.database,'--schema',schema,'--head',head]
        env=dict(os.environ,SERVING_DDL_DATABASE_URL=owner.url.render_as_string(hide_password=False))
        def run(extra=()):return subprocess.run(args+list(extra),env=env,capture_output=True,text=True,timeout=30)
        result=run();assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)==plan
        with owner.connect() as c:assert _acl_snapshot(c)==before
        result=run(['--head','future_unreviewed']);assert result.returncode!=0
        with owner.connect() as c:assert _acl_snapshot(c)==before
        result=run(['--apply']);assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)==dict(plan,apply=True)
        with owner.connect() as c:
            assert _acl_snapshot(c)!=before
            assert c.scalar(text("SELECT has_function_privilege(:r,to_regprocedure(:f),'EXECUTE')"),{'r':name,'f':'serving_'+kind+'_capability()'})
            assert not c.scalar(text("SELECT has_table_privilege(:r,'users','SELECT')"),{'r':name})
        with runtime.connect() as c:
            assert c.scalar(text('SELECT current_user'))==name
            assert c.scalar(text('SELECT serving_'+kind+'_capability()'))
            assert not c.scalar(text("SELECT has_table_privilege(current_user,'users','SELECT')"))
    finally:
        runtime.dispose()
        with owner.begin() as c:
            if c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':name}):
                c.exec_driver_sql(f'DROP OWNED BY {name}')
                c.exec_driver_sql(f'DROP ROLE {name}')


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
            provision_worker(c, name, "charging",expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0018_finance_charging_costs',apply=True)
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
            provision_worker(c,name,'earnings',expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0018_finance_charging_costs',apply=True)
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
        provision(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0028_finance_reports',apply=True)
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
