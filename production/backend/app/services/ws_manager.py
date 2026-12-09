from __future__ import annotations

import asyncio
import json
import logging
import os
from dataclasses import dataclass
from typing import Any

import anyio
from fastapi import WebSocket
from sqlalchemy import select, text

from app.database import SessionLocal
from app.models import Driver, User, Vehicle
from app.services.live_state import operational_vehicle_point, store_live_vehicle_point

logger = logging.getLogger(__name__)
LIVE_MAP_ROLES = ("trickee_admin", "fleet_operator", "driver")
REDIS_CHANNEL = "trickee:live-map:vehicle-point"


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
    """In-memory store of active WebSocket connections.

    Keyed by the WebSocket object; value is the authenticated connection scope.
    This is sufficient for a single-worker deployment.  For multi-worker
    setups add a Redis pub/sub broadcast layer in front of this manager.
    """

    def __init__(self) -> None:
        self._connections: dict[WebSocket, ConnectionScope] = {}
        self._lock = asyncio.Lock()
        self._instance_id = f"{os.getpid()}-{id(self)}"
        self._redis_listener_task: asyncio.Task | None = None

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
            current = await anyio.to_thread.run_sync(self._current_point_scopes, targets, point)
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
            from redis.asyncio import Redis
        except Exception as exc:
            logger.warning("Redis live-map broadcast disabled, package unavailable: %s", exc)
            return
        try:
            client = Redis.from_url(redis_url, decode_responses=True)
            await client.publish(
                REDIS_CHANNEL,
                json.dumps({"instance_id": self._instance_id, "point": point}, default=str),
            )
            await client.aclose()
        except Exception as exc:
            logger.warning("Redis live-map publish failed: %s", exc)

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
            self.publish_vehicle_point_from_thread(point, redis_url)
            return
        loop.create_task(self.publish_vehicle_point(point, redis_url))

    async def broadcast_operational_invalidation(self,event):
        from app.services.operational_invalidation import wire
        async with self._lock:
            targets=[(ws,scope) for ws,scope in self._connections.items() if self._can_receive(scope,event)]
        if not targets: return
        try: current=await anyio.to_thread.run_sync(self._current_point_scopes,targets,event)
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
            from redis.asyncio import Redis
            client=Redis.from_url(redis_url,decode_responses=True,socket_connect_timeout=.05,socket_timeout=.05)
            try: await client.publish(REDIS_CHANNEL,json.dumps({'instance_id':self._instance_id,'invalidation':event},default=str))
            finally: await client.aclose()
        except Exception: logger.warning('Operational invalidation transport unavailable')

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
        if not redis_url or self._redis_listener_task:
            return
        try:
            from redis.asyncio import Redis
        except Exception as exc:
            logger.warning("Redis live-map listener disabled, package unavailable: %s", exc)
            return

        async def _listen() -> None:
            client = Redis.from_url(redis_url, decode_responses=True)
            pubsub = client.pubsub()
            try:
                await pubsub.subscribe(REDIS_CHANNEL)
                logger.info("Redis live-map listener subscribed to %s", REDIS_CHANNEL)
                async for message in pubsub.listen():
                    if message.get("type") != "message":
                        continue
                    payload = json.loads(message.get("data") or "{}")
                    if payload.get("instance_id") == self._instance_id:
                        continue
                    point = payload.get("point")
                    if isinstance(point, dict):
                        await self.broadcast_vehicle_point(point)
                    invalidation=payload.get('invalidation')
                    if isinstance(invalidation,dict):
                        await self.broadcast_operational_invalidation(invalidation)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Redis live-map listener stopped: %s", exc)
            finally:
                await pubsub.close()
                await client.aclose()

        self._redis_listener_task = asyncio.create_task(_listen())

    @property
    def active_count(self) -> int:
        return len(self._connections)


manager = ConnectionManager()
