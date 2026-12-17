from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models import User
from app.services.workspace_sessions import active_session
from app.services.live_intelligence import live_map_context
from app.services.ws_manager import ConnectionScope, manager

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
        if not user or not user.is_active:
            return None
        user.workspace_id = payload.get("sid")
        if user.workspace_id and not active_session(db, user.workspace_id, user.id):
            return None
        return user
    except JWTError:
        return None
    finally:
        db.close()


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
    user = _get_user_from_ticket(ticket)
    if user is None:
        await ws.close(code=4001)
        return

    await manager.connect(
        ws,
        ConnectionScope(
            user_id=user.id,
            role=user.role,
            fleet_id=user.fleet_id,
            driver_id=user.driver_id,
            selected_driver_id=driver_id,
        ),
    )
    try:
        while True:
            db: Session = SessionLocal()
            try:
                if getattr(user, "workspace_id", None) and not active_session(db, user.workspace_id, user.id):
                    await ws.close(code=4001)
                    return
                data = live_map_context(db, user, driver_id=driver_id)
            finally:
                db.close()

            await ws.send_json({"type": "live_map", "data": data})
            await asyncio.sleep(_PUSH_INTERVAL_SECONDS)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("WS error for user %s: %s", user.id, exc)
    finally:
        await manager.disconnect(ws)
