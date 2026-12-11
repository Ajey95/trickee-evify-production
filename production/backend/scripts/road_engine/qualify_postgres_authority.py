"""Replay immutable real-native public controls through actual restricted local PG.

Only disposable loopback QA is permitted. Actor/BMS/GPS observations are synthetic.
The inputs must be the source-linked private outputs of qualify_authority.py.
"""

from datetime import datetime, timedelta, timezone
import hashlib, json, os, sys
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(folder, controls, manifest, output):
    raw = os.environ["VOICE_PILOT_QA_DATABASE_URL"]
    url = make_url(raw)
    if (
        url.get_backend_name() != "postgresql"
        or url.host != "127.0.0.1"
        or url.port != 55438
        or url.database != "voice_pilot_qa_integrate_task1"
        or url.query
    ):
        raise ValueError("disposable_loopback_target_required")
    for key in list(os.environ):
        if key.startswith("PG") or key.endswith("DATABASE_URL"):
            os.environ.pop(key, None)
    os.environ["PGPASSFILE"] = os.devnull
    os.environ["PGCONNECT_TIMEOUT"] = "5"
    schema = "road_native_qa_" + uuid4().hex
    isolated = url.update_query_dict({"options": "-csearch_path=" + schema})
    os.environ["DATABASE_URL"] = isolated.render_as_string(hide_password=False)
    os.environ["ENVIRONMENT"] = "development"
    os.environ["SECRET_KEY"] = token_urlsafe(48)
    from app.config import get_settings

    get_settings.cache_clear()
    from app.services import road_authority as road, road_codec, road_queue
    from app.services.road_release import load_release
    from app.services.serving_access import bind_actor
    from app.models import Fleet, Vehicle, Driver, User, Telemetry
    from scripts.provision_serving import provision as provision_api
    from scripts.provision_road_worker import provision as provision_native
    from alembic import command
    from alembic.config import Config
    import psycopg2

    assert psycopg2.__version__.startswith("2.9.13")
    data = Path(controls).read_bytes()
    meta = json.loads(Path(manifest).read_text())
    assert hashlib.sha256(data).hexdigest() == meta["prepared_controls_sha256"], (
        "native_control_hash_mismatch"
    )
    road.runtime = load_release(folder)
    prepared = [road_codec.route(r) for r in json.loads(data)]
    assert all(r.dataset == road.runtime.network.dataset for r in prepared), (
        "native_dataset_mismatch"
    )
    owner = create_engine(isolated, hide_parameters=True)
    admin = create_engine(url, hide_parameters=True)
    roles = ["road_api_" + uuid4().hex[:20], "road_native_" + uuid4().hex[:20]]
    password = token_urlsafe(32)
    engines = []
    result = dict(
        provenance="real_public_osm_native_control_paths__actual_nonowner_postgresql__synthetic_actor_bms_gps",
        classes={},
        driver=psycopg2.__version__,
    )
    clock = [datetime.now(timezone.utc)]
    road.utcnow = lambda: clock[0]
    try:
        with admin.begin() as c:
            c.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
            c.exec_driver_sql(f'REVOKE ALL ON SCHEMA "{schema}" FROM PUBLIC')
        command.upgrade(Config("alembic.ini"), "0027_road_authority")
        with owner.begin() as c:
            for role in roles:
                c.execute(
                    text(f'CREATE ROLE "{role}" LOGIN NOINHERIT PASSWORD :password'),
                    {"password": password},
                )
            provision_api(
                c,
                roles[0],
                expected_database=url.database,
                expected_schema=schema,
                expected_head="0027_road_authority",
                apply=True,
            )
            provision_native(
                c,
                roles[1],
                expected_database=url.database,
                expected_schema=schema,
                expected_head="0027_road_authority",
                apply=True,
            )
        engines = [
            create_engine(
                isolated.set(username=role, password=password),
                hide_parameters=True,
                pool_size=1,
                max_overflow=0,
            )
            for role in roles
        ]
        for profile in ("motor_scooter", "motorcycle", "auto"):
            route = next(r for r in prepared if r.profile == profile)
            with Session(owner) as db:
                fleet = Fleet(
                    name="Synthetic public-native QA " + profile, city="Surat"
                )
                vehicle = Vehicle(
                    fleet=fleet,
                    vehicle_code="NATIVE-" + profile,
                    routing_profile=profile,
                )
                driver = Driver(
                    fleet=fleet,
                    driver_code="NATIVE-" + profile,
                    full_name="Synthetic native QA",
                )
                user = User(
                    fleet=fleet,
                    driver=driver,
                    email=profile + "@pg-native.invalid",
                    full_name="Synthetic native QA",
                    role="driver",
                )
                db.add_all([vehicle, driver, user])
                db.flush()
                db.add(
                    Telemetry(
                        vehicle_id=vehicle.id,
                        driver_id=driver.id,
                        recorded_at=road.naive(clock[0]),
                        soc=50,
                        current=3,
                        battery_voltage=52,
                        speed=20,
                        temp_max=30,
                        soh=95,
                    )
                )
                db.commit()
                vid, did, uid = vehicle.id, driver.id, user.id
            with Session(engines[0]) as db:
                bind_actor(db, uid, "POST:/api/v1/routes/position")
                assert road.accept_fix(
                    db,
                    db.get(User, uid),
                    vid,
                    did,
                    road.Fix(profile + "-origin", 0, clock[0], route.origin, 2),
                )["accepted"]
            with Session(engines[0]) as db:
                bind_actor(db, uid, "POST:/api/v1/routes/journeys")
                journey = road.request_journey(
                    db,
                    db.get(User, uid),
                    vid,
                    did,
                    [{"lat": route.destination.lat, "lng": route.destination.lon}],
                    preview=True,
                )
                jid = journey.id
            with Session(engines[1]) as db:
                token = uuid4().hex
                job = road_queue.claim(db, token)
                assert job["id"] == jid and road_queue.complete(
                    db, jid, token, [route], None
                )
            offered = positive = 0
            total = sum(p.length_m for p in route.pieces)
            for advance in range(8, min(int(total) - 8, 2000), 8):
                piece = next(
                    (
                        p
                        for p in route.pieces
                        if p.progress_m <= advance <= p.progress_m + p.length_m
                    ),
                    None,
                )
                if piece is None:
                    continue
                fraction = (advance - piece.progress_m) / piece.length_m
                point = road.Point(
                    piece.a.lon + (piece.b.lon - piece.a.lon) * fraction,
                    piece.a.lat + (piece.b.lat - piece.a.lat) * fraction,
                )
                offered += 1
                clock[0] += timedelta(seconds=1)
                # Each actual LOGIN Session is new: continuity must recover from PG.
                with Session(engines[0]) as db:
                    bind_actor(db, uid, "POST:/api/v1/routes/position")
                    assert road.accept_fix(
                        db,
                        db.get(User, uid),
                        vid,
                        did,
                        road.Fix(
                            profile + "-" + str(offered), offered, clock[0], point, 2
                        ),
                    )["accepted"]
                with Session(engines[0]) as db:
                    bind_actor(db, uid, "GET:/api/v1/routes/journeys/" + jid)
                    db.execute(text("SET TRANSACTION READ ONLY"))
                    status = road.journey_status(db, db.get(User, uid), jid)
                    if status["distance_evidence"]:
                        assert status["distance_evidence"]["remaining_road_m"] > 0
                        positive += 1
                if status["distance_evidence"]:
                    with Session(engines[0]) as db:
                        bind_actor(db, uid, "GET:/api/v1/routes/score")
                        db.execute(text("SET TRANSACTION READ ONLY"))
                        cap = road.decision_context(
                            db,
                            db.get(Vehicle, vid),
                            {
                                "lat": route.destination.lat,
                                "lng": route.destination.lon,
                            },
                        )
                        assert cap and cap["route_id"] == route.route_id
                        assert cap["distance_km"] > 0 and cap["generation"] == jid
                if positive >= 5:
                    break
            assert positive >= 5, "native_postgres_positive_missing"
            with Session(engines[0]) as db:
                bind_actor(db, uid, "POST:/api/v1/routes/position")
                replay = road.accept_fix(
                    db,
                    db.get(User, uid),
                    vid,
                    did,
                    road.Fix(profile + "-origin", 100000, clock[0], route.origin, 2),
                )
                assert replay["accepted"] is False
                assert (
                    road.journey_status(db, db.get(User, uid), jid)["distance_evidence"]
                    is None
                )
            result["classes"][profile] = dict(
                offered_fixes=offered,
                positive_fixes=positive,
                route_id=route.route_id,
                source_expires_at=route.dataset.expires_at.isoformat(),
                cold_session_recovery=True,
                replay_withdrawal=True,
            )
        Path(output).write_text(json.dumps(result, indent=2, sort_keys=True))
        print("NATIVE_POSTGRES_AUTHORITY=PASS")
    finally:
        for engine in engines:
            engine.dispose()
        owner.dispose()
        with admin.begin() as c:
            for role in roles:
                if c.scalar(
                    text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:role)"),
                    {"role": role},
                ):
                    c.exec_driver_sql(f'DROP OWNED BY "{role}"')
                    c.exec_driver_sql(f'DROP ROLE "{role}"')
            c.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        admin.dispose()


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception as error:
        print("NATIVE_POSTGRES_AUTHORITY=FAIL_" + type(error).__name__)
        raise SystemExit(1) from None
