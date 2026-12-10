"""Cross-process limits and transport: real Redis, never production credentials."""
import asyncio
import os

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.config import Settings, get_settings
from app.services import rate_limit


def isolated_redis_url():
    from urllib.parse import urlsplit
    url = os.getenv("VOICE_TEST_REDIS_URL")
    if not url:
        pytest.skip("Explicit isolated Redis required")
    parsed = urlsplit(url)
    assert parsed.hostname == "127.0.0.1" and parsed.port == 56389, "Only the owned local Redis fixture is allowed"
    return url


@pytest.mark.parametrize("workers",[2,8])
def test_multiple_workers_require_shared_state(workers):
    with pytest.raises(ValueError, match="shared Redis"):
        Settings(_env_file=None, serving_worker_count=workers, redis_url=None)
    with pytest.raises(ValueError, match="shared Redis"):
        Settings(_env_file=None, serving_worker_count=workers, redis_url="redis://localhost", live_state_redis_enabled=False)


@pytest.mark.parametrize("workers",[2,8])
def test_production_shared_state_rejects_unverified_tls_without_echoing_credentials(workers):
    url="rediss://:PRIVATE_TEST_VALUE@127.0.0.1:6378/0?ssl_cert_reqs=none"
    with pytest.raises(ValueError) as failure:
        Settings(_env_file=None, serving_worker_count=workers, redis_url=url, environment="production",
                 live_state_redis_enabled=True, database_url="postgresql://localhost/test",
                 secret_key="independent-test-settings")
    assert "hostname verification" in str(failure.value)
    assert "PRIVATE_TEST_VALUE" not in str(failure.value)


@pytest.mark.parametrize("workers",[2,8])
def test_launcher_rejects_unshared_workers_before_starting_children(workers):
    import subprocess
    import sys
    from pathlib import Path
    env = dict(os.environ, REDIS_URL="", SERVING_WORKER_COUNT="1")
    result = subprocess.run([sys.executable, "-m", "scripts.serve", "--workers", str(workers)],
                            cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "shared Redis" in result.stderr
    assert "Started parent process" not in result.stderr


def test_shared_limiter_outage_does_not_multiply_memory_quotas(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "serving_worker_count", 4, raising=False)
    monkeypatch.setattr(settings, "redis_url", "redis://unavailable.invalid")
    async def unavailable(*args):
        return None
    monkeypatch.setattr(rate_limit, "_redis_increment", unavailable)
    request = Request({"type": "http", "headers": [], "client": ("test", 1)})
    with pytest.raises(HTTPException) as failure:
        asyncio.run(rate_limit.check_rate_limit(request=request, namespace="shared-outage", limit=10))
    assert failure.value.status_code == 503


def test_real_redis_atomic_rolling_budget_and_expiry():
    url = isolated_redis_url()
    async def exercise():
        from redis.asyncio import Redis
        from app.services.redis_clients import close_async_clients, warm_async_pool, warm_sync_pool, sync_client
        from uuid import uuid4
        key = "voice-qualification:" + uuid4().hex
        client = Redis.from_url(url)
        try:
            await warm_async_pool(url, 32)
            await asyncio.to_thread(warm_sync_pool, url, 16)
            counts = await asyncio.gather(*(rate_limit._redis_increment(key, 1, url, 5) for _ in range(25)))
            assert sorted(counts) == [1, 2, 3, 4, 5] + [6] * 20
            # A busy caller cannot keep a fixed counter alive indefinitely.
            for _ in range(6):
                await asyncio.sleep(.21)
                count = await rate_limit._redis_increment(key, 1, url, 5)
            assert count <= 5
            assert await client.zcard(key) <= 5
        finally:
            await client.delete(key)
            await client.aclose()
            await close_async_clients()
            sync_client(url).close()
    asyncio.run(exercise())


def test_startup_warms_a_reconnect_burst_without_new_handshakes(monkeypatch):
    from types import SimpleNamespace
    from app import main
    from app.services.redis_clients import async_client,close_async_clients,sync_client
    from unittest.mock import AsyncMock
    url=isolated_redis_url()
    monkeypatch.setattr(main,'settings',SimpleNamespace(serving_worker_count=2,redis_url=url,database_request_concurrency=8))
    monkeypatch.setattr('app.services.serving_access.verify_runtime',lambda:None)
    monkeypatch.setattr('app.services.road_release.configure_serving',lambda:None)
    monkeypatch.setattr('app.services.decision_runtime.prepare_memory',lambda:None)
    monkeypatch.setattr(main.app,'openapi',lambda:None)
    monkeypatch.setattr(main.manager,'start_redis_listener',AsyncMock())
    monkeypatch.setattr(main.manager,'wait_for_redis_ready',AsyncMock(return_value=True))
    monkeypatch.setattr('app.services.auth.start_identity_refresh',lambda *args:None)
    async def exercise():
        try:
            await main.startup_live_broadcast()
            pool=async_client(url).connection_pool
            def cold_connection():raise AssertionError('A supported burst required a cold handshake')
            monkeypatch.setattr(pool,'make_connection',cold_connection)
            from uuid import uuid4
            counts=await asyncio.gather(*(rate_limit._redis_increment('voice-qualification:'+uuid4().hex,1,url,1) for _ in range(25)))
            assert counts==[1]*25,'Warm startup must serve the entire burst without cold connections'
        finally:await close_async_clients();sync_client(url).close()
    asyncio.run(exercise())


def test_cross_manager_fault_delivery_rechecks_current_scope(monkeypatch):
    url = isolated_redis_url()
    from app.services.ws_manager import ConnectionManager, ConnectionScope
    from app.services.redis_clients import close_async_clients
    monkeypatch.setattr(get_settings(), "redis_namespace", "voice-qualification")
    async def exercise():
        sender, receiver = ConnectionManager(), ConnectionManager()
        received = []
        class Socket:
            async def accept(self): pass
            async def send_json(self, data): received.append(data)
        socket = Socket()
        scope = ConnectionScope("actor", "driver", "fleet", "driver")
        current = {"actor": ("driver", "fleet", "driver")}
        monkeypatch.setattr(receiver, "_current_point_scopes", lambda *args: current)
        await receiver.connect(socket, scope)
        await receiver.start_redis_listener(url)
        assert await receiver.wait_for_redis_ready(2)
        event = {"driver_id": "driver", "fleet_id": "fleet", "vehicle_id": "vehicle", "reason": "telemetry_fault", "revision": 1}
        try:
            from app.services.redis_clients import async_client
            # An unrelated namespace cannot feed this subscriber.
            import json
            await async_client(url).publish("unrelated:live-map:vehicle-point", json.dumps({"invalidation": event}))
            await asyncio.sleep(.05)
            assert not received
            await sender.publish_operational_invalidation(event, url)
            for _ in range(50):
                if received: break
                await asyncio.sleep(.01)
            assert len(received) == 1
            assert received[0]["type"] == "operational_invalidation"
            # Disconnect Redis's server-side subscription and require recovery.
            await async_client(url).execute_command("CLIENT", "KILL", "TYPE", "pubsub")
            await asyncio.sleep(.2)
            await sender.publish_operational_invalidation(dict(event, revision=2), url)
            for _ in range(50):
                if len(received) == 2: break
                await asyncio.sleep(.01)
            assert len(received) == 2
            current.clear()  # Assignment revoked while socket remains open.
            await sender.publish_operational_invalidation(dict(event, revision=3), url)
            await asyncio.sleep(.1)
            assert len(received) == 2
        finally:
            await receiver.stop_redis_listener()
            await close_async_clients()
    asyncio.run(exercise())
