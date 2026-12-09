"""Finite queue primitives. PostgreSQL mutations use purpose-limited functions."""

from datetime import timedelta
import json
from sqlalchemy import select, text
from app.models.road import RoadJourney, RoadTenant, RoadWorkerSlot
from app.road_engine.prepare import PreparedRoute
from app.services import road_authority as authority, road_codec

LEASE_SECONDS = 30
MAX_ATTEMPTS = 3


def _release_slot(db, token, journey_id):
    for slot in db.scalars(
        select(RoadWorkerSlot).where(
            RoadWorkerSlot.token == token, RoadWorkerSlot.journey_id == journey_id
        )
    ):
        slot.token = None
        slot.until = None
        slot.journey_id = None


def claim(db, token, *, now=None):
    if not isinstance(token, str) or not 1 <= len(token) <= 36:
        raise ValueError("lease_token_required")
    if db.get_bind().dialect.name == "postgresql":
        value = db.scalar(text("SELECT road_claim(:token)"), {"token": token})
        db.commit()
        return value
    now = now or authority.utcnow()
    stamp = authority.naive(now)
    for number in (1, 2):
        if not db.get(RoadWorkerSlot, number):
            db.add(RoadWorkerSlot(slot=number))
    db.flush()
    slots = db.scalars(select(RoadWorkerSlot).order_by(RoadWorkerSlot.slot)).all()
    slot = next((s for s in slots if not s.until or s.until <= stamp), None)
    if not slot:
        return None
    jobs = db.scalars(
        select(RoadJourney)
        .join(RoadTenant, RoadTenant.fleet_id == RoadJourney.fleet_id)
        .where(
            RoadJourney.state.in_(("pending", "leased")),
            RoadJourney.expires_at > stamp,
            RoadJourney.created_at > stamp - timedelta(minutes=2),
            RoadJourney.attempts < MAX_ATTEMPTS,
        )
        .order_by(RoadTenant.served_at, RoadJourney.created_at, RoadJourney.id)
    ).all()
    for j in jobs:
        if j.lease_until and j.lease_until > stamp:
            continue
        j.state = "leased"
        j.lease_token = token
        j.lease_until = stamp + timedelta(seconds=LEASE_SECONDS)
        j.attempts += 1
        slot.token = token
        slot.until = j.lease_until
        slot.journey_id = j.id
        db.get(RoadTenant, j.fleet_id).served_at = stamp
        db.commit()
        return dict(
            id=j.id, binding=j.binding, binding_hash=j.binding_hash, attempts=j.attempts
        )
    db.commit()
    return None


def complete(db, journey_id, token, routes, reason, *, now=None):
    now = now or authority.utcnow()
    if len(routes) > 2 or any(not isinstance(r, PreparedRoute) for r in routes):
        raise ValueError("prepared_routes_required")
    wire = [road_codec.encode(r) for r in routes]
    if len(json.dumps(wire)) > 16 * 1024 * 1024:
        reason = "route_size_limit"
        wire = []
    if db.get_bind().dialect.name == "postgresql":
        accepted = db.scalar(
            text("SELECT road_complete(:id,:token,CAST(:routes AS jsonb),:reason)"),
            {
                "id": journey_id,
                "token": token,
                "routes": json.dumps(wire),
                "reason": reason,
            },
        )
        db.commit()
        return bool(accepted)
    j = db.get(RoadJourney, journey_id, populate_existing=True)
    stamp = authority.naive(now)
    if (
        not j
        or j.state != "leased"
        or j.lease_token != token
        or not j.lease_until
        or j.lease_until <= stamp
        or authority.current(db, j, now=now, require_fix=False)
    ):
        _release_slot(db, token, journey_id)
        db.commit()
        return False
    if not reason:
        if len(routes) != len(j.binding["waypoints"]):
            reason = "native_leg_count_invalid"
        else:
            points = [j.binding["origin"], *j.binding["waypoints"]]
            for i, r in enumerate(routes):
                if (
                    r.dataset != authority.runtime.network.dataset
                    or r.profile != j.binding["scope"]["profile"]
                    or r.origin != authority.Point(points[i]["lng"], points[i]["lat"])
                    or r.destination
                    != authority.Point(points[i + 1]["lng"], points[i + 1]["lat"])
                ):
                    reason = "native_binding_mismatch"
    j.state = "failed" if reason else "ready"
    j.reason = reason or "fix_continuity_pending"
    j.routes = wire if not reason else []
    j.leg_lengths = [r.length_m for r in routes] if not reason else []
    j.distance = None
    j.match_state = {}
    j.prepared_at = stamp
    j.revision += 1
    _release_slot(db, token, journey_id)
    db.commit()
    return True
