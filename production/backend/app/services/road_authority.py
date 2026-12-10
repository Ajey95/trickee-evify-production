"""Current server-owned road evidence. No native/provider/model calls here."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from uuid import uuid4
from types import SimpleNamespace
from fastapi import HTTPException
from sqlalchemy import func, select, text
from app.models import User, Vehicle, Driver, Trip
from app.models.road import (
    RoadJourney,
    RoadPosition,
    RoadFixClaim,
    RoadTenant,
    RoadActive,
    RoadEpoch,
)
from app.road_engine.contract import Point, PROFILES
from app.road_engine.geometry import distance as metres
from app.road_engine.matcher import Fix as Fix, match_position
from app.road_engine.prepare import profile_hash
from app.services import road_codec

POLICY = "road-authority-v1"
runtime = (
    None  # initialized once from a trusted release at process startup, never on reads
)


def utcnow():
    return datetime.now(timezone.utc)


def aware(t):
    return (
        t.replace(tzinfo=timezone.utc)
        if t.tzinfo is None
        else t.astimezone(timezone.utc)
    )


def naive(t):
    return aware(t).replace(tzinfo=None)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def subject(db, user, vehicle_id, driver_id, *, lock=False):
    from app.services.guarded_decisions import current_vehicle_for_driver

    if lock and db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": "road-position:" + vehicle_id},
        )
    # One fresh statement avoids mixed identity snapshots and repeated DB round trips.
    query = (select(User, Vehicle, Driver).select_from(User)
             .join(Vehicle, Vehicle.id == vehicle_id).join(Driver, Driver.id == driver_id)
             .where(User.id == user.id).execution_options(populate_existing=True))
    row = db.execute(query.with_for_update(read=True, of=(User, Vehicle)) if lock else query).first()
    u, v, d = row if row else (None, None, None)
    if (
        not u
        or not u.is_active
        or u.deleted_at
        or u.role not in ("driver", "fleet_operator", "trickee_admin")
        or not v
        or not v.is_active
        or v.deleted_at
        or not d
        or d.deleted_at
        or d.fleet_id != v.fleet_id
    ):
        raise HTTPException(403, "road_scope_unavailable")
    if (u.role == "driver" and u.driver_id != d.id) or (
        u.role == "fleet_operator" and u.fleet_id != v.fleet_id
    ):
        raise HTTPException(403, "road_scope_unavailable")
    if current_vehicle_for_driver(db, d.id, vehicle_id=v.id) != v.id:
        raise HTTPException(409, "assignment_unavailable")
    return u, v, d


def epochs(db, u, v, d, trip_id):
    if db.get_bind().dialect.name == "postgresql":
        return db.scalar(
            text("SELECT road_epochs(:actor,:vehicle,:driver,:trip)"),
            dict(actor=u.id, vehicle=v.id, driver=d.id, trip=trip_id or ""),
        )
    result = {}
    for kind, subject_id in (
        ("users", u.id),
        ("vehicles", v.id),
        ("drivers", d.id),
        ("trips", trip_id or ""),
    ):
        row = db.get(RoadEpoch, (kind, subject_id), populate_existing=True)
        result[kind] = row.revision if row else 0
    return result


def scope_snapshot(db, u, v, d, trip_id=None):
    return dict(
        actor_role=u.role,
        actor_fleet=u.fleet_id,
        actor_driver=u.driver_id,
        fleet_id=v.fleet_id,
        driver_fleet=d.fleet_id,
        safety_revision=v.safety_revision,
        profile=v.routing_profile,
        epochs=epochs(db, u, v, d, trip_id),
    )


def _journey_unavailable(j, now):
    if j.state == "superseded":
        return "generation_superseded"
    if aware(j.expires_at) <= now:
        return "journey_expired"
    if (
        runtime is None
        or j.binding["release"] != runtime.release_id
        or j.binding.get("dataset") != road_codec.encode(runtime.network.dataset)
    ):
        return "release_unavailable"
    reason = runtime.network.dataset.unavailable(now)
    return reason


def _snapshot_unavailable(j, snapshot, require_fix=True):
    if not snapshot:return 'scope_changed'
    if snapshot['fault']:return 'vehicle_fault_hold'
    if snapshot['scope']!=j.binding['scope']:return 'scope_changed'
    position=snapshot['position']
    if not position or snapshot['active_generation']!=j.id or position['driver_id']!=j.driver_id:
        return 'generation_superseded'
    if require_fix and not position['usable']:return 'gps_fix_required'
    if not snapshot['trip_valid']:return 'trip_changed'
    return None if snapshot['binding_current'] else 'scope_changed'


def current(db, j, *, now=None, require_fix=True):
    now = now or utcnow()
    reason=_journey_unavailable(j,now)
    if reason:return reason
    if db.get_bind().dialect.name == "postgresql":
        # Re-read the full authority boundary atomically, without an ORM/cache snapshot.
        snapshot=db.scalar(text("SELECT road_current_snapshot(:id)"),{"id":j.id})
        return _snapshot_unavailable(j,snapshot,require_fix)
    try:
        u = db.get(User, j.actor_id, populate_existing=True)
        if u is None:
            return "scope_changed"
        u, v, d = subject(db, u, j.vehicle_id, j.driver_id)
    except HTTPException:
        return "scope_changed"
    if v.safety_hold_reason:
        return "vehicle_fault_hold"
    if scope_snapshot(db, u, v, d, j.binding["trip_id"]) != j.binding["scope"]:
        return "scope_changed"
    p = db.get(RoadPosition, j.vehicle_id, populate_existing=True)
    a = db.get(
        RoadActive,
        (j.actor_id, j.vehicle_id, j.binding["context"]),
        populate_existing=True,
    )
    if not p or not a or a.generation != j.id or p.driver_id != j.driver_id:
        return "generation_superseded"
    if require_fix and not p.usable:
        return "gps_fix_required"
    if j.binding["trip_id"]:
        trip = db.get(Trip, j.binding["trip_id"], populate_existing=True)
        if (
            not trip
            or trip.ended_at
            or trip.vehicle_id != v.id
            or trip.driver_id != d.id
            or [trip.dest_lat, trip.dest_lng] != j.binding["trip_destination"]
        ):
            return "trip_changed"
    return None


def request_journey(
    db, user, vehicle_id, driver_id, waypoints, *, preview=False, trip_id=None
):
    u, v, d = subject(db, user, vehicle_id, driver_id, lock=True)
    if u.access_mode == "read_only":
        raise HTTPException(403, "read_only")
    if runtime is None:
        raise HTTPException(503, "release_unavailable")
    now = utcnow()
    reason = runtime.network.dataset.unavailable(now)
    if reason:
        raise HTTPException(409, reason)
    if v.routing_profile not in PROFILES:
        raise HTTPException(409, "unknown_class")
    if v.safety_hold_reason:
        raise HTTPException(409, "vehicle_fault_hold")
    a = db.get(RoadActive, (u.id, v.id, "trip:" + trip_id if trip_id else "preview"))
    old = db.get(RoadJourney, a.generation) if a else None

    def reject_changed(status, reason):
        if old:
            old.state = "superseded"
            old.reason = reason
            old.distance = None
            old.revision += 1
            db.commit()
        raise HTTPException(status, reason)

    if not 1 <= len(waypoints) <= 2:
        raise HTTPException(422, "ordered_waypoints_required")
    points = []
    for p in waypoints:
        if set(p) != {"lat", "lng"} or not Point(p["lng"], p["lat"]).inside():
            reject_changed(422, "outside_service_area")
        points.append(dict(lat=p["lat"], lng=p["lng"]))
    trip = None
    if trip_id:
        trip = db.get(Trip, trip_id, populate_existing=True)
        if (
            not trip
            or trip.ended_at
            or trip.vehicle_id != v.id
            or trip.driver_id != d.id
            or [trip.dest_lat, trip.dest_lng] != [points[-1]["lat"], points[-1]["lng"]]
        ):
            reject_changed(409, "trip_changed")
    elif not preview:
        raise HTTPException(422, "explicit_preview_or_trip_required")
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT road_capture_epochs(:actor,:vehicle,:driver,:trip)"),
            dict(actor=u.id, vehicle=v.id, driver=d.id, trip=trip_id or ""),
        )
    p = db.scalar(
        select(RoadPosition).where(RoadPosition.vehicle_id == v.id).with_for_update()
    )
    if (
        not p
        or not p.usable
        or p.driver_id != d.id
        or not 0 <= (now - aware(p.captured_at)).total_seconds() < 5
        or not 0 < p.accuracy_m <= 20
    ):
        # GPS recovery must not restore a destination the actor has replaced.
        if old and old.binding["waypoints"] != points:
            reject_changed(409, "gps_fix_required")
        raise HTTPException(409, "gps_fix_required")
    binding = dict(
        policy=POLICY,
        scope=scope_snapshot(db, u, v, d, trip_id),
        release=runtime.release_id,
        dataset=road_codec.encode(runtime.network.dataset),
        profile_sha256=profile_hash(v.routing_profile),
        trip_id=trip_id,
        preview=bool(preview and not trip_id),
        trip_destination=[trip.dest_lat, trip.dest_lng] if trip else None,
        waypoints=points,
        context="trip:" + trip_id if trip_id else "preview",
    )
    if (
        old
        and {
            k: v
            for k, v in old.binding.items()
            if k not in ("origin", "origin_fix_id", "origin_fix_sequence")
        }
        == binding
        and current(db, old, now=now) is None
        and old.state in ("pending", "leased", "ready")
        # A coalesced generation must remain inside the finite claim window.
        # An in-window third attempt may still have an active worker lease.
        and (
            old.state == "ready"
            or (
                aware(old.created_at) > now - timedelta(minutes=2)
                and (old.attempts < 3 or (old.state == "leased" and old.lease_until and aware(old.lease_until) > now))
            )
        )
        and old.reason
        in (
            None,
            "preparation_pending",
            "fix_continuity_pending",
            "continuity_pending",
            "motion_unresolved",
            "leg_transition_pending",
        )
    ):
        return old
    changes = db.scalar(
        select(func.count())
        .select_from(RoadJourney)
        .where(
            RoadJourney.actor_id == u.id,
            RoadJourney.vehicle_id == v.id,
            RoadJourney.created_at > naive(now - timedelta(minutes=1)),
        )
    )
    if changes >= 10:
        if old:
            old.state = "superseded"
            old.distance = None
            old.revision += 1
        db.commit()
        raise HTTPException(429, "generation_rate_limited")
    if old:
        old.state = "superseded"
        old.distance = None
        old.revision += 1
        # Replacement releases its own pending slot inside this transaction.
        # The vehicle lock and global admission lock retain the hard queue cap.
        db.flush()
    # Serialize admission across replicas. The scoped projection is NOT the global count.
    if db.get_bind().dialect.name == "postgresql":
        counts = db.execute(
            text("SELECT * FROM road_admission(:fleet,:vehicle)"),
            {"fleet": v.fleet_id, "vehicle": v.id},
        ).one()
        full = (
            counts.total >= 1000
            or counts.tenant >= 100
            or (counts.vehicle_active >= 8 and a is None)
        )
    else:
        active = select(RoadJourney).where(
            RoadJourney.state.in_(("pending", "leased")),
            RoadJourney.expires_at > naive(now),
        )
        full = (
            db.scalar(select(func.count()).select_from(active.subquery())) >= 1000
            or db.scalar(
                select(func.count()).select_from(
                    active.where(RoadJourney.fleet_id == v.fleet_id).subquery()
                )
            )
            >= 100
        )
    if full:
        db.commit()
        raise HTTPException(429, "road_queue_full")
    # Origin is from the independently timestamped GPS stream, never from BMS/caller hints.
    binding = {
        **binding,
        "origin": dict(lat=p.lat, lng=p.lng),
        "origin_fix_id": p.identity,
        "origin_fix_sequence": p.sequence,
    }
    j = RoadJourney(
        id=str(uuid4()),
        actor_id=u.id,
        vehicle_id=v.id,
        driver_id=d.id,
        fleet_id=v.fleet_id,
        binding=binding,
        binding_hash=digest(binding),
        state="pending",
        reason="preparation_pending",
        created_at=naive(now),
        expires_at=naive(
            min(now + timedelta(minutes=30), runtime.network.dataset.expires_at)
        ),
        routes=[],
        leg_lengths=[],
        match_state={},
        attempts=0,
        leg=0,
        revision=0,
    )
    db.add(j)
    db.flush()
    if a:
        a.generation = j.id
        a.driver_id, a.fleet_id = d.id, v.fleet_id
    else:
        db.add(
            RoadActive(
                actor_id=u.id,
                vehicle_id=v.id,
                driver_id=d.id,
                fleet_id=v.fleet_id,
                context=binding["context"],
                generation=j.id,
            )
        )
    tenant = db.get(RoadTenant, v.fleet_id)
    if not tenant:
        db.add(RoadTenant(fleet_id=v.fleet_id, served_at=datetime(1970, 1, 1)))
    db.commit()
    return j


def owned(db, user, journey_id):
    j = db.get(RoadJourney, journey_id, populate_existing=True)
    if not j:
        raise HTTPException(404, "journey_unavailable")
    u, _, _ = subject(db, user, j.vehicle_id, j.driver_id)
    if j.actor_id != u.id:
        raise HTTPException(404, "journey_unavailable")
    return j


def cancel(db, user, journey_id):
    j = owned(db, user, journey_id)
    if user.access_mode == "read_only":
        raise HTTPException(403, "read_only")
    j.state = "superseded"
    j.reason = "cancelled"
    j.distance = None
    j.revision += 1
    db.commit()
    return {"generation": j.id, "state": "superseded", "decision_authorized": False}


def journey_status(db, user, journey_id):
    j = owned(db, user, journey_id)
    now = utcnow()
    reason = current(db, j, now=now)
    evidence = j.distance if not reason and j.state == "ready" else None
    if evidence and datetime.fromisoformat(evidence["expires_at"]) <= now:
        reason = "fix_stale"
        evidence = None
    return dict(
        generation=j.id,
        revision=j.revision,
        state="superseded"
        if j.state == "superseded"
        else ("failed" if reason else j.state),
        reason=reason or j.reason,
        vehicle_id=j.vehicle_id,
        driver_id=j.driver_id,
        leg=j.leg,
        safety_revision=db.get(
            Vehicle, j.vehicle_id, populate_existing=True
        ).safety_revision,
        source="osm_geofabrik_valhalla",
        policy=POLICY,
        source_at=j.binding["dataset"]["source_at"],
        source_expires_at=(
            datetime.fromisoformat(j.binding["dataset"]["source_at"])
            + timedelta(days=7)
        ).isoformat(),
        expires_at=aware(j.expires_at).isoformat(),
        # Completed rows retain their lease expiry. The fixed30s lease gives
        # its start without reading route geometry or rewriting any clock.
        queue_age_ms=max(
            0,
            (
                (
                    now
                    if j.state == "pending" or not j.lease_until
                    else aware(j.lease_until) - timedelta(seconds=30)
                )
                - aware(j.created_at)
            ).total_seconds()
            * 1000,
        ),
        preparation_ms=(
            j.prepared_at - (j.lease_until - timedelta(seconds=30))
        ).total_seconds()
        * 1000
        if j.prepared_at and j.lease_until
        else None,
        total_preparation_latency_ms=(j.prepared_at - j.created_at).total_seconds()
        * 1000
        if j.prepared_at
        else None,
        distance_evidence=evidence,
        decision_authorized=False,
        eta=None,
        traffic=None,
        closures=None,
        charger_availability=None,
    )


def accept_fix(db, user, vehicle_id, driver_id, fix):
    u, v, d = subject(db, user, vehicle_id, driver_id, lock=True)
    if u.access_mode == "read_only":
        raise HTTPException(403, "read_only")
    p = db.scalar(
        select(RoadPosition).where(RoadPosition.vehicle_id == v.id).with_for_update()
    )
    pg = db.get_bind().dialect.name == "postgresql"
    if pg:
        from types import SimpleNamespace

        journeys = [
            SimpleNamespace(**row)
            for row in db.scalars(
                text("SELECT road_match_candidates(:vehicle,:driver)"),
                {"vehicle": v.id, "driver": d.id},
            )
        ]
    else:
        journeys = db.scalars(
            select(RoadJourney)
            .join(RoadActive, RoadActive.generation == RoadJourney.id)
            .where(RoadJourney.vehicle_id == v.id, RoadJourney.state == "ready")
            .limit(8)
        ).all()

    def persist(j, *, position=None):
        position = position or p
        if pg and position:
            return db.scalar(
                text(
                    "SELECT road_match_apply(:id,:rev,:identity,:sequence,CAST(:state AS jsonb),CAST(:distance AS jsonb),:leg,:reason)"
                ),
                dict(
                    id=j.id,
                    rev=j.revision - 1,
                    identity=position.identity,
                    sequence=position.sequence,
                    state=json.dumps(j.match_state),
                    distance=json.dumps(j.distance),
                    leg=j.leg,
                    reason=j.reason,
                ),
            )
        return True

    def withdraw(reason):
        if p:
            p.driver_id, p.fleet_id = d.id, v.fleet_id
            p.usable = False
            p.revision += 1
            db.flush()
        for j in journeys:
            j.distance = None
            j.match_state = {}
            j.reason = reason
            j.revision += 1
            persist(j)
        db.commit()
        return {"accepted": False, "reason": reason, "decision_authorized": False}

    now = utcnow()
    if not isinstance(fix.identity, str) or not 1 <= len(fix.identity) <= 128:
        return withdraw("fix_malformed")
    if db.get(RoadFixClaim, (v.id, fix.identity)):
        return withdraw("fix_replayed_or_out_of_order")
    # Every submitted capture identity is consumed, including rejected captures.
    # A rejected newer observation must fence delayed older observations forever.
    db.add(
        RoadFixClaim(
            vehicle_id=v.id, identity=fix.identity, driver_id=d.id, fleet_id=v.fleet_id
        )
    )
    if type(fix.sequence) is not int or not 0 <= fix.sequence < 2**63:
        return withdraw("fix_malformed")
    if p is None:
        p = RoadPosition(
            vehicle_id=v.id,
            driver_id=d.id,
            fleet_id=v.fleet_id,
            watermark_sequence=-1,
            usable=False,
            revision=0,
        )
        db.add(p)
    sequence_before = p.watermark_sequence
    captured_before = p.watermark_captured_at
    timestamp_valid = isinstance(fix.captured_at, datetime) and bool(
        fix.captured_at.tzinfo
    )
    captured = naive(fix.captured_at) if timestamp_valid else None
    out_of_order = fix.sequence <= sequence_before or (
        captured is not None
        and captured_before is not None
        and captured <= captured_before
    )
    p.watermark_sequence = max(sequence_before, fix.sequence)
    # A reported future timestamp cannot poison the physical clock watermark.
    # Its identity/sequence remains consumed; a genuinely newer capture can recover.
    if (
        captured is not None
        and captured <= naive(now)
        and (captured_before is None or captured > captured_before)
    ):
        p.watermark_captured_at = captured
    if out_of_order:
        return withdraw("fix_replayed_or_out_of_order")
    if not fix.point.valid() or not timestamp_valid:
        return withdraw("fix_malformed")
    if not 0 <= (now - fix.captured_at).total_seconds() < 5:
        return withdraw("fix_future_or_stale")
    if (
        not isinstance(fix.accuracy_m, (int, float))
        or isinstance(fix.accuracy_m, bool)
        or not math.isfinite(fix.accuracy_m)
        or not 0 < fix.accuracy_m <= 20
    ):
        return withdraw("fix_accuracy_invalid")
    p.driver_id, p.fleet_id = d.id, v.fleet_id
    p.identity, p.sequence, p.captured_at = fix.identity, fix.sequence, captured
    p.lat, p.lng, p.accuracy_m = fix.point.lat, fix.point.lon, fix.accuracy_m
    p.usable = True
    p.revision += 1
    db.flush()
    last_reason = "no_current_journey"
    for j in journeys:
        if j.state != "ready":
            continue
        reason = (
            (
                None
                if runtime and runtime.release_id == j.binding["release"]
                else "release_unavailable"
            )
            if pg
            else current(db, j, now=now)
        )
        if reason:
            j.distance = None
            j.match_state = {}
            j.reason = reason
            j.revision += 1
            persist(j, position=p)
            continue
        r = road_codec.route(j.routes[j.leg])
        s = road_codec.state(j.match_state, r, j.binding_hash)
        match = match_position(r, runtime.network, s, fix, now, j.binding_hash)
        j.match_state = road_codec.encode(match.state)
        j.distance = road_codec.encode(match.evidence) if match.evidence else None
        j.reason = match.reason
        j.revision += 1
        if (
            match.evidence
            and j.leg + 1 < len(j.routes)
            and metres(fix.point, r.destination) + fix.accuracy_m <= 8
            and match.state.history[-1].earliest_step == len(r.step_lengths) - 1
        ):
            # Reaching the actual pickup, with current directional continuity, advances
            # one leg only. A nearby destination on an earlier loop cannot skip it.
            j.leg += 1
            j.match_state = {}
            j.distance = None
            j.reason = "leg_transition_pending"
        last_reason = j.reason
        persist(j, position=p)
    db.commit()
    return dict(
        accepted=True,
        reason=last_reason,
        fix_identity=fix.identity,
        fix_sequence=fix.sequence,
        decision_authorized=False,
    )


def decision_context(db, vehicle, destination, *, pickup=None):
    """Bounded read only: never solve, hydrate a graph or update matcher state."""
    if not vehicle or not destination or runtime is None:
        return None
    expected = [pickup, destination] if pickup else [destination]
    scope = db.info.get("serving_scope")
    if not scope or not scope.actor:
        return None
    if db.get_bind().dialect.name=='postgresql':
        j,p=RoadJourney,RoadPosition
        rows=db.execute(select(j.id,j.vehicle_id,j.driver_id,j.binding,j.state,j.expires_at,
            j.leg_lengths,j.distance,j.leg,j.revision,p.sequence.label('fix_sequence'),p.identity.label('fix_identity'),
            func.road_current_snapshot(j.id).label('current_scope'))
            .select_from(j).join(RoadActive,RoadActive.generation==j.id).join(p,p.vehicle_id==j.vehicle_id)
            .where(RoadActive.actor_id==scope.actor,RoadActive.vehicle_id==vehicle.id,
                   j.vehicle_id==vehicle.id,j.state=='ready',p.usable.is_(True)).limit(9)).all()
        candidates=[]
        for row in rows:
            journey=SimpleNamespace(**{key:value for key,value in row._mapping.items() if key not in {'fix_sequence','fix_identity','current_scope'}})
            if journey.binding['waypoints']==expected and journey.distance and not _journey_unavailable(journey,utcnow()) and not _snapshot_unavailable(journey,row.current_scope):
                candidates.append((journey,SimpleNamespace(sequence=row.fix_sequence,identity=row.fix_identity)))
    else:
        p = db.get(RoadPosition, vehicle.id, populate_existing=True)
        if not p or not p.usable:return None
        journeys=db.scalars(select(RoadJourney).join(RoadActive,RoadActive.generation==RoadJourney.id)
            .where(RoadActive.actor_id==scope.actor,RoadActive.vehicle_id==vehicle.id,RoadJourney.state=='ready').limit(9)).all()
        candidates=[(j,p) for j in journeys if j.binding['waypoints']==expected and not current(db,j) and j.distance]
    if len(candidates) != 1:
        return None
    j,p = candidates[0]
    e = j.distance
    now = utcnow()
    if (
        datetime.fromisoformat(e["expires_at"]) <= now
        or e["fix_sequence"] != p.sequence
        or e["fix_identity"] != p.identity
    ):
        return None
    remaining = e["remaining_road_m"] + sum(j.leg_lengths[j.leg + 1 :])
    legs = [
        dict(
            leg_index=i,
            distance_km=(
                0 if i < j.leg else e["remaining_road_m"] if i == j.leg else length
            )
            / 1000,
            completed=i < j.leg,
            source=e["source"],
            expires_at=e["expires_at"],
        )
        for i, length in enumerate(j.leg_lengths)
    ]
    return dict(
        source=e["source"],
        policy=POLICY,
        vehicle_id=j.vehicle_id,
        driver_id=j.driver_id,
        preview=j.binding["preview"],
        distance_km=remaining / 1000,
        legs=legs,
        expires_at=e["expires_at"],
        generation=j.id,
        revision=j.revision,
        route_id=e["route_id"],
        profile=e["profile"],
        graph_sha256=e["graph_sha256"],
        distance_evidence=e,
        eta=None,
    )


def delivery_snapshot(db, supervision):
    """One MVCC statement for current vehicle, journey, fix and actor authority."""
    reference=supervision['road_reference']
    j,p,v=RoadJourney,RoadPosition,Vehicle
    row=db.execute(select(v.deleted_at,v.is_active,v.safety_hold_reason,v.safety_revision,v.safety_reviewed_at,
        j.id.label('journey_id'),j.driver_id,j.binding,j.state,j.expires_at,j.revision,j.distance,
        p.identity.label('fix_identity'),p.sequence.label('fix_sequence'),
        func.road_current_snapshot(j.id).label('current_scope'))
        .select_from(j).join(v,v.id==j.vehicle_id).join(p,p.vehicle_id==v.id)
        .where(j.id==reference['generation'],v.id==supervision['vehicle_id'])).first()
    if row is None:return None,False
    journey=SimpleNamespace(id=row.journey_id,driver_id=row.driver_id,binding=row.binding,state=row.state,expires_at=row.expires_at)
    valid=(row.revision==reference['revision'] and not _journey_unavailable(journey,utcnow())
           and not _snapshot_unavailable(journey,row.current_scope) and bool(row.distance)
           and row.fix_identity==row.distance['fix_identity'] and row.fix_sequence==row.distance['fix_sequence']
           and datetime.fromisoformat(row.distance['expires_at'])>utcnow())
    return row,valid


def verify_delivery(db, supervision):
    reference = supervision.get("road_reference")
    if not reference:
        return True
    if db.get_bind().dialect.name=='postgresql':return delivery_snapshot(db,supervision)[1]
    j = db.get(RoadJourney, reference["generation"], populate_existing=True)
    if not j or j.revision != reference["revision"] or current(db, j) or not j.distance:
        return False
    p = db.get(RoadPosition, j.vehicle_id, populate_existing=True)
    return bool(
        p
        and p.identity == j.distance["fix_identity"]
        and p.sequence == j.distance["fix_sequence"]
        and datetime.fromisoformat(j.distance["expires_at"]) > utcnow()
    )


def register_delivery(db, state):
    request = db.info.get("http_request")
    if not request:
        return
    from app.services.serving_access import scoped_session, copy_scope
    from app.services.prediction_supervisor import recheck_vehicle_safety

    bind, scope = db.get_bind(), copy_scope(db)

    def verify():
        with scoped_session(bind, scope) as fresh:
            return recheck_vehicle_safety(fresh, state)

    request.state.decision_verify = verify
