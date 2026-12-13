"""Run only against an explicitly isolated, disposable PostgreSQL test database."""
import asyncio
import importlib.util
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

from app.database import Base
from app.models import EmailOtpChallenge, Fleet, RefreshSession, User
from app.services import email_otp
from app.services.auth import create_refresh_session

url=os.environ['TEST_OTP_DATABASE_URL']
parsed=make_url(url)
assert parsed.database=='otp_qa' and parsed.host in {'otp-pg','127.0.0.1','localhost'} and os.environ.get('ENVIRONMENT')=='test'
engine=create_engine(url,pool_pre_ping=True,connect_args={'connect_timeout':2})
for attempt in range(50):
    try:
        with engine.connect(): break
    except Exception:
        if attempt==49: raise
        time.sleep(.2)

Base.metadata.create_all(engine,tables=[t for t in Base.metadata.sorted_tables if not t.name.startswith('auth_email_otp_')])
path=Path('/app/alembic/versions/0020_email_otp.py')
spec=importlib.util.spec_from_file_location('otp_migration',path)
migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
with engine.begin() as connection:
    migration.op=Operations(MigrationContext.configure(connection));migration.upgrade()
sessions=sessionmaker(bind=engine,expire_on_commit=False)
with sessions.begin() as db:
    db.add(Fleet(id='isolated-fleet',name='Isolated QA',city='Fixture'));db.flush()
    for id in ['verify','resend']:
        db.add(User(id=id,email=id+'@example.com',full_name='Isolated fixture',role='fleet_operator',
                    fleet_id='isolated-fleet',auth_provider='google',google_sub='original-'+id,
                    access_mode='read_only',capabilities=[],is_active=True))
outbox=[]
async def send(email,code,challenge):
    outbox.append((email,code,challenge));return True
email_otp.send_code=send
def request(peer):return Request({'type':'http','method':'POST','path':'/isolated-qa','headers':[],'client':(peer,0)})
with sessions() as db:
    challenge=asyncio.run(email_otp.request_code(db,request('first'),'verify@example.com'))['challenge_id']
code=outbox[-1][1]
barrier=threading.Barrier(2)
def consume(_):
    with sessions() as db:
        barrier.wait(timeout=10)
        try:
            user=email_otp.verify_code(db,request('parallel-verify'),'verify@example.com',challenge,code)
            create_refresh_session(db,user,auth_provider='email_otp');return True
        except HTTPException as exc:
            assert exc.status_code==400;return False
with ThreadPoolExecutor(max_workers=2) as workers:winners=sum(workers.map(consume,range(2)))
assert winners==1
barrier=threading.Barrier(3)
def resend(_):
    with sessions() as db:
        barrier.wait(timeout=10)
        try:
            asyncio.run(email_otp.request_code(db,request('parallel-resend'),'resend@example.com'));return True
        except HTTPException as exc:
            assert exc.status_code==429;return False
with ThreadPoolExecutor(max_workers=3) as workers:resends=sum(workers.map(resend,range(3)))
assert resends==1
with sessions() as db:
    assert db.query(RefreshSession).count()==1 and db.query(EmailOtpChallenge).count()==2
    for user in db.query(User):
        assert user.access_mode=='read_only' and user.role=='fleet_operator'
        assert user.google_sub=='original-'+user.id
with engine.begin() as connection:
    migration.op=Operations(MigrationContext.configure(connection));migration.downgrade()
    assert not any(name.startswith('auth_email_otp_') for name in inspect(connection).get_table_names())
with sessions() as db:assert db.query(User).count()==2
engine.dispose()
print('OTP_POSTGRES_CHECK '+json.dumps({'single_use_winners':winners,'parallel_resend_winners':resends,
      'permissions_unchanged':True,'migration_roundtrip':True,'production_database_used':False}))
