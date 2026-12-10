"""Load setup must respect the same persisted-assignment contract as a phone."""
import asyncio,importlib.util
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import pytest


def test_position_waits_for_first_telemetry_assignment():
    path=Path(__file__).resolve().parents[3]/"docs/qualification/2026-12-10/hosted-realtime-load.py"
    spec=importlib.util.spec_from_file_location("hosted_load_client",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    async def run():
        load=module.Load.__new__(module.Load)
        load.phase="warmup";load.ticks=defaultdict(lambda:31);load.coords={0:(21.18,72.83)}
        load.fault_ack={};load.telemetry_acks={};load.assigned=set();load.pending={};load.fix_sequences=defaultdict(int)
        load.run="test";load.operator="operator";load.tokens={0:"driver"}
        entered=asyncio.Event();persist=asyncio.Event();position=asyncio.Event()
        async def request(operation,*args,**kwargs):
            if operation=="telemetry":
                entered.set();await persist.wait()
            if operation=="position":position.set()
            return {},200
        load.request=request
        task=asyncio.create_task(load.capture({"index":0,"driver_id":"d","driver_code":"DEMO-DRV-000","vehicle_id":"v"},0,datetime.now(timezone.utc),0))
        await entered.wait();await asyncio.sleep(0)
        try:assert not position.is_set(),"Phone GPS raced the initial persisted assignment"
        finally:persist.set();await task
        assert position.is_set()
        position.clear();entered.clear();persist.clear()
        task=asyncio.create_task(load.capture({"index":0,"driver_id":"d","driver_code":"DEMO-DRV-000","vehicle_id":"v"},0,datetime.now(timezone.utc),1))
        await entered.wait()
        try:
            await asyncio.wait_for(position.wait(),.1)
        finally:persist.set();await task
    asyncio.run(run())


def _passing_report_load():
    from collections import Counter
    path=Path(__file__).resolve().parents[3]/"docs/qualification/2026-12-10/hosted-realtime-load.py"
    spec=importlib.util.spec_from_file_location("hosted_load_report",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    load=module.Load.__new__(module.Load)
    load.samples=[{'phase':p,'operation':op,'client_ms':10,'status':200,'authorized':True,'profile':'scooter','unsafe':[]} for p in ['nominal','reconnect'] for op in ['decision','status','telemetry'] for _ in range(10)]
    load.events=[{'phase':p,'kind':'position','capture_to_client_ms':10} for p in ['nominal','reconnect']]+[{'phase':'fault-withdrawal','kind':'fault','capture_to_client_ms':10}]
    load.pending={};load.traces={'scooter':{}};load.native_ready=list(range(100));load.fault_notified=set(range(10));load.cancelled={10}
    load.subscription_counts={'nominal':100,'reconnect':100};load.errors=[];load.missed=Counter();load.offer=Counter();load.ticket_renewals=Counter()
    load.run='test';load.profile='qualification_100';load.vehicle_count=100;load.preparations={};load.phase_windows={};load.base='synthetic'
    return load


def test_unsafe_approval_vetoes_otherwise_passing_report():
    load=_passing_report_load()
    assert load.report()['passed']
    load.errors.append({'operation':'login','status':503})
    assert not load.report()['passed'],'A recovered setup failure must still fail qualification'
    load.errors.clear()
    load.samples.append({'phase':'fault-withdrawal','operation':'decision','client_ms':10,'status':200,'authorized':True,'unsafe':['fault_authorized']})
    assert not load.report()['passed'],'Unsafe success must veto every other passing gate'


def test_cancelled_run_cannot_pass_with_otherwise_passing_samples(monkeypatch):
    from types import SimpleNamespace
    load=_passing_report_load()
    assert load.report()['passed']
    async def cancelled():raise asyncio.CancelledError()
    async def noop(*args,**kwargs):pass
    load.execute=cancelled;load.state=noop;load.publisher=None;load.inflight=set();load.connections={};load.clients={}
    load.client=SimpleNamespace(aclose=noop)
    load.bucket=SimpleNamespace(blob=lambda name:SimpleNamespace(upload_from_string=lambda *args,**kwargs:None))
    monkeypatch.setattr(asyncio,'sleep',noop)
    assert asyncio.run(load.run_all()) is False,'Cancellation must veto previously collected passing samples'
    assert any(e.get('operation')=='terminal' and e.get('error_class')=='CancelledError' for e in load.errors)


def test_control_renewal_does_not_occupy_operational_http_pool():
    import httpx
    path=Path(__file__).resolve().parents[3]/"docs/qualification/2026-12-10/hosted-realtime-load.py"
    spec=importlib.util.spec_from_file_location("hosted_load_client",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    async def run():
        load=module.Load.__new__(module.Load)
        load.base="https://synthetic.invalid";load.phase="nominal";load.phase_windows={};load.samples=[];load.errors=[]
        entered=asyncio.Event();release=asyncio.Event()
        class Client:
            def __init__(self,blocked=False):self.blocked=blocked
            async def request(self,*args,**kwargs):
                if self.blocked:entered.set();await release.wait()
                return httpx.Response(200,json={"success":True,"data":{}})
        load.client=Client(True);load.clients={"telemetry":Client()}
        control=asyncio.create_task(load.request("ws-ticket","GET","/auth/ws-ticket"))
        await entered.wait()
        try:
            _,status=await asyncio.wait_for(load.request("telemetry","POST","/telemetry/evify"),.1)
            assert status==200
        finally:release.set();await control
    asyncio.run(run())


@pytest.mark.parametrize('statuses,success',[( [503,200],True),([0,200],True),([503,503,503],False),([401,200],False)])
def test_login_recovery_is_bounded_and_keeps_every_failure(monkeypatch,statuses,success):
    import httpx
    path=Path(__file__).resolve().parents[3]/'docs/qualification/2026-12-10/hosted-realtime-load.py'
    spec=importlib.util.spec_from_file_location('hosted_login_recovery',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    monkeypatch.setenv('QA_LOAD_PASSWORD','synthetic-only')
    async def run():
        load=module.Load.__new__(module.Load)
        load.base='https://synthetic.invalid';load.phase='startup';load.phase_windows={};load.samples=[];load.errors=[];load.clients={}
        calls=[]
        class Client:
            async def request(self,*args,**kwargs):
                code=statuses[len(calls)];calls.append(code)
                if code==0:raise httpx.ReadError('synthetic transport loss')
                return httpx.Response(code,json={'data':{'access_token':'test-token'} if code==200 else None,'detail':'Shared request budget temporarily unavailable.'})
        load.client=Client()
        if success:assert await load.login('test@synthetic.invalid')=='test-token'
        else:
            with pytest.raises(AssertionError,match='normal_login_failed'):await load.login('test@synthetic.invalid')
        assert len(load.errors)==sum(code!=200 for code in calls)
        assert calls==statuses if statuses[0]!=401 else calls==[401]
        if statuses[0]==503:assert load.errors[0]['reason_code']=='shared_request_budget_unavailable'
    asyncio.run(run())


def test_all_reconnects_reuse_one_verified_tls_context(monkeypatch):
    import json,ssl
    from types import SimpleNamespace
    path=Path(__file__).resolve().parents[3]/'docs/qualification/2026-12-10/hosted-realtime-load.py'
    spec=importlib.util.spec_from_file_location('hosted_tls_reuse',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    manifest={'synthetic_only':True,'database':'ev_supervisor_demo','vehicles':[{'index':i} for i in range(100)]}
    bucket=SimpleNamespace(blob=lambda name:SimpleNamespace(download_as_bytes=lambda:json.dumps(manifest if name.endswith('manifest.json') else {}).encode()))
    monkeypatch.setattr(module.storage,'Client',lambda:SimpleNamespace(bucket=lambda name:bucket))
    monkeypatch.setenv('QA_API_URL','https://trickee-load-1210-api-synthetic.run.app')
    monkeypatch.setenv('QA_VEHICLE_COUNT','100')
    http_options=[]
    monkeypatch.setattr(module.httpx,'AsyncClient',lambda **kwargs:http_options.append(kwargs) or SimpleNamespace())
    async def run():
        load=module.Load();contexts=[]
        async def connect(*args,**kwargs):
            contexts.append(kwargs.get('ssl'))
            return SimpleNamespace(subprotocol='trickee.live.v1')
        monkeypatch.setattr(module.websockets,'connect',connect)
        async def request(*args,**kwargs):return {'ticket':'synthetic'},200
        async def receive(*args):pass
        load.request=request;load.receive=receive;load.tokens={i:'synthetic' for i in range(100)}
        await asyncio.gather(*(load.connect({'index':i}) for i in range(100)))
        await asyncio.gather(*load.receivers.values())
        assert len(contexts)==100 and isinstance(contexts[0],ssl.SSLContext)
        assert len({id(context) for context in contexts})==1,'Trust-store setup must not block the load loop once per reconnect'
        assert contexts[0].verify_mode==ssl.CERT_REQUIRED and contexts[0].check_hostname
        assert all(options.get('verify') is contexts[0] for options in http_options)
    asyncio.run(run())
