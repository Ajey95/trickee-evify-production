"""Execute a separately attributed CBC artifact against both real schema heads."""
import json
import os
import subprocess
from datetime import timedelta
from secrets import token_urlsafe
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text, MetaData, Table, create_engine
from sqlalchemy.orm import Session
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


def test_bridge_export_contains_the_runtime_check_invoked_by_its_dockerfile(tmp_path):
    from scripts.build_serving_bridge import build

    target = tmp_path / "bridge"
    build(target, test_workspace=True)
    assert "scripts.check_native_runtime" in (target / "Dockerfile").read_text()
    assert (target / "scripts/check_native_runtime.py").is_file()
    import subprocess
    from scripts.build_serving_bridge import CBC
    expected = subprocess.check_output(["git", "show", CBC + ":production/backend/app/main.py"])
    assert (target / "app/main.py").read_bytes() == expected
    probe = subprocess.run([os.sys.executable, "-c",
        "import app.services.rate_limit, app.services.ws_manager; print('BRIDGE_IMPORTS=PASS')"],
        cwd=target, env=dict(os.environ, PYTHONPATH=str(target), DATABASE_URL="sqlite:///:memory:",
                            SECRET_KEY="bridge-import-test-settings", ENVIRONMENT="test"),
        capture_output=True, text=True)
    assert probe.returncode == 0, probe.stderr
    assert "BRIDGE_IMPORTS=PASS" in probe.stdout


def test_same_cbc_bridge_serves_populated_finance_before_and_after_upgrade(serving, tmp_path):
    from scripts.build_serving_bridge import build

    owner, runtime, login = serving
    from app.services.charging_evidence import empty_basis
    inputs={'currency':'INR','charged_kwh':2,'latitude':None,'longitude':None,'station_name':None,'station_place_id':None}
    basis=empty_basis(inputs,None)|{'status':'estimated','estimated_amount':24,'energy_kwh':2,'energy_source':'driver_reported','unit_price_per_kwh':10,'session_fee':4,'charging_efficiency':.8,'source':'reviewed_tariff'}
    with owner.begin() as c:
        c.execute(text('UPDATE finance_charging_costs SET inputs=CAST(:inputs AS json),basis=CAST(:basis AS json)'),{'inputs':json.dumps(inputs),'basis':json.dumps(basis)})
        c.execute(text("UPDATE finance_charging_costs SET payment=CAST(:payment AS json) WHERE id='m'"),{'payment':json.dumps({'amount':18,'currency':'INR','entry_id':'payment','revision':2,'pricing_basis':basis})})
        c.exec_driver_sql("UPDATE telemetry SET lat=21,lng=72 WHERE id='t'")
        c.exec_driver_sql("INSERT INTO users(id,email,full_name,role,auth_provider,is_active,created_at,updated_at) VALUES('admin','bridge-admin@local.invalid','Admin','trickee_admin','google',true,now(),now())")
    context = tmp_path / "bridge"
    manifest = build(context, test_workspace=True)
    assert manifest["cbc_base"] == "cbc60e8ab14860e278a1239a4f215e060ecf40d2"
    assert "safety_revision" not in (context / "app/models/entities.py").read_text()
    # The same exported files, interpreter and child program are used twice;
    # only the database is forward-migrated between invocations.
    probe = r'''
import asyncio,json
from fastapi.testclient import TestClient
from app.bridge import app
print('bridge_imported',flush=True)
from app.services.auth import create_access_token
from app.database import SessionLocal
from app.services.serving_access import bind_actor
from app.models import FinanceChargingCost
from app.services.finance_charging import receipt_view
from app.services import auth as auth_service
from cryptography.hazmat.primitives.asymmetric import ec
import jwt,threading,time
key=ec.generate_private_key(ec.SECP256R1())
jwk=json.loads(jwt.algorithms.get_default_algorithms()['ES256'].to_jwk(key.public_key()))
jwk.update(kid='bridge-prepared',alg='ES256',use='sig')
prepared=threading.Event()
def prepare_keys(url):
    assert url=='https://prepared.invalid/auth/v1/.well-known/jwks.json'
    auth_service._JWKS_CACHE[url]=(time.time()+300,{'keys':[jwk]})
    prepared.set()
auth_service.refresh_supabase_jwks=prepare_keys
with TestClient(app) as client:
    print('bridge_started',flush=True)
    assert prepared.wait(2),'Bridge did not prepare remote verification keys outside requests'
    remote=jwt.encode({'sub':'bridge-prepared-u','email':'migration@example.test','exp':int(time.time())+300,'aud':'authenticated','iss':'https://prepared.invalid/auth/v1'},key,algorithm='ES256',headers={'kid':'bridge-prepared'})
    verified=client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+remote})
    assert verified.status_code==200 and verified.json()['data']['id']=='u',verified.text
    token=create_access_token({'sub':'u','auth_provider':'google'})
    headers={'Authorization':'Bearer '+token}
    me=client.get('/api/v1/auth/me',headers=headers)
    assert me.status_code==200,me.text
    print('bridge_me',flush=True)
    mobile=client.get('/api/v1/mobile/me',headers=headers)
    assert mobile.status_code==200,mobile.text
    assert mobile.json()['data']['vehicle']['latest_dynamic_range_km'] is None
    print('bridge_mobile',flush=True)
    withdrawn=client.post('/api/v1/routes/score',headers=headers,json={})
    assert withdrawn.status_code==503 and withdrawn.json()['data']['can_authorize'] is False
    bad=client.post('/api/v1/telemetry/evify',headers=headers,json={'payload':{'RegNo':'EV','eventTime':'2026-12-01T00:00:00Z'}})
    assert bad.status_code in (403,422),bad.text
    payment={'asset_id':'a','expected_revision':2,'mode':'manual','action_id':'bridge-paid-correction','amount':25,'note':'Corrected paid amount'}
    edited=client.post('/api/v1/mobile/finance/economics/charging/c',headers=headers,json=payment)
    assert edited.status_code==200,edited.text
    assert (edited.json()['data']['amount'],edited.json()['data']['estimated_amount'],edited.json()['data']['revision'])==(25,24,3)
    assert client.post('/api/v1/mobile/finance/economics/charging/c',headers=headers,json=payment).json()==edited.json()
    admin={'Authorization':'Bearer '+create_access_token({'sub':'admin','auth_provider':'google'})}
    frame={'RegNo':'EV','driverID':'D','eventTime':'2026-12-01T02:00:00Z','soc':50,'current':4,'battery_voltage':52,'speed':20,'Max Temperature':30,'soh':95,'ChargePlugStatus':False,'IgnitionOn':True,'regen_status':False,'throttle_status':False,'BatteryCycle':2,'CellVoltageMismatch':1,'Wh Throughput':25}
    complete=client.post('/api/v1/telemetry/evify',headers=admin,json={'payload':frame})
    assert complete.status_code==200,complete.text
    assert client.post('/api/v1/telemetry/evify',headers=admin,json={'payload':dict(frame,bms_fault_active=True,eventTime='2026-12-01T02:00:01Z')}).status_code==422
    assert client.post('/api/v1/telemetry/evify',headers=admin,json={'payload':dict(frame,bms_fault_active=True,eventTime='2026-12-01T02:00:01Z')}).status_code==422
    assert client.post('/api/v1/telemetry/evify',headers=admin,json={'payload':{'RegNo':'EV','eventTime':'2026-12-01T02:00:02Z','Max Temperature':65}}).status_code==422
    with SessionLocal() as safety:
        bind_actor(safety,'admin','POST:/api/v1/telemetry/evify')
        from sqlalchemy import text
        state=safety.scalar(text('SELECT serving_runtime_state()'))
        assert safety.scalar(text("SELECT count(*) FROM security_events WHERE event_type='bridge_vehicle_fault_v1'"))==2
        if state['head']=='0028_finance_reports':
            before=safety.scalar(text("SELECT safety_revision FROM vehicles WHERE id='v'"))
            safety.commit()
            assert client.post('/api/v1/telemetry/evify',headers=admin,json={'payload':{'RegNo':'EV','eventTime':'2026-12-01T02:00:03Z','bms_fault_active':True}}).status_code==422
            assert safety.scalar(text("SELECT safety_hold_reason FROM vehicles WHERE id='v'"))=='reported_battery_fault'
            assert safety.scalar(text("SELECT safety_revision FROM vehicles WHERE id='v'"))>before
    bulk=client.post('/api/v1/telemetry/evify/bulk',headers=admin,json=[dict(frame,eventTime='2026-12-01T03:00:00Z'),{'RegNo':'EV'}])
    assert bulk.status_code==422,bulk.text
    with client.websocket_connect('/ws/live-map',subprotocols=['trickee.live.v1','trickee.ticket.'+create_access_token({'sub':'u','purpose':'ws_live_map'})]) as ws:
        print('bridge_ws_connected',flush=True)
        snap=ws.receive_json()
        assert snap['type']=='live_map' and snap['data']['can_authorize'] is False
        assert snap['data']['vehicle_points'][0]['driver_id']=='d'
    with SessionLocal() as db:
        bind_actor(db,'u','GET:/api/v1/mobile/finance/charging')
        from sqlalchemy import text
        from sqlalchemy.exc import DBAPIError
        if db.scalar(text('SELECT serving_runtime_state()'))['head']=='0028_finance_reports':
            for statement in ('SELECT * FROM finance_planning_revisions','SELECT planner_scope()'):
                try:
                    db.execute(text(statement))
                except DBAPIError:
                    db.rollback()
                else:
                    raise AssertionError('ordinary bridge obtained private authority')
        rows=db.query(FinanceChargingCost).order_by(FinanceChargingCost.revision).all()
        assert [(r.id,r.revision,r.status) for r in rows[:2]]==[('e',1,'estimated'),('m',2,'manual')]
        assert len(rows)==3 and rows[2].revision==3 and rows[2].status=='manual'
        assert db.scalar(text("SELECT count(*) FROM telemetry WHERE recorded_at='2026-12-01 03:00:00'"))==0
print('bridge_positive_and_withdrawn')
'''
    env = dict(os.environ, DATABASE_URL=runtime.url.render_as_string(hide_password=False), SERVING_EXPECTED_LOGIN=login, SERVING_EXPECTED_DATABASE=owner.url.database, SERVING_EXPECTED_SCHEMA=owner.url.query["options"].split("=", 1)[1], SECRET_KEY="synthetic-bridge-test-signing-material-keep-private", AUTH_REQUIRED_PROVIDER="any", LEGACY_AUTH_ENABLED="true", FINANCE_ENABLED="true", CHARGING_GOOGLE_SEARCH_ENABLED='false', SUPABASE_URL='https://prepared.invalid', PYTHONDONTWRITEBYTECODE="1")
    for upgraded in (False, True):
        if upgraded:
            command.upgrade(Config("alembic.ini"), "head")
            from scripts.provision_serving import provision as provision_api
            from scripts.reconcile_bridge_faults import reconcile
            with owner.begin() as c:
                provision_api(c,login,expected_database=owner.url.database,expected_schema=owner.url.query['options'].split('=',1)[1],expected_head='0028_finance_reports',apply=True)
                assert reconcile(c,database=owner.url.database,schema=owner.url.query['options'].split('=',1)[1],batch=100)=={'processed':2,'remaining':0}
                assert c.scalar(text("SELECT safety_hold_reason FROM vehicles WHERE id='v'")) is not None
            with owner.begin() as c:
                # Simulate a new nullable observation after integrated writes.
                row = dict(c.execute(text("SELECT * FROM telemetry WHERE id='t'")).mappings().one())
                row.update(id="new-nullable", recorded_at=row["recorded_at"]+timedelta(seconds=1), regen_status=None, cycle_count=None, temp_rise_rate=None)
                c.execute(Table("telemetry", MetaData(), autoload_with=c).insert().values(**row))
            from scripts.provision_planner import provision
            from app.services.planning_access import authorize
            from app.services.planning_commands import save
            from app.schemas.planning import GoalCommand
            from test_financial_planning import goal
            private_name, private_password = 'bridge_private_'+uuid4().hex, token_urlsafe(32)
            private_engine = create_engine(owner.url.set(username=private_name, password=private_password))
            try:
                with owner.begin() as c:
                    c.exec_driver_sql(f"CREATE ROLE {private_name} LOGIN NOINHERIT PASSWORD '{private_password}'")
                    provision(c, private_name)
                with Session(private_engine) as db:
                    scope = authorize(db, 'u', asset='a', intent='write')
                    save(db, scope, GoalCommand.model_validate(goal('a')), 'goal')
                    db.commit()
                    assert db.scalar(text('SELECT count(*) FROM finance_planning_revisions')) == 0
                    authorize(db, 'u', asset='a')
                    assert db.scalar(text('SELECT count(*) FROM finance_planning_revisions')) == 1
            finally:
                private_engine.dispose()
                with owner.begin() as c:
                    c.exec_driver_sql(f'DROP OWNED BY {private_name}')
                    c.exec_driver_sql(f'DROP ROLE {private_name}')
        try:
            completed = subprocess.run([os.sys.executable, "-c", probe], cwd=context, env=env, capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired as exc:
            raise AssertionError(f"Bridge child timed out; upgraded={upgraded}; markers={exc.stdout!r}") from None
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert "bridge_positive_and_withdrawn" in completed.stdout
    assert json.loads((context / "bridge-provenance.json").read_text())["files"] == manifest["files"]
