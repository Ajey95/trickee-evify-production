from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models import User
from app.services.live_intelligence import live_map_context
from app.services.ws_manager import LIVE_MAP_ROLES, ConnectionScope, manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

_PUSH_INTERVAL_SECONDS = 5


def _get_user_from_ticket(ticket: str) -> User | None:
    """Decode a short-lived WS ticket and return the matching User.

    Returns *None* on any auth failure so callers can close with code 4001.
    This is the WS-safe equivalent of ``get_current_user`` (which uses the
    Authorization header and cannot be used during a WebSocket handshake).
    """
    settings = get_settings()
    db: Session = SessionLocal()
    try:
        payload = jwt.decode(ticket, settings.secret_key, algorithms=[settings.algorithm])
        user_id = payload.get("sub")
        if not user_id or payload.get("purpose") != "ws_live_map":
            return None
        user = db.get(User, user_id)
        if not _active_live_user(user):
            return None
        return user
    except JWTError:
        return None
    finally:
        db.close()


def _active_live_user(user: User | None) -> bool:
    return bool(user and user.is_active and user.deleted_at is None and user.role in LIVE_MAP_ROLES)


def _live_snapshot(scope: ConnectionScope) -> dict | None:
    with SessionLocal() as db:
        user = db.get(User, scope.user_id)
        if not _active_live_user(user) or ConnectionScope.for_user(user, scope.selected_driver_id) != scope:
            return None
        return live_map_context(db, user, driver_id=scope.selected_driver_id)


@router.websocket("/ws/live-map")
async def ws_live_map(ws: WebSocket, ticket: str = Query(...), driver_id: str | None = Query(default=None)):
    """Push live-map snapshots to the connected client every 5 seconds.

    Authentication is via a short-lived WS ticket from
    ``GET /api/v1/auth/ws-ticket``. Do not pass the normal dashboard JWT in
    this URL because query strings can appear in access logs.

    The server pushes a JSON envelope::

        {"type": "live_map", "data": { ...same shape as GET /intelligence/live-map... }}

    The client may send any text frame to keep the connection alive; such
    messages are silently ignored.
    """
    user = await run_in_threadpool(_get_user_from_ticket, ticket)
    if user is None:
        await ws.close(code=4001)
        return

    scope = ConnectionScope.for_user(user, driver_id)
    await manager.connect(ws, scope)
    try:
        while True:
            data = await run_in_threadpool(_live_snapshot, scope)
            if data is None:
                await ws.close(code=4001)
                return
            await asyncio.wait_for(ws.send_json({"type": "live_map", "data": data}), timeout=1.0)
            await asyncio.sleep(_PUSH_INTERVAL_SECONDS)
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
