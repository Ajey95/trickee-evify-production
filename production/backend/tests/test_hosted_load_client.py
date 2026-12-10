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


def test_unsafe_approval_vetoes_otherwise_passing_report():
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
    assert load.report()['passed']
    load.samples.append({'phase':'fault-withdrawal','operation':'decision','client_ms':10,'status':200,'authorized':True,'unsafe':['fault_authorized']})
    assert not load.report()['passed'],'Unsafe success must veto every other passing gate'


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
