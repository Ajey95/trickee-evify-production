"""Actual immutable native/public network + synthetic private scope/GPS integration.

Never an HTTP, hosted fleet, physical GPS, calibrated energy or driving permit test.
"""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base
from app.models import Fleet, Vehicle, Driver, User, Telemetry
from app.services import road_authority as road, road_codec, road_queue
from app.services.road_release import load_release
from app.services.serving_access import ServingScope
from app.workers.road import NativeProcess
from app.road_engine.prepare import Unavailable

ANCHORS = [
    dict(lng=72.83525545, lat=21.184659099999998),
    dict(lng=72.82542330000001, lat=21.175773),
    dict(lng=72.84215635, lat=21.2048969),
    dict(lng=72.8511295, lat=21.201201949999998),
    dict(lng=72.85984335, lat=21.17996505),
]


def seed(db, profile, now):
    f = Fleet(name="Synthetic native authority QA", city="Surat")
    v = Vehicle(fleet=f, vehicle_code=profile, routing_profile=profile)
    d = Driver(fleet=f, driver_code=profile, full_name="Synthetic control")
    u = User(
        fleet=f,
        driver=d,
        email=profile + "@native.invalid",
        full_name="Synthetic QA",
        role="trickee_admin",
    )
    db.add_all([v, d, u])
    db.flush()
    db.add(
        Telemetry(
            vehicle_id=v.id,
            driver_id=d.id,
            recorded_at=road.naive(now),
            soc=50,
            current=3,
            battery_voltage=52,
            speed=20,
            temp_max=30,
            soh=95,
        )
    )
    db.commit()
    db.info["serving_scope"] = ServingScope(actor=u.id)
    return v, d, u


def replay(db, j, v, d, u, r, clock, sequence, *, stop_before_arrival=False):
    total = sum(p.length_m for p in r.pieces)
    counts = {}
    positives = 0
    latencies = []
    # Progress all the way to the exact native terminal for pickup progression.
    offered = list(range(8, int(total) - 1, 8))
    if stop_before_arrival:
        offered = offered[:-2]
    else:
        offered.append(max(0, total - 3))
    for progress in offered:
        piece = next(
            (
                p
                for p in r.pieces
                if p.progress_m <= progress <= p.progress_m + p.length_m
            ),
            None,
        )
        if piece is None:
            continue
        t = (progress - piece.progress_m) / piece.length_m
        point = road.Point(
            piece.a.lon + (piece.b.lon - piece.a.lon) * t,
            piece.a.lat + (piece.b.lat - piece.a.lat) * t,
        )
        sequence += 1
        clock[0] += timedelta(seconds=1)
        started = time.perf_counter()
        result = road.accept_fix(
            db,
            u,
            v.id,
            d.id,
            road.Fix("synthetic-native-" + str(sequence), sequence, clock[0], point, 2),
        )
        latencies.append((time.perf_counter() - started) * 1000)
        j = db.get(type(j), j.id, populate_existing=True)
        reason = result["reason"] or "engineering_road_distance"
        counts[reason] = counts.get(reason, 0) + 1
        if j.distance:
            positives += 1
    assert positives > 0, "native integrated positive missing"
    return sequence, dict(
        fixes=sum(counts.values()),
        positive=positives,
        reasons=counts,
        p95_ms=sorted(latencies)[int(len(latencies) * 0.95)],
    )


def main(folder, output):
    now = datetime.now(timezone.utc)
    clock = [now]
    road.utcnow = lambda: clock[0]
    road.runtime = load_release(folder)
    result = dict(
        graph=road.runtime.network.dataset.graph_sha256,
        source_at=road.runtime.network.dataset.source_at.isoformat(),
        source_expires_at=road.runtime.network.dataset.expires_at.isoformat(),
        provenance="real_public_osm_native_routes__synthetic_scope_bms_gps",
        decision_qualified=False,
        classes={},
    )
    if hasattr(os, "sched_getaffinity"):
        cpus = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpus[0]})
    packed = []
    with NativeProcess(folder) as native:
        result["native_runtime"] = native.runtime_metadata
        for profile in ("motor_scooter", "motorcycle", "auto"):
            engine = create_engine("sqlite:///:memory:")
            Base.metadata.create_all(engine)
            sequence = 0
            routes = {}
            with Session(engine, autoflush=False) as db:
                v, d, u = seed(db, profile, now)
                summaries = []
                for destination_index in (2, 3, 4):
                    origin, destination = ANCHORS[0], ANCHORS[destination_index]
                    # Independent actual solve, not a preset geometry lookup.
                    start = time.perf_counter()
                    r = native.solve(origin, destination, profile)
                    assert not isinstance(r, Unavailable), (
                        profile,
                        destination_index,
                        getattr(r, "reason", None),
                    )
                    routes[(0, destination_index)] = r
                    packed.append(road_codec.encode(r))
                    sequence += 1
                    clock[0] += timedelta(seconds=1)
                    road.accept_fix(
                        db,
                        u,
                        v.id,
                        d.id,
                        road.Fix(
                            "synthetic-native-" + str(sequence),
                            sequence,
                            clock[0],
                            road.Point(origin["lng"], origin["lat"]),
                            2,
                        ),
                    )
                    j = road.request_journey(
                        db, u, v.id, d.id, [destination], preview=True
                    )
                    lease = "native-" + str(destination_index)
                    assert road_queue.claim(db, lease, now=clock[0])["id"] == j.id
                    assert road_queue.complete(db, j.id, lease, [r], None, now=clock[0])
                    sequence, replayed = replay(db, j, v, d, u, r, clock, sequence)
                    summaries.append(
                        dict(
                            destination_control=destination_index,
                            native_solve_and_replay_ms=(time.perf_counter() - start)
                            * 1000,
                            **replayed,
                        )
                    )
                two_leg = None
                for pickup_index, dropoff_index in (
                    (2, 3),
                    (2, 4),
                    (3, 2),
                    (3, 4),
                    (4, 2),
                    (4, 3),
                ):
                    r1 = routes[(0, pickup_index)]
                    r2 = native.solve(
                        ANCHORS[pickup_index], ANCHORS[dropoff_index], profile
                    )
                    if isinstance(r2, Unavailable):
                        continue
                    sequence += 1
                    clock[0] += timedelta(seconds=1)
                    road.accept_fix(
                        db,
                        u,
                        v.id,
                        d.id,
                        road.Fix(
                            "synthetic-native-" + str(sequence),
                            sequence,
                            clock[0],
                            road.Point(
                                **{"lon": ANCHORS[0]["lng"], "lat": ANCHORS[0]["lat"]}
                            ),
                            2,
                        ),
                    )
                    j = road.request_journey(
                        db,
                        u,
                        v.id,
                        d.id,
                        [ANCHORS[pickup_index], ANCHORS[dropoff_index]],
                        preview=True,
                    )
                    lease = "two-leg"
                    assert road_queue.claim(db, lease, now=clock[0])["id"] == j.id
                    assert road_queue.complete(
                        db, j.id, lease, [r1, r2], None, now=clock[0]
                    )
                    sequence, first = replay(db, j, v, d, u, r1, clock, sequence)
                    j = db.get(type(j), j.id, populate_existing=True)
                    if j.leg != 1:
                        continue
                    sequence, second = replay(db, j, v, d, u, r2, clock, sequence)
                    two_leg = dict(
                        pickup_control=pickup_index,
                        destination_control=dropoff_index,
                        first=first,
                        second=second,
                    )
                    break
                assert two_leg is not None, (
                    "actual directed two-leg progression missing"
                )
                result["classes"][profile] = dict(
                    destinations=summaries, two_leg=two_leg
                )
            engine.dispose()
    # A shorter diagnostic budget kills the actual native process during a
    # real public-network solve, rather than merely cancelling a Python thread.
    with NativeProcess(folder) as stopped:
        begin = time.perf_counter()
        killed = stopped.solve(ANCHORS[0], ANCHORS[2], "auto", timeout_seconds=0.001)
        assert (
            isinstance(killed, Unavailable) and killed.reason == "native_solve_deadline"
        )
        assert stopped.process.is_alive() is False
        result["native_deadline_control"] = {
            "reason": killed.reason,
            "process_alive": False,
            "budget_ms": 1,
            "elapsed_ms": (time.perf_counter() - begin) * 1000,
        }
    result["parent_maximum_rss_kib"] = resource.getrusage(
        resource.RUSAGE_SELF
    ).ru_maxrss
    result["child_maximum_rss_kib"] = resource.getrusage(
        resource.RUSAGE_CHILDREN
    ).ru_maxrss
    from hashlib import sha256

    control_file = Path(output).with_name("private-engineering-prepared-controls.json")
    control_file.write_text(json.dumps(packed))
    result["prepared_controls_sha256"] = sha256(control_file.read_bytes()).hexdigest()
    Path(output).write_text(json.dumps(result, indent=2, sort_keys=True))
    print("ROAD_AUTHORITY_NATIVE=" + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
