"""One login per browser profile, with server-timed foreground activity."""
from datetime import datetime, timedelta
import hashlib
import secrets
from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer

from app.config import get_settings
from app.models.entities import RefreshSession, WorkspaceSession, WorkspaceVisit, User

DASHBOARDS = frozenset("finance fleet vehicle driver trips map ai decisions routes schedule impact "
                       "scorecards reports alerts observability gps-pilot data-quality model-drift admin "
                       "vehicle/detail finance/assets finance/attention finance/costs finance/earnings "
                       "finance/oems finance/recommendations finance/reports finance/shared finance/soc5".split())
FRESH = timedelta(seconds=60)


def device_name(agent):
    browser = next((name for tag, name in (
        ("Edg/", "Edge"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
        ("Safari/", "Safari")) if tag in agent), "Browser")
    platform = next((name for name in ("Android", "iPhone", "iPad", "Windows", "Macintosh", "Linux")
                     if name in agent), "Unknown platform")
    return f"{browser} · {platform}"


def current_interval(row, now):
    if row.dashboard and row.last_seen and timedelta(0) <= now - row.last_seen <= FRESH:
        return (now - row.last_seen).total_seconds()
    return None


def credit_interval(db, row, now):
    elapsed = current_interval(row, now)
    if elapsed is None:
        return False
    visit = (db.query(WorkspaceVisit).filter_by(workspace_id=row.id)
             .order_by(WorkspaceVisit.started_at.desc()).first())
    if visit and visit.page == row.dashboard:
        visit.last_seen = now
    # Preserve fractional seconds across heartbeats and short visits.
    previous = dict(row.usage[row.dashboard])
    previous["seconds"] += elapsed
    row.usage = {**row.usage, row.dashboard: previous}
    return True


def close_session(db, row, now, reason):
    credit_interval(db, row, min(row.expires_at, now))
    row.dashboard = None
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
        close_session(db, previous, now, "replaced")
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
    if leaving and row.dashboard != dashboard:
        return
    continuing = credit_interval(db, row, now)
    if not leaving and (not continuing or row.dashboard != dashboard):
        db.add(WorkspaceVisit(workspace_id=sid, page=dashboard, started_at=now, last_seen=now))
        current = dict(row.usage.get(dashboard, {"visits": 0, "seconds": 0}))
        current["visits"] += 1
        row.usage = {**row.usage, dashboard: current}
    elif not leaving and not db.query(WorkspaceVisit.id).filter_by(workspace_id=sid).first():
        # A session open before migration has totals but no individual visit evidence.
        # Start its detail at this observation without inventing a historical boundary.
        db.add(WorkspaceVisit(workspace_id=sid, page=dashboard, started_at=now, last_seen=now))
    row.last_seen = now
    row.dashboard = None if leaving else dashboard
    db.commit()


def utc(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def session_info(row, now):
    end = row.ended_at or (row.expires_at if row.expires_at <= now else None)
    just_signed_in = row.last_seen is None and now - row.started_at <= FRESH
    online = not end and (just_signed_in or current_interval(row, now) is not None)
    return dict(login=utc(row.started_at), end=utc(end), device=row.device,
                state=row.reason or ("expired" if end else "online" if online else "idle"),
                dashboard=row.dashboard if online else None,
                duration=int(((end or now) - row.started_at).total_seconds()))


def activity_roster(db):
    now = datetime.utcnow()
    ws = WorkspaceSession
    latest = (db.query(ws.user_id, func.max(ws.started_at).label("login"),
                       func.max(ws.last_seen).label("seen")).group_by(ws.user_id).subquery())
    results = {}
    # Include every current session and the last login even for offline users.
    query = (db.query(User.id, User.email, latest.c.seen, ws).options(defer(ws.usage))
             .outerjoin(latest, User.id == latest.c.user_id)
             .outerjoin(ws, (User.id == ws.user_id) & or_(ws.started_at == latest.c.login,
                                                         (ws.ended_at.is_(None) & (ws.expires_at > now))))
             .filter(User.deleted_at.is_(None)).order_by(User.email, ws.started_at.desc()))
    for uid, email, seen, row in query:
        item = results.setdefault(uid, dict(id=uid, email=email, last_active=utc(seen), sessions=[]))
        if row:
            item["sessions"].append(session_info(row, now))
    return list(results.values())


def activity_summary(db, user_id):
    now = datetime.utcnow()
    rows = db.query(WorkspaceSession).filter_by(user_id=user_id).order_by(WorkspaceSession.started_at.desc()).all()
    history, totals, live = [], {}, {}
    last_seen = None
    for row in rows:
        info = session_info(row, now)
        if row.last_seen and (not last_seen or row.last_seen > last_seen):
            last_seen = row.last_seen
        if info["dashboard"]:
            live[row.id] = (row.dashboard, row.last_seen)
        usage = {}
        for name, value in row.usage.items():
            extra = current_interval(row, now) if info["dashboard"] == name else 0
            usage[name] = dict(visits=value["visits"], seconds=int(value["seconds"] + extra))
            total = totals.setdefault(name, {"visits": 0, "seconds": 0})
            total["visits"] += value["visits"]
            total["seconds"] += usage[name]["seconds"]
        history.append(dict(**info, active=sum(v["seconds"] for v in usage.values()), usage=usage))
    visits = []
    recent = (db.query(WorkspaceVisit).join(WorkspaceSession).filter(WorkspaceSession.user_id == user_id)
              .order_by(WorkspaceVisit.started_at.desc()).limit(100))
    current_sessions = set()
    for visit in recent:
        # A page switch closes the previous visit at the new visit's start clock.
        # Only the newest matching visit can be current for this session.
        current = (visit.workspace_id not in current_sessions
                   and live.get(visit.workspace_id) == (visit.page, visit.last_seen))
        if current:
            current_sessions.add(visit.workspace_id)
        until = now if current else visit.last_seen
        visits.append(dict(page=visit.page, start=utc(visit.started_at), current=current,
                           seconds=int((until - visit.started_at).total_seconds())))
    return dict(last_login=history[0]["login"] if history else None, last_active=utc(last_seen),
                active_seconds=sum(v["seconds"] for v in totals.values()), dashboards=totals,
                online=any(s["state"] == "online" for s in history), visits=visits,
                sessions=[s for i, s in enumerate(history) if i < 20 or not s["end"]])
