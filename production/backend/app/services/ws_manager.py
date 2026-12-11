from __future__ import annotations

import asyncio
import json
import logging
import os
from collections import deque
from dataclasses import dataclass
from typing import Any

import anyio
from fastapi import WebSocket
from sqlalchemy import select, text

from app.database import SessionLocal
from app.models import Driver, User, Vehicle
from app.services.redis_clients import async_client, shared_key
from app.services.live_state import operational_vehicle_point, store_live_vehicle_point

logger = logging.getLogger(__name__)
LIVE_MAP_ROLES = ("trickee_admin", "fleet_operator", "driver")



@dataclass(frozen=True)
class ConnectionScope:
    user_id: str
    role: str
    fleet_id: str | None
    driver_id: str | None
    selected_driver_id: str | None = None


    @classmethod
    def for_user(cls, user: User, selected_driver_id: str | None = None) -> ConnectionScope:
        return cls(user.id, user.role, user.fleet_id, user.driver_id, selected_driver_id)


class ConnectionManager:
    """Local sockets, shared Redis events, and fresh database scope checks."""

    def __init__(self) -> None:
        self._connections: dict[WebSocket, ConnectionScope] = {}
        self._lock = asyncio.Lock()
        self._instance_id = f"{os.getpid()}-{id(self)}"
        self._redis_listener_task: asyncio.Task | None = None
        self._redis_ready = asyncio.Event()
        self._point_tasks: set[asyncio.Task] = set()
        self._point_pending = deque()
        self._point_recovery_task: asyncio.Task | None = None
        self._point_stopping = False
        self._scope_read_limit = asyncio.Semaphore(2)

    async def run_scope_read(self, read, *args):
        # HTTP admission and delivery audits retain the remaining DB slots.
        async with self._scope_read_limit:
            return await anyio.to_thread.run_sync(read,*args)

    async def connect(self, ws: WebSocket, scope: ConnectionScope, *, subprotocol=None) -> None:
        if subprotocol:
            await ws.accept(subprotocol=subprotocol)
        else:
            await ws.accept()
        async with self._lock:
            self._connections[ws] = scope
        logger.info("WS connected: user=%s  total=%d", scope.user_id, len(self._connections))

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._connections.pop(ws, None)
        logger.info("WS disconnected  total=%d", len(self._connections))

    def _can_receive(self, scope: ConnectionScope, point: dict[str, Any]) -> bool:
        point_driver_id = point.get("driver_id")
        point_fleet_id = point.get("fleet_id")
        if scope.selected_driver_id and point_driver_id != scope.selected_driver_id:
            return False
        if scope.role == "trickee_admin":
            return True
        if scope.role == "fleet_operator":
            return bool(scope.fleet_id and point_fleet_id == scope.fleet_id)
        if scope.role == "driver":
            return bool(scope.driver_id and point_driver_id == scope.driver_id)
        return False

    @staticmethod
    def _current_point_scopes(targets, point):
        driver_in_fleet = (
            select(Driver.id).where(
                Driver.id == point.get("driver_id"),
                Driver.fleet_id == point.get("fleet_id"),
                Driver.deleted_at.is_(None),
            ).exists()
        )
        query = select(User.id, User.role, User.fleet_id, User.driver_id).where(
            User.id.in_({scope.user_id for _, scope in targets}),
            User.is_active.is_(True),
            User.deleted_at.is_(None),
            User.role.in_(LIVE_MAP_ROLES),
            driver_in_fleet,
        )
        if point.get("vehicle_id"):
            query = query.where(
                select(Vehicle.id).where(
                    Vehicle.id == point["vehicle_id"],
                    Vehicle.fleet_id == point.get("fleet_id"),
                    Vehicle.is_active.is_(True),
                    Vehicle.deleted_at.is_(None),
                ).exists()
            )
        with SessionLocal() as db:
            if db.get_bind().dialect.name == "postgresql":
                # One bounded event/candidate projection; never grant a general
                # directory read merely because push revalidation crosses users.
                rows = db.execute(text("SELECT * FROM serving_push_scopes(:ids,:driver,:fleet,:vehicle)"), {
                    "ids": sorted({scope.user_id for _, scope in targets}),
                    "driver": str(point.get("driver_id") or ""), "fleet": str(point.get("fleet_id") or ""), "vehicle": str(point.get("vehicle_id") or ""),
                })
                return {row.id: (row.role, row.fleet_id, row.driver_id) for row in rows}
            return {row.id: (row.role, row.fleet_id, row.driver_id) for row in db.execute(query)}

    async def broadcast_vehicle_point(self, point: dict[str, Any]) -> None:
        async with self._lock:
            targets = [
                (ws, scope)
                for ws, scope in self._connections.items()
                if self._can_receive(scope, point)
            ]

        if not targets:
            return

        # Scope can change while a connection remains open or a Redis event is queued.
        try:
            current = await self.run_scope_read(self._current_point_scopes, targets, point)
        except Exception:
            logger.warning("Live vehicle push skipped because access verification failed", exc_info=True)
            return
        payload = operational_vehicle_point(point)
        payload.pop("fleet_id", None)
        async def send_current_point(ws, scope):
            if current.get(scope.user_id) != (scope.role, scope.fleet_id, scope.driver_id):
                return
            try:
                await asyncio.wait_for(ws.send_json({"type": "vehicle_point", "data": payload}), timeout=1.0)
            except Exception as exc:
                logger.warning("WS push failed for user %s: %s", scope.user_id, type(exc).__name__)
                await self.disconnect(ws)

        await asyncio.gather(*(send_current_point(ws, scope) for ws, scope in targets))

    async def publish_vehicle_point(self, point: dict[str, Any], redis_url: str | None = None) -> None:
        point = operational_vehicle_point(point)
        await store_live_vehicle_point(point, redis_url)
        await self.broadcast_vehicle_point(point)
        if not redis_url:
            return
        try:
            await async_client(redis_url).publish(
                shared_key("live-map:vehicle-point"),
                json.dumps({"instance_id": self._instance_id, "point": point}, default=str),
            )
        except Exception:
            logger.warning("Redis live-map publish unavailable")

    def broadcast_vehicle_point_from_thread(self, point: dict[str, Any]) -> None:
        if not self.active_count:
            return
        try:
            anyio.from_thread.run(self.broadcast_vehicle_point, point)
        except RuntimeError as exc:
            logger.warning("Skipped live vehicle push outside ASGI worker thread: %s", exc)

    def publish_vehicle_point_from_thread(self, point: dict[str, Any], redis_url: str | None = None) -> None:
        if not self.active_count and not redis_url:
            return
        try:
            anyio.from_thread.run(self.publish_vehicle_point, point, redis_url)
        except RuntimeError as exc:
            logger.warning("Skipped live vehicle publish outside ASGI worker thread: %s", exc)

    def schedule_vehicle_point_publish(self, point: dict[str, Any], redis_url: str | None = None) -> None:
        """Publish live-map updates without blocking telemetry ingest responses."""
        if not self.active_count and not redis_url:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # Hand off to the ASGI loop; waiting for delivery holds the ingest worker and DB connection.
            try:
                anyio.from_thread.run_sync(self.schedule_vehicle_point_publish, point, redis_url)
            except RuntimeError as exc:
                logger.warning("Skipped live vehicle scheduling outside ASGI worker thread: %s", exc)
            return
        if self._point_stopping:
            return
        if len(self._point_pending)>=512:
            self._recover_point_connections()
            return
        self._point_pending.append((point,redis_url))
        self._start_point_tasks()

    def _recover_point_connections(self):
        # Telemetry remains durable; reconnect obtains a current scoped snapshot.
        if self._point_recovery_task and not self._point_recovery_task.done():return
        logger.warning('Live point delivery overloaded; clients must reconnect for a snapshot')
        async def recover():
            async with self._lock:targets=list(self._connections)
            async def close(ws):
                try:await asyncio.wait_for(ws.close(code=1013),1)
                except Exception:pass
                finally:await self.disconnect(ws)
            await asyncio.gather(*(close(ws) for ws in targets))
        self._point_recovery_task=asyncio.create_task(recover())

    def _start_point_tasks(self):
        while self._point_pending and len(self._point_tasks)<32:
            point,redis_url=self._point_pending.popleft()
            async def publish(point=point,redis_url=redis_url):
                try:
                    async with asyncio.timeout(2):await self.publish_vehicle_point(point,redis_url)
                except Exception:
                    logger.warning('Live point delivery failed; recovering from durable telemetry')
                    self._recover_point_connections()
            task=asyncio.create_task(publish())
            self._point_tasks.add(task)
            def finished(task):
                self._point_tasks.discard(task)
                self._start_point_tasks()
            task.add_done_callback(finished)

    async def drain_vehicle_points(self):
        self._point_stopping=True
        async def drain():
            while self._point_tasks:
                await asyncio.wait(tuple(self._point_tasks))
        try:await asyncio.wait_for(drain(),5)
        except TimeoutError:
            self._point_pending.clear()
            for task in tuple(self._point_tasks):task.cancel()
            await asyncio.gather(*tuple(self._point_tasks),return_exceptions=True)
            self._recover_point_connections()
        if self._point_recovery_task:await self._point_recovery_task

    async def broadcast_operational_invalidation(self,event):
        from app.services.operational_invalidation import wire
        async with self._lock:
            targets=[(ws,scope) for ws,scope in self._connections.items() if self._can_receive(scope,event)]
        if not targets: return
        try: current=await self.run_scope_read(self._current_point_scopes,targets,event)
        except Exception:
            logger.warning('Operational invalidation scope unavailable');return
        async def send(ws,scope):
            if current.get(scope.user_id)!=(scope.role,scope.fleet_id,scope.driver_id): return
            try: await asyncio.wait_for(ws.send_json({'type':'operational_invalidation','data':wire(event)}),timeout=1)
            except Exception: await self.disconnect(ws)
        await asyncio.gather(*(send(ws,scope) for ws,scope in targets))

    async def publish_operational_invalidation(self,event,redis_url=None):
        await self.broadcast_operational_invalidation(event)
        if not redis_url: return
        try:
            await async_client(redis_url).publish(shared_key("live-map:vehicle-point"), json.dumps(
                {"instance_id": self._instance_id, "invalidation": event}, default=str))
        except Exception:
            logger.warning("Operational invalidation transport unavailable")

    def schedule_operational_invalidation(self,event,redis_url=None):
        if not self.active_count and not redis_url: return
        try: loop=asyncio.get_running_loop()
        except RuntimeError:
            def enqueue():
                asyncio.get_running_loop().create_task(self.publish_operational_invalidation(event,redis_url))
            try: anyio.from_thread.run_sync(enqueue)
            except RuntimeError: logger.warning('Operational invalidation awaits durable replay')
            return
        loop.create_task(self.publish_operational_invalidation(event,redis_url))

    async def start_redis_listener(self, redis_url: str | None) -> None:
        self._point_stopping=False
        if self._redis_listener_task is None:self._scope_read_limit=asyncio.Semaphore(2)
        if not redis_url or self._redis_listener_task:
            return
        from redis.asyncio import Redis

        async def listen() -> None:
            backoff = .1
            while True:
                # Dedicated blocking subscription: never occupy the request pool.
                client = Redis.from_url(redis_url, decode_responses=True,
                                        socket_connect_timeout=1, health_check_interval=10)
                pubsub = client.pubsub()
                try:
                    channel = shared_key("live-map:vehicle-point")
                    await pubsub.subscribe(channel)
                    # Consume the server acknowledgement before advertising readiness.
                    async for message in pubsub.listen():
                        if message.get("type") == "subscribe":
                            self._redis_ready.set()
                            backoff = .1
                            continue
                        if message.get("type") != "message":
                            continue
                        payload = json.loads(message.get("data") or "{}")
                        if payload.get("instance_id") == self._instance_id:
                            continue
                        if isinstance(payload.get("point"), dict):
                            await self.broadcast_vehicle_point(payload["point"])
                        if isinstance(payload.get("invalidation"), dict):
                            await self.broadcast_operational_invalidation(payload["invalidation"])
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.warning("Redis live-map listener reconnecting")
                finally:
                    self._redis_ready.clear()
                    await pubsub.aclose()
                    await client.aclose()
                await asyncio.sleep(backoff)
                backoff = min(2, backoff * 2)

        self._redis_listener_task = asyncio.create_task(listen())

    async def wait_for_redis_ready(self, timeout=5) -> bool:
        try:
            await asyncio.wait_for(self._redis_ready.wait(), timeout)
            return True
        except TimeoutError:
            return False

    async def stop_redis_listener(self) -> None:
        task, self._redis_listener_task = self._redis_listener_task, None
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self._redis_ready.clear()

    @property
    def redis_ready(self) -> bool:
        return self._redis_ready.is_set()

    @property
    def active_count(self) -> int:
        return len(self._connections)


manager = ConnectionManager()
