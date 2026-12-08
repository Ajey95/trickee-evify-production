"""Prepared auth/WS transports and concurrent actor boundaries under real LOGINs."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect
from test_serving_access import serving as serving
from test_voice_pilot_postgres_migration import migration_db as migration_db


def test_credential_preparation_publishes_only_target_and_rolls_back_on_failure(serving, capsys):
    from scripts.prepare_serving_credentials import prepare
    owner, _, _ = serving
    name = 'prepared_'+uuid4().hex
    schema=owner.url.query['options'].split('=',1)[1]
    published=[]
    def store(value):
        url=make_url(value.decode())
        assert url.username == name and url.password and url.database == owner.url.database
        published.append(url.password)
        return 'projects/synthetic/secrets/api/versions/1'
    try:
        with owner.begin() as c:
            with pytest.raises(ValueError,match='Unexpected credential database'):
                prepare(c, owner.url, login=name, database='wrong',schema=schema,head='0018_finance_charging_costs',store_version=store)
            assert not published
            assert prepare(c,owner.url,login=name,database=owner.url.database,schema=schema,head='0018_finance_charging_costs',store_version=store).endswith('/versions/1')
            row=c.execute(text('SELECT rolcanlogin,rolinherit,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls FROM pg_roles WHERE rolname=:r'),{'r':name}).one()
            assert tuple(row)==(True,False,False,False,False,False)
        with pytest.raises(RuntimeError,match='publication unavailable'):
            with owner.begin() as c:
                prepare(c,owner.url,login=name+'_fail',database=owner.url.database,schema=schema,head='0018_finance_charging_costs',store_version=lambda _: (_ for _ in ()).throw(RuntimeError('publication unavailable')))
        with owner.connect() as c:
            assert not c.scalar(text('SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)'),{'r':name+'_fail'})
        captured=capsys.readouterr()
        assert published[0] not in captured.out+captured.err
    finally:
        with owner.begin() as c:
            c.exec_driver_sql(f'DROP ROLE IF EXISTS {name}')


def test_concurrent_fresh_sessions_never_transfer_actor(serving):
    from app.services.serving_access import bind_actor
    _, runtime, _=serving
    def read(actor):
        with Session(runtime) as db:
            bind_actor(db,actor,'GET:/api/v1/auth/me')
            before=db.execute(text('SELECT id FROM users')).scalars().all()
            db.commit()
            after=db.execute(text('SELECT id FROM users')).scalars().all()
            return before,after
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(read,['u','other']*5))
    assert results==[([x],[x]) for x in ['u','other']*5]


def test_main_ws_prefers_protocol_and_header_rejects_normal_bearer_and_controls_query(serving, monkeypatch):
    from app.routers import ws as websocket_routes
    from app.services.auth import create_access_token
    _,runtime,_=serving
    monkeypatch.setattr(websocket_routes,'SessionLocal',lambda:Session(runtime))
    monkeypatch.setattr(websocket_routes,'live_map_context',lambda db,user,driver_id: {'user_id':user.id})
    monkeypatch.setenv('WS_QUERY_TICKET_COMPAT_ENABLED','false')
    monkeypatch.setenv('WS_QUERY_LOG_EXCLUSION_VERIFIED','false')
    app=FastAPI();app.include_router(websocket_routes.router)
    ticket=create_access_token({'sub':'u','purpose':'ws_live_map'})
    normal=create_access_token({'sub':'u','auth_provider':'google'})
    with TestClient(app) as client:
        with client.websocket_connect('/ws/live-map',subprotocols=['trickee.live.v1','trickee.ticket.'+ticket]) as ws:
            assert ws.accepted_subprotocol=='trickee.live.v1'
            assert ws.receive_json()['data']['user_id']=='u'
        with client.websocket_connect('/ws/live-map',headers={'Authorization':'Bearer '+ticket}) as ws:
            assert ws.receive_json()['data']['user_id']=='u'
        for path,headers,protocols in [('/ws/live-map',{'Authorization':'Bearer '+normal},[]),('/ws/live-map?ticket='+ticket,{},[]),('/ws/live-map',{'Authorization':'Bearer '+ticket},['trickee.live.v1','trickee.ticket.'+ticket])]:
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect(path,headers=headers,subprotocols=protocols):
                    pytest.fail('Invalid/ambiguous credential accepted')
        monkeypatch.setenv('WS_QUERY_TICKET_COMPAT_ENABLED','true')
        monkeypatch.setenv('WS_QUERY_LOG_EXCLUSION_VERIFIED','true')
        with client.websocket_connect('/ws/live-map?ticket='+ticket) as ws:
            assert ws.receive_json()['data']['user_id']=='u'
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/ws/live-map?ticket='+ticket+'&ticket='+ticket):
                pytest.fail('Duplicate query credential accepted')


def test_verified_fixed_google_policy_and_existing_reviewer_remain_narrow(serving,monkeypatch):
    from app.database import get_db
    from app.config import get_settings
    from app.services.auth import create_access_token
    monkeypatch.setenv('SUPABASE_URL','')
    monkeypatch.setenv('AUTH_REQUIRED_PROVIDER','any')
    get_settings.cache_clear()
    from app.main import app
    owner,runtime,_=serving
    def database():
        with Session(runtime) as db: yield db
    app.dependency_overrides[get_db]=database
    claims={'sub':'readonly-fixed','email':'jshah862@gmail.com','email_verified':True}
    monkeypatch.setattr('app.routers.auth.verify_google_id_token',lambda _:dict(claims))
    try:
        with TestClient(app) as client:
            fixed=client.post('/api/v1/auth/google-login',json={'id_token':'synthetic-verified'})
            assert fixed.status_code==200,fixed.text
            user=fixed.json()['data']['user']
            assert user['role']=='trickee_admin' and user['access_mode']=='read_only' and user['capabilities']==['mock_sos']
            token=fixed.json()['data']['access_token']
            assert client.post('/api/v1/admin/users',headers={'Authorization':'Bearer '+token},json={}).status_code in (403,405)
            claims.update(sub='full-fixed',email='ajaybhargavajaswanthreddy@trickee.co.in')
            full=client.post('/api/v1/auth/google-login',json={'id_token':'synthetic-verified'})
            assert full.status_code==200,full.text
            assert full.json()['data']['user']['access_mode']=='full'
            assert full.json()['data']['user']['capabilities']==[]
            claims.update(sub='normal-reviewer',email='migration@example.test')
            existing=client.post('/api/v1/auth/google-login',json={'id_token':'synthetic-verified'})
            assert existing.status_code==200,existing.text
            claims.update(sub='unknown-reviewer',email='unknown-reviewer@example.com')
            assert client.post('/api/v1/auth/google-login',json={'id_token':'synthetic-verified'}).status_code==403
            with owner.begin() as c:
                c.execute(text('UPDATE users SET is_active=false WHERE id=:id'),{'id':user['id']})
            claims.update(sub='readonly-fixed',email='jshah862@gmail.com')
            assert client.post('/api/v1/auth/google-login',json={'id_token':'synthetic-verified'}).status_code==403
            assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+create_access_token({'sub':user['id'],'auth_provider':'google'})}).status_code==401
        with owner.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM users WHERE email='unknown-reviewer@example.com'"))==0
    finally:
        app.dependency_overrides.clear();get_settings.cache_clear()


@pytest.mark.parametrize('case',['duplicate_header','duplicate_query','split_protocol'])
def test_ws_transport_handles_header_multiplicity_without_credential_ambiguity(case,monkeypatch):
    from starlette.websockets import WebSocket
    from app.routers.ws import _transport_ticket
    monkeypatch.setenv('WS_QUERY_TICKET_COMPAT_ENABLED','true')
    monkeypatch.setenv('WS_QUERY_LOG_EXCLUSION_VERIFIED','true')
    headers=[(b'authorization',b'Bearer one'),(b'authorization',b'Bearer two')] if case=='duplicate_header' else [(b'sec-websocket-protocol',b'trickee.live.v1'),(b'sec-websocket-protocol',b'trickee.ticket.one')] if case=='split_protocol' else []
    query=b'ticket=one&ticket=two' if case=='duplicate_query' else b''
    async def receive(): raise AssertionError('Parser read a frame')
    async def send(message): raise AssertionError('Parser sent a frame')
    socket=WebSocket({'type':'websocket','path':'/ws/live-map','headers':headers,'query_string':query},receive,send)
    assert _transport_ticket(socket,'two' if query else None)==(('one','trickee.live.v1') if case=='split_protocol' else (None,None))
