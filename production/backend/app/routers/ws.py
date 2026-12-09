from __future__ import annotations

import asyncio
import logging
import os

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.database import SessionLocal
from app.models import User
from app.services.auth import decode_local_token
from app.services.live_intelligence import live_map_context
from app.services.ws_manager import LIVE_MAP_ROLES, ConnectionScope, manager
from app.services.serving_access import bind_actor

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

_PUSH_INTERVAL_SECONDS = 5
WS_PROTOCOL = "trickee.live.v1"
WS_TICKET_PREFIX = "trickee.ticket."


def _transport_ticket(ws, query):
    protocols = [p.strip() for value in ws.headers.getlist("sec-websocket-protocol") for p in value.split(",") if p.strip()]
    authorizations = ws.headers.getlist("authorization")
    query_values = ws.query_params.getlist("ticket")
    if len(authorizations)>1 or len(query_values)>1 or len(protocols)!=len(set(protocols)) or len(protocols)>2:
        return None, None
    if any(p!=WS_PROTOCOL and not p.startswith(WS_TICKET_PREFIX) for p in protocols):
        return None, None
    offered = [p[len(WS_TICKET_PREFIX):] for p in protocols if p.startswith(WS_TICKET_PREFIX)]
    authorization = authorizations[0] if authorizations else ""
    header = authorization[7:] if authorization.startswith("Bearer ") else None
    if (authorization and not header) or (query_values and not query):
        return None, None
    if query and not (os.getenv("WS_QUERY_TICKET_COMPAT_ENABLED", "false").lower() == "true" and os.getenv("WS_QUERY_LOG_EXCLUSION_VERIFIED", "false").lower() == "true"):
        return None, None
    choices = offered + ([header] if header else []) + ([query] if query else [])
    if len(choices) != 1 or len(choices[0]) > 8192 or (offered and WS_PROTOCOL not in protocols):
        return None, None
    return choices[0], WS_PROTOCOL if offered else None


def _get_user_from_ticket(ticket: str) -> User | None:
    """Decode a short-lived WS ticket and return the matching User.

    Returns *None* on any auth failure so callers can close with code 4001.
    This is the WS-safe equivalent of ``get_current_user`` (which uses the
    Authorization header and cannot be used during a WebSocket handshake).
    """
    payload = decode_local_token(ticket, get_settings(), purpose="ws_live_map")
    if payload is None:
        return None
    with SessionLocal() as db:
        bind_actor(db, str(payload["sub"]), "GET:ws-ticket")
        user = db.get(User, payload["sub"])
        return user if _active_live_user(user) else None


def _active_live_user(user: User | None) -> bool:
    return bool(user and user.is_active and user.deleted_at is None and user.role in LIVE_MAP_ROLES)


def _live_snapshot(scope: ConnectionScope) -> dict | None:
    with SessionLocal() as db:
        bind_actor(db, scope.user_id, "GET:ws-snapshot", scope.selected_driver_id or "")
        user = db.get(User, scope.user_id)
        if not _active_live_user(user) or ConnectionScope.for_user(user, scope.selected_driver_id) != scope:
            return None
        data=live_map_context(db, user, driver_id=scope.selected_driver_id)
        from app.services.operational_invalidation import current,wire
        events=current(db,user=user)
        data['operational_invalidations']=[wire(e) for e in events if not scope.selected_driver_id or e.get('driver_id')==scope.selected_driver_id]
        return data


@router.websocket("/ws/live-map")
async def ws_live_map(ws: WebSocket, ticket: str | None = Query(default=None), driver_id: str | None = Query(default=None)):
    """Push live-map snapshots to the connected client every 5 seconds.

    Authentication is via a short-lived WS ticket from
    ``GET /api/v1/auth/ws-ticket``. Do not pass the normal dashboard JWT in
    this URL because query strings can appear in access logs.

    The server pushes a JSON envelope::

        {"type": "live_map", "data": { ...same shape as GET /intelligence/live-map... }}

    The client may send any text frame to keep the connection alive; such
    messages are silently ignored.
    """
    ticket, protocol = _transport_ticket(ws, ticket)
    user = await run_in_threadpool(_get_user_from_ticket, ticket) if ticket else None
    if user is None:
        await ws.close(code=4001)
        return

    scope = ConnectionScope.for_user(user, driver_id)
    await manager.connect(ws, scope, subprotocol=protocol)
    try:
        while True:
            if decode_local_token(ticket, get_settings(), purpose="ws_live_map") is None:
                await ws.close(code=4001)
                return
            data = await run_in_threadpool(_live_snapshot, scope)
            if data is None:
                await ws.close(code=4001)
                return
            await asyncio.wait_for(ws.send_json({"type": "live_map", "data": data}), timeout=1.0)
            # Drain client heartbeats so transport backpressure cannot hide a close frame.
            # The fixed deadline also keeps chatty clients from postponing the next snapshot.
            try:
                async with asyncio.timeout(_PUSH_INTERVAL_SECONDS):
                    while True:
                        if (await ws.receive())["type"] == "websocket.disconnect":
                            return
            except TimeoutError:
                continue
    except HTTPException as exc:
        if exc.status_code in (403, 404):
            await ws.close(code=4003)
        else:
            raise
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("WS error for user %s: %s", user.id, exc)
    finally:
        await manager.disconnect(ws)
