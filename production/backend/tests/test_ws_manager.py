import asyncio

from app.services.ws_manager import ConnectionManager, ConnectionScope


def test_live_vehicle_point_scope_respects_role_and_selected_driver():
    manager = ConnectionManager()
    point = {"driver_id": "driver-1", "fleet_id": "fleet-1"}

    assert manager._can_receive(
        ConnectionScope(user_id="admin", role="trickee_admin", fleet_id=None, driver_id=None),
        point,
    )
    assert manager._can_receive(
        ConnectionScope(user_id="fleet-user", role="fleet_operator", fleet_id="fleet-1", driver_id=None),
        point,
    )
    assert not manager._can_receive(
        ConnectionScope(user_id="other-fleet", role="fleet_operator", fleet_id="fleet-2", driver_id=None),
        point,
    )
    assert manager._can_receive(
        ConnectionScope(user_id="driver-user", role="driver", fleet_id="fleet-1", driver_id="driver-1"),
        point,
    )
    assert not manager._can_receive(
        ConnectionScope(user_id="other-driver", role="driver", fleet_id="fleet-1", driver_id="driver-2"),
        point,
    )
    assert not manager._can_receive(
        ConnectionScope(
            user_id="filtered",
            role="trickee_admin",
            fleet_id=None,
            driver_id=None,
            selected_driver_id="driver-2",
        ),
        point,
    )


def test_live_vehicle_point_publish_is_scheduled_without_blocking():
    async def run_case():
        manager = ConnectionManager()
        calls = []

        async def fake_publish(point, redis_url=None):
            calls.append((point, redis_url))

        manager.publish_vehicle_point = fake_publish
        manager.schedule_vehicle_point_publish({"vehicle_id": "vehicle-1"}, "redis://example")
        await asyncio.sleep(0)

        assert calls == [({"vehicle_id": "vehicle-1"}, "redis://example")]

    asyncio.run(run_case())


def test_live_vehicle_point_publish_writes_live_state_before_broadcast(monkeypatch):
    async def run_case():
        manager = ConnectionManager()
        calls = []

        async def fake_store(point, redis_url=None):
            calls.append(("store", point, redis_url))

        async def fake_broadcast(point):
            calls.append(("broadcast", point, None))

        monkeypatch.setattr("app.services.ws_manager.store_live_vehicle_point", fake_store)
        manager.broadcast_vehicle_point = fake_broadcast

        await manager.publish_vehicle_point({"vehicle_id": "vehicle-1"}, "redis://example")

        assert calls == [
            ("store", {"vehicle_id": "vehicle-1"}, "redis://example"),
            ("broadcast", {"vehicle_id": "vehicle-1"}, None),
        ]

    asyncio.run(run_case())
def test_telemetry_worker_schedules_push_without_waiting_for_delivery():
    import asyncio
    import anyio
    from app.services.ws_manager import ConnectionManager
    async def run():
        manager=ConnectionManager();manager._connections[object()]=object()
        entered=asyncio.Event();release=asyncio.Event();finished=asyncio.Event()
        async def publish(*args):
            entered.set();await release.wait();finished.set()
        manager.publish_vehicle_point=publish
        worker=asyncio.create_task(anyio.to_thread.run_sync(lambda:manager.schedule_vehicle_point_publish({'vehicle_id':'test'})))
        try:
            await asyncio.wait_for(entered.wait(),1)
            await asyncio.wait_for(asyncio.shield(worker),.2)
        finally:
            release.set();await worker;await asyncio.wait_for(finished.wait(),1)
    asyncio.run(run())


def test_point_publication_is_bounded_recovers_overflow_and_drains():
    async def run():
        manager=ConnectionManager();entered=0;maximum=0
        release=asyncio.Event();closed=asyncio.Event();finished=[]
        class Socket:
            async def close(self,code):
                assert code==1013;closed.set()
        manager._connections[Socket()]=ConnectionScope('u','driver','f','d')
        async def publish(point,*args):
            nonlocal entered,maximum
            entered+=1;maximum=max(maximum,entered)
            try:await release.wait();finished.append(point['vehicle_id'])
            finally:entered-=1
        manager.publish_vehicle_point=publish
        for i in range(600):manager.schedule_vehicle_point_publish({'vehicle_id':str(i)},'redis://fixture')
        try:
            await asyncio.sleep(0)
            assert maximum<=32,'A bulk request must not create unbounded delivery work'
            await asyncio.wait_for(closed.wait(),.2)
            drain=asyncio.create_task(manager.drain_vehicle_points())
            await asyncio.sleep(0);assert not drain.done()
        finally:release.set()
        await drain
        assert len(finished)==544
        assert not manager._point_tasks and not manager._point_pending
    asyncio.run(run())


def test_background_scope_reads_leave_database_slots_for_http():
    import threading
    async def run():
        manager=ConnectionManager();release=threading.Event();lock=threading.Lock();active=0;maximum=0
        scope=ConnectionScope('u','driver','f','d')
        class Socket:
            async def send_json(self,*args):pass
        manager._connections[Socket()]=scope
        def read(*args):
            nonlocal active,maximum
            with lock:active+=1;maximum=max(maximum,active)
            try:release.wait(2);return {'u':('driver','f','d')}
            finally:
                with lock:active-=1
        manager._current_point_scopes=read
        tasks=[asyncio.create_task(manager.broadcast_vehicle_point({'driver_id':'d','fleet_id':'f'})) for _ in range(8)]
        try:
            await asyncio.sleep(.1)
            assert maximum<=2,'Background scope reads must not consume the HTTP and delivery-audit reserve'
        finally:release.set();await asyncio.gather(*tasks)
    asyncio.run(run())
