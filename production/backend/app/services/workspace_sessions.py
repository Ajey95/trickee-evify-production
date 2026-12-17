"""One login per browser profile, with server-timed foreground activity."""
from datetime import datetime, timedelta
import hashlib
import secrets
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.models.entities import RefreshSession, WorkspaceSession

DASHBOARDS = frozenset("finance fleet vehicle driver trips map ai decisions routes schedule impact "
                       "scorecards reports alerts observability gps-pilot data-quality model-drift admin".split())
FRESH = timedelta(seconds=60)


def device_name(agent):
    browser = next((name for tag, name in (
        ("Edg/", "Edge"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
        ("Safari/", "Safari")) if tag in agent), "Browser")
    platform = next((name for name in ("Android", "iPhone", "iPad", "Windows", "Macintosh", "Linux")
                     if name in agent), "Unknown platform")
    return f"{browser} · {platform}"


def close_session(row, now, reason):
    row.device_key = None
    row.ended_at = min(row.expires_at, now)
    row.reason = "expired" if row.expires_at <= now else reason


def start_session(db, user, request, response, lifetime, *, migrating=False):
    now = datetime.utcnow()
    key = request.cookies.get("trickee_device")
    if not key or len(key) != 64:
        key = secrets.token_hex(32)
        response.set_cookie("trickee_device", key, httponly=True, samesite="lax",
                            secure=request.url.scheme == "https" or get_settings().environment == "production",
                            max_age=365 * 86400)
    digest = hashlib.sha256(key.encode()).hexdigest()
    previous = db.query(WorkspaceSession).filter_by(device_key=digest).with_for_update().first()
    if previous and migrating and previous.expires_at > now:
        # A refresh from before rollout cannot displace a newer explicit login.
        raise HTTPException(401, "Sign in again")
    if previous:
        close_session(previous, now, "replaced")
        db.flush()
        db.query(RefreshSession).filter_by(workspace_id=previous.id, rotated_at=None, revoked_at=None).update(
            {"revoked_at": now}, synchronize_session=False)
    row = WorkspaceSession(user_id=user.id, device_key=digest,
                           device=device_name(request.headers.get("user-agent", "")),
                           started_at=now, expires_at=now + lifetime)
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another sign-in completed on this browser. Please retry.")
    return row.id


def active_session(db, sid, user_id, lock=False):
    query = db.query(WorkspaceSession).filter_by(id=sid, user_id=user_id, ended_at=None)
    if lock:
        query = query.populate_existing().with_for_update()
    return query.filter(WorkspaceSession.expires_at > datetime.utcnow()).first()


def record_activity(db, sid, user_id, dashboard, leaving):
    if dashboard not in DASHBOARDS:
        raise HTTPException(422, "Unknown dashboard")
    row = active_session(db, sid, user_id, lock=True)
    if not row:
        raise HTTPException(401, "Sign in again")
    now = datetime.utcnow()
    usage = dict(row.usage)
    elapsed = now - row.last_seen if row.last_seen else None
    continuing = row.dashboard and elapsed is not None and timedelta(0) <= elapsed <= FRESH
    if leaving and row.dashboard != dashboard:
        return
    if continuing:
        previous = dict(usage[row.dashboard])
        previous["seconds"] += int(elapsed.total_seconds())
        usage[row.dashboard] = previous
    if not leaving and (not continuing or row.dashboard != dashboard):
        current = dict(usage.get(dashboard, {"visits": 0, "seconds": 0}))
        current["visits"] += 1
        usage[dashboard] = current
    row.usage = usage
    row.last_seen = now
    row.dashboard = None if leaving else dashboard
    db.commit()


def utc(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def activity_summary(db, user_id):
    now = datetime.utcnow()
    rows = db.query(WorkspaceSession).filter_by(user_id=user_id).order_by(WorkspaceSession.started_at.desc()).all()
    history, totals = [], {}
    last_seen = None
    for row in rows:
        end = row.ended_at or (row.expires_at if row.expires_at <= now else None)
        online = bool(not end and row.dashboard and row.last_seen and now - row.last_seen <= FRESH)
        if row.last_seen and (not last_seen or row.last_seen > last_seen):
            last_seen = row.last_seen
        for name, usage in row.usage.items():
            total = totals.setdefault(name, {"visits": 0, "seconds": 0})
            total["visits"] += usage["visits"]
            total["seconds"] += usage["seconds"]
        history.append(dict(login=utc(row.started_at), end=utc(end), device=row.device,
                            state=row.reason or ("expired" if end else "online" if online else "idle"),
                            dashboard=row.dashboard if online else None,
                            duration=int(((end or now) - row.started_at).total_seconds()),
                            active=sum(v["seconds"] for v in row.usage.values()), usage=row.usage))
    return dict(last_login=history[0]["login"] if history else None, last_active=utc(last_seen),
                active_seconds=sum(v["seconds"] for v in totals.values()), dashboards=totals,
                online=any(item["state"] == "online" for item in history), sessions=history[:20])
