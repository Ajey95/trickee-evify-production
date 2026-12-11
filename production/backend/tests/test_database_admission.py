"""Bound HTTP work before sync dependencies can exhaust the shared DB pool."""
import asyncio
import json
import time

import anyio
from fastapi import Depends, FastAPI
import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

from app.services.database_admission import DatabaseAdmissionMiddleware


def test_http_burst_completes_with_a_smaller_real_pool_and_thread_budget():
    async def run():
        engine=create_engine('sqlite://',poolclass=QueuePool,pool_size=2,max_overflow=0,
                             pool_timeout=.05,connect_args={'check_same_thread':False})
        app=FastAPI()
        def database():
            with Session(engine) as db: yield db
        def actor(db=Depends(database)):
            db.execute(text('SELECT 1'))
            return True
        @app.get('/api/v1/work')
        def work(authorized=Depends(actor),db=Depends(database)):
            time.sleep(.003)
            return {'ok':db.scalar(text('SELECT 1'))==1}
        app.add_middleware(DatabaseAdmissionMiddleware,concurrency=2,max_waiting=32,wait_ms=1000)
        limiter=anyio.to_thread.current_default_thread_limiter();previous=limiter.total_tokens
        limiter.total_tokens=4
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://qa') as client:
                responses=await asyncio.gather(*(client.get('/api/v1/work') for _ in range(24)))
                assert all(r.status_code==200 and r.json()=={'ok':True} for r in responses)
        finally:
            limiter.total_tokens=previous;engine.dispose()
    asyncio.run(run())


def test_decision_http_timing_includes_waiting_for_a_database_slot(monkeypatch):
    from app.services.decision_latency import DecisionLatencyMiddleware
    clock=[0.0]
    monkeypatch.setattr('app.services.decision_latency.perf_counter',lambda:clock[0])
    async def run():
        entered=asyncio.Event();release=asyncio.Event();queued=asyncio.Event();calls=0;requests=0
        async def app(scope,receive,send):
            nonlocal calls
            calls+=1
            if calls==1:
                entered.set();await release.wait()
            body=b'{"success":true,"data":{"decision_authorized":false}}'
            await send({'type':'http.response.start','status':200,'headers':[(b'content-type',b'application/json')]})
            await send({'type':'http.response.body','body':body})
        bounded=DatabaseAdmissionMiddleware(app,concurrency=1,max_waiting=2,wait_ms=100)
        async def admission(scope,receive,send):
            nonlocal requests
            requests+=1
            if requests==2:queued.set()
            await bounded(scope,receive,send)
        transport=httpx.ASGITransport(DecisionLatencyMiddleware(admission))
        async with httpx.AsyncClient(transport=transport,base_url='http://qa') as client:
            first=asyncio.create_task(client.post('/api/v1/routes/score'));await entered.wait()
            second=asyncio.create_task(client.post('/api/v1/routes/score'))
            await queued.wait();clock[0]=.04;release.set()
            await first;response=await second
            assert response.status_code==200
            elapsed=float(response.headers['server-timing'].split('dur=')[1])
            assert elapsed==40
    asyncio.run(run())


def test_queue_is_bounded_cancelable_and_never_returns_authorization_on_overload():
    async def run():
        entered=asyncio.Event();release=asyncio.Event()
        async def app(scope,receive,send):
            entered.set();await release.wait()
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'{}'})
        middleware=DatabaseAdmissionMiddleware(app,concurrency=1,max_waiting=1,wait_ms=500)
        async def request():
            messages=[]
            async def receive(): return {'type':'http.request','body':b'','more_body':False}
            async def send(message): messages.append(message)
            await middleware({'type':'http','path':'/api/v1/work','method':'GET'},receive,send)
            return messages
        first=asyncio.create_task(request());await entered.wait()
        queued=asyncio.create_task(request());await asyncio.sleep(.01)
        rejected=await request()
        assert rejected[0]['status']==503
        assert json.loads(rejected[1]['body'])=={'success':False,'data':None,'error':'database_capacity_busy','message':'Service busy. Retry shortly.'}
        queued.cancel()
        try:await queued
        except asyncio.CancelledError:pass
        replacement=asyncio.create_task(request());await asyncio.sleep(.01)
        release.set()
        assert (await first)[0]['status']==200
        assert (await replacement)[0]['status']==200
        assert (await request())[0]['status']==200
    asyncio.run(run())
