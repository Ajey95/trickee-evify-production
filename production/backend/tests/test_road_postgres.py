"""Real non-owner API/native-worker capability, current head and CAS proofs."""

from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from uuid import uuid4
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import DBAPIError
from test_voice_pilot_postgres_migration import (
    migration_db as migration_db,
    _seed_operational,
)


def test_road_forward_head_and_distinct_function_only_worker(migration_db, monkeypatch):
    from scripts.provision_serving import provision as api
    from scripts.provision_road_worker import provision
    from app.services.serving_access import bind_actor
    from app.services import road_authority as road
    from app.models import User
    from types import SimpleNamespace
    from road_engine_tests.test_engine import network

    owner = migration_db
    command.upgrade(Config("alembic.ini"), "head")
    schema = owner.url.query["options"].split("=", 1)[1]
    names = ["roadapi_" + uuid4().hex[:20], "roadworker_" + uuid4().hex[:20]]
    password = token_urlsafe(32)
    engines = [
        create_engine(
            owner.url.set(username=n, password=password), hide_parameters=True
        )
        for n in names
    ]
    try:
        with owner.begin() as c:
            _seed_operational(c, nullable=False)
            c.exec_driver_sql("UPDATE vehicles SET routing_profile='motor_scooter'")
            for name in names:
                c.exec_driver_sql(
                    f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD '{password}'"
                )
            # Model an already-upgraded database from the prior release.
            c.exec_driver_sql('DROP FUNCTION IF EXISTS road_current_snapshot(text)')
            api(
                c,
                names[0],
                expected_database=owner.url.database,
                expected_schema=schema,
                expected_head="0028_finance_reports",
                apply=True,
            )
            api(c,names[0],expected_database=owner.url.database,expected_schema=schema,expected_head='0028_finance_reports',apply=True)
            before = c.scalar(
                text(
                    "SELECT count(*) FROM pg_policy WHERE polroles @> ARRAY[(SELECT oid FROM pg_roles WHERE rolname=:r)]"
                ),
                {"r": names[1]},
            )
            plan = provision(
                c,
                names[1],
                expected_database=owner.url.database,
                expected_schema=schema,
                expected_head="0028_finance_reports",
            )
            assert plan["objects"] == [] and plan["fleet_slots"] == 2
            assert plan['head']=='0028_finance_reports'
            with pytest.raises(ValueError,match='target/head'):
                provision(c,names[1],expected_database=owner.url.database,expected_schema=schema,expected_head='0027_road_authority')
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM pg_policy WHERE polroles @> ARRAY[(SELECT oid FROM pg_roles WHERE rolname=:r)]"
                    ),
                    {"r": names[1]},
                )
                == before
            )
            provision(
                c,
                names[1],
                expected_database=owner.url.database,
                expected_schema=schema,
                expected_head="0028_finance_reports",
                apply=True,
            )
        with engines[0].connect() as c:
            assert not c.scalar(
                text(
                    "SELECT has_function_privilege(current_user,'road_claim(text)','EXECUTE')"
                )
            )
        with engines[1].connect() as c:
            assert c.scalar(text("SELECT road_worker_state()"))["restricted"] is True
            assert (
                c.scalar(text("SELECT road_worker_state()"))["head"]
                == "0028_finance_reports"
            )
            assert c.scalar(text("SELECT road_claim('empty')")) is None
            assert not c.scalar(
                text("SELECT has_table_privilege(current_user,'users','SELECT')")
            )
            assert not c.scalar(
                text(
                    "SELECT has_table_privilege(current_user,'road_journeys','UPDATE')"
                )
            )
        from app.workers.road import worker_db

        monkeypatch.setenv(
            "ROAD_WORKER_DATABASE_URL", owner.url.render_as_string(hide_password=False)
        )
        for key, value in {
            "database": owner.url.database,
            "schema": schema,
            "login": owner.url.username,
        }.items():
            monkeypatch.setenv("ROAD_WORKER_EXPECTED_" + key.upper(), value)
        with pytest.raises(ValueError, match="identity"):
            with worker_db():
                pass
        monkeypatch.setattr(
            road, "runtime", SimpleNamespace(network=network(), release_id="fixture-v1")
        )
        now = datetime.now(timezone.utc)
        clock = [now]
        monkeypatch.setattr(road, "utcnow", lambda: clock[0])
        from dataclasses import replace

        n = network()
        # Synthetic fixture time is controlled independently of the pinned public release.
        n.dataset = replace(
            n.dataset,
            source_at=now - timedelta(days=1),
            built_at=now - timedelta(seconds=1),
        )
        monkeypatch.setattr(
            road, "runtime", SimpleNamespace(network=n, release_id="fixture-v1")
        )
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/position")
            u = db.get(User, "u")
            result = road.accept_fix(
                db,
                u,
                "v",
                "d",
                road.Fix("real-pg-fix", 1, now, road.Point(72.82, 21.18), 3),
            )
            assert result["accepted"]
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/journeys")
            u = db.get(User, "u")
            j = road.request_journey(
                db, u, "v", "d", [{"lat": 21.18, "lng": 72.822}], preview=True
            )
            identifier = j.id
            with pytest.raises(DBAPIError):
                db.execute(
                    text(
                        "UPDATE road_journeys SET state='ready',revision=revision+1 WHERE id=:id"
                    ),
                    {"id": identifier},
                )
                db.commit()
            db.rollback()
        with engines[1].begin() as c:
            claimed = c.scalar(text("SELECT road_claim('lease')"))
            assert claimed["id"] == identifier
        from app.services.road_queue import complete
        from road_engine_tests.test_engine import prepare

        with Session(engines[1]) as db:
            assert complete(
                db, identifier, "lease", [prepare(n, calculated_at=now)], None, now=now
            )
        for i, lon in enumerate((72.82020, 72.82027, 72.82034), 2):
            clock[0] = now + timedelta(seconds=i - 1)
            with Session(engines[0]) as db:
                bind_actor(db, "u", "POST:/api/v1/routes/position")
                assert road.accept_fix(
                    db,
                    db.get(User, "u"),
                    "v",
                    "d",
                    road.Fix(
                        "moving-pg-" + str(i), i, clock[0], road.Point(lon, 21.18), 3
                    ),
                )["accepted"]
        with Session(engines[0]) as db:
            bind_actor(db, "u", "GET:/api/v1/routes/journeys/" + identifier)
            db.execute(text("SET TRANSACTION READ ONLY"))
            result = road.journey_status(db, db.get(User, "u"), identifier)
            assert result["distance_evidence"]["remaining_road_m"] >= 208
            assert (
                result["safety_revision"] == 0
                and result["decision_authorized"] is False
            )
            from sqlalchemy import event
            from app.models.road import RoadJourney
            current_journey=db.get(RoadJourney,identifier)
            _=current_journey.binding,current_journey.expires_at,current_journey.state
            reads=[]
            def observe(c,cursor,sql,params,context,many):reads.append(sql)
            event.listen(engines[0],"before_cursor_execute",observe)
            try:
                assert road.current(db,current_journey) is None
                assert len(reads)==1,"Current road scope requires one atomic snapshot, not repeated network reads"
            finally:event.remove(engines[0],"before_cursor_execute",observe)
            from app.services.prediction_supervisor import recheck_vehicle_safety
            state={'vehicle_id':'v','mode':'verified','can_authorize':True,'range_lower_km':20,
                   'safety_revision':0,'safety_reviewed_at':None,'reason_codes':[],
                   'expires_at':(datetime.now(timezone.utc)+timedelta(minutes=1)).isoformat(),
                   'road_reference':{'generation':identifier,'revision':current_journey.revision}}
            reads.clear();event.listen(engines[0],'before_cursor_execute',observe)
            try:
                assert recheck_vehicle_safety(db,state)['can_authorize']
                assert len(reads)==1,'Delivery safety must be one atomic scoped read'
                changed={**state,'road_reference':{**state['road_reference'],'revision':current_journey.revision+1}}
                assert not recheck_vehicle_safety(db,changed)['can_authorize']
            finally:event.remove(engines[0],'before_cursor_execute',observe)
            from app.services.guarded_decisions import resolve_vehicle
            actor=db.get(User,'u')
            reads.clear();event.listen(engines[0],'before_cursor_execute',observe)
            try:
                assert resolve_vehicle(db,actor,vehicle_id='v',driver_id='d').id=='v'
                assert len(reads)==1,'Explicit current subjects must share one restricted snapshot'
            finally:event.remove(engines[0],'before_cursor_execute',observe)
            from app.models import Vehicle as ContextVehicle
            vehicle=db.get(ContextVehicle,'v')
            reads.clear();event.listen(engines[0],'before_cursor_execute',observe)
            try:
                context=road.decision_context(db,vehicle,{'lat':21.18,'lng':72.822})
                assert context and context['generation']==identifier
                assert len(reads)==1,'Position, journey and current authority must share one geometry-free read'
                assert all('road_journeys.routes' not in sql for sql in reads)
            finally:event.remove(engines[0],'before_cursor_execute',observe)
        # A rejected newer source capture fences delayed older captures across
        # fresh API LOGIN Sessions, and requires new continuity to recover.
        clock[0] += timedelta(seconds=1)
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/position")
            assert (
                road.accept_fix(
                    db,
                    db.get(User, "u"),
                    "v",
                    "d",
                    road.Fix(
                        "poor-accuracy", 10, clock[0], road.Point(72.82035, 21.18), None
                    ),
                )["accepted"]
                is False
            )
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/position")
            delayed = road.accept_fix(
                db,
                db.get(User, "u"),
                "v",
                "d",
                road.Fix(
                    "delayed-before-poor",
                    9,
                    clock[0] - timedelta(milliseconds=100),
                    road.Point(72.8204, 21.18),
                    3,
                ),
            )
            assert (
                delayed["accepted"] is False
                and delayed["reason"] == "fix_replayed_or_out_of_order"
            )
        for sequence, lon in enumerate((72.82041, 72.82048, 72.82055), 11):
            clock[0] += timedelta(seconds=1)
            with Session(engines[0]) as db:
                bind_actor(db, "u", "POST:/api/v1/routes/position")
                assert road.accept_fix(
                    db,
                    db.get(User, "u"),
                    "v",
                    "d",
                    road.Fix(
                        "pg-recovery-" + str(sequence),
                        sequence,
                        clock[0],
                        road.Point(lon, 21.18),
                        3,
                    ),
                )["accepted"]
            with Session(engines[0]) as db:
                bind_actor(db, "u", "GET:/api/v1/routes/journeys/" + identifier)
                assert bool(
                    road.journey_status(db, db.get(User, "u"), identifier)[
                        "distance_evidence"
                    ]
                ) is (sequence == 13)
        from app.models import Fleet, Driver, Vehicle, Telemetry

        with Session(owner) as db:
            db.add(
                User(
                    id="op",
                    fleet_id="f",
                    email="road-op@local.invalid",
                    full_name="QA operator",
                    role="fleet_operator",
                )
            )
            fleet = Fleet(id="fair-fleet", name="Fairness-only QA", city="Surat")
            vehicle = Vehicle(
                id="fair-vehicle",
                fleet=fleet,
                vehicle_code="FAIR",
                routing_profile="motor_scooter",
            )
            driver = Driver(
                id="fair-driver",
                fleet=fleet,
                driver_code="FAIR",
                full_name="Fairness QA",
            )
            db.add_all(
                [
                    vehicle,
                    driver,
                    User(
                        id="fair-user",
                        fleet=fleet,
                        driver=driver,
                        email="fair@road.invalid",
                        full_name="Fairness QA",
                        role="driver",
                    ),
                ]
            )
            db.flush()
            db.add(
                Telemetry(
                    vehicle_id=vehicle.id,
                    driver_id=driver.id,
                    recorded_at=now.replace(tzinfo=None),
                    soc=50,
                    current=3,
                    battery_voltage=52,
                    speed=20,
                    temp_max=30,
                    soh=95,
                )
            )
            db.commit()
        with Session(engines[0]) as db:
            bind_actor(db, "op", "PATCH:/api/v1/vehicles/v")
            assert db.scalar(text("SELECT road_current_snapshot(:id)"),{"id":identifier}) is None
            with pytest.raises(DBAPIError):
                db.execute(
                    text("UPDATE vehicles SET routing_profile='auto' WHERE id='v'")
                )
            db.rollback()
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/journeys")
            with pytest.raises(DBAPIError):
                db.execute(
                    text(
                        "UPDATE road_positions SET usable=false,revision=revision+1 WHERE vehicle_id='v'"
                    )
                )
            db.rollback()
        with owner.begin() as c:
            c.exec_driver_sql(
                "ALTER TABLE road_positions ADD COLUMN unexpected_private text"
            )
            assert (
                c.scalar(
                    text(
                        "SELECT has_column_privilege(:role,'road_positions','unexpected_private','SELECT')"
                    ),
                    {"role": names[0]},
                )
                is False
            )
            with pytest.raises(ValueError, match="road schema"):
                api(
                    c,
                    names[0],
                    expected_database=owner.url.database,
                    expected_schema=schema,
                    expected_head="0028_finance_reports",
                )
            c.exec_driver_sql(
                "ALTER TABLE road_positions DROP COLUMN unexpected_private"
            )
        # Ordinary API recovery must replace an unclaimable generation even
        # when that generation occupies the final tenant admission slot.
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/journeys")
            pending = road.request_journey(db, db.get(User, "u"), "v", "d",
                [{"lat": 21.18, "lng": 72.823}], preview=True)
            expired_id = pending.id
        from app.models.road import RoadJourney
        with Session(owner) as db:
            expired = db.get(RoadJourney, expired_id)
            expired.created_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=3)
            for _ in range(99):
                db.add(RoadJourney(id=str(uuid4()), actor_id=expired.actor_id,
                    vehicle_id=expired.vehicle_id, driver_id=expired.driver_id, fleet_id=expired.fleet_id,
                    binding=expired.binding, binding_hash=expired.binding_hash, state="pending",
                    created_at=expired.created_at, expires_at=expired.expires_at, routes=[],
                    match_state={}, attempts=0, leg=0, revision=0))
            db.commit()
        with Session(engines[0]) as db:
            bind_actor(db, "u", "POST:/api/v1/routes/journeys")
            recovered = road.request_journey(db, db.get(User, "u"), "v", "d",
                [{"lat": 21.18, "lng": 72.823}], preview=True)
            recovered_id = recovered.id
            assert recovered_id != expired_id
        with owner.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM road_journeys WHERE state='pending'")) == 100
        with Session(engines[1]) as db:
            from app.services.road_queue import claim as recovery_claim
            assert recovery_claim(db, "reprepared")["id"] == recovered_id
            assert complete(db, recovered_id, "reprepared", [], "native_solve_unavailable")
        queued = []
        for who, vehicle_id, driver_id, destination in [
            ("u", "v", "d", 72.823),
            ("op", "v", "d", 72.822),
            ("fair-user", "fair-vehicle", "fair-driver", 72.822),
        ]:
            clock[0] += timedelta(microseconds=1)
            if who == "fair-user":
                with Session(engines[0]) as db:
                    bind_actor(db, who, "POST:/api/v1/routes/position")
                    assert road.accept_fix(
                        db,
                        db.get(User, who),
                        vehicle_id,
                        driver_id,
                        road.Fix(
                            "fair-origin", 0, clock[0], road.Point(72.82, 21.18), 3
                        ),
                    )["accepted"]
            with Session(engines[0]) as db:
                bind_actor(db, who, "POST:/api/v1/routes/journeys")
                queued.append(
                    road.request_journey(
                        db,
                        db.get(User, who),
                        vehicle_id,
                        driver_id,
                        [{"lat": 21.18, "lng": destination}],
                        preview=True,
                    ).id
                )
        with Session(engines[1]) as db:
            from app.services.road_queue import claim

            first = claim(db, "fair-one")
            second = claim(db, "fair-two")
            # The never-served second tenant precedes this tenant's backlog.
            assert first["id"] == queued[2] and second["id"] == queued[0]
            assert claim(db, "fair-third") is None
            assert complete(db, first["id"], "fair-one", [], "native_solve_unavailable")
            assert claim(db, "fair-third")["id"] == queued[1]
        with Session(engines[0]) as db:
            # A rejected ordinary frame can latch a fault durably and publish a
            # negative event without appending any healthy observation.
            from app.services.bridge_faults import record_bridge_faults
            from app.services.operational_invalidation import wire
            from app.services.ws_manager import manager

            events = []

            def published(event, redis_url):
                with owner.connect() as verify:
                    assert (
                        verify.scalar(
                            text("SELECT safety_revision FROM vehicles WHERE id='v'")
                        )
                        == 1
                    )
                    assert (
                        verify.scalar(
                            text("SELECT count(*) FROM telemetry WHERE vehicle_id='v'")
                        )
                        == 1
                    )
                events.append(wire(event))

            monkeypatch.setattr(manager, "schedule_operational_invalidation", published)
            # A distinct Session preserves the actual authenticated route intent.
            with Session(engines[0]) as capture:
                bind_actor(capture, "op", "POST:/api/v1/telemetry/evify")
                record_bridge_faults(
                    capture,
                    [
                        {
                            "RegNo": "EV",
                            "eventTime": now.isoformat(),
                            "bms_fault_active": True,
                        }
                    ],
                )
            assert len(events) == 1 and events[0]["invalidate"] is True
            assert events[0]["safety_revision"] == 1
            assert (
                events[0]["time_provenance"]["source_observed_at"]
                == "reported_bms_unverified"
            )
            assert not {"lat", "lng", "soc", "fleet_id"} & events[0].keys()
            with Session(engines[0]) as delivery:
                bind_actor(delivery,'u','GET:/api/v1/routes/journeys/'+identifier)
                assert not recheck_vehicle_safety(delivery,state)['can_authorize'], 'A previously positive delivery must be withdrawn after a committed fault'
            bind_actor(db, "u", "DELETE:/api/v1/routes/journeys/" + identifier)
            road.cancel(db, db.get(User, "u"), identifier)
        with engines[1].begin() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT road_complete(:id,'lease','[]'::jsonb,'native_solve_unavailable')"
                    ),
                    {"id": identifier},
                )
                is False
            )
        # A remap withdraws the old journey but must not strand the vehicle's
        # durable source watermark behind an old-driver RLS predicate.
        from app.models import Driver, Telemetry
        from app.models.road import RoadPosition

        with Session(owner) as db:
            db.add(
                Driver(
                    id="d2",
                    fleet_id="f",
                    driver_code="SECOND",
                    full_name="Second QA driver",
                )
            )
            db.add(
                User(
                    id="u2",
                    fleet_id="f",
                    driver_id="d2",
                    email="second@road.invalid",
                    full_name="Second",
                    role="driver",
                )
            )
            db.flush()
            db.add(
                Telemetry(
                    id="t2",
                    vehicle_id="v",
                    driver_id="d2",
                    recorded_at=now.replace(tzinfo=None),
                    soc=50,
                    current=3,
                    battery_voltage=52,
                    speed=20,
                    temp_max=30,
                    soh=95,
                )
            )
            db.commit()
        clock[0] += timedelta(seconds=1)
        with Session(engines[0]) as db:
            bind_actor(db, "u2", "POST:/api/v1/routes/position")
            new_user = db.get(User, "u2")
            replay = road.accept_fix(
                db,
                new_user,
                "v",
                "d2",
                road.Fix("real-pg-fix", 100, clock[0], road.Point(72.8204, 21.18), 3),
            )
            assert (
                replay["accepted"] is False
                and replay["reason"] == "fix_replayed_or_out_of_order"
            )
            fresh = road.accept_fix(
                db,
                new_user,
                "v",
                "d2",
                road.Fix(
                    "second-capture", 101, clock[0], road.Point(72.8204, 21.18), 3
                ),
            )
            assert fresh["accepted"] is True
            assert db.get(RoadPosition, "v").driver_id == "d2"
        # Begin a distinct recovery setup after the separately asserted fault
        # phase: synthetic owner state represents a reviewed clearance.
        with Session(owner) as db:
            vehicle = db.get(Vehicle, "v")
            vehicle.safety_hold_reason = None
            vehicle.safety_reviewed_at = clock[0].replace(tzinfo=None)
            vehicle.safety_revision += 1
            db.commit()
        with Session(engines[0]) as db:
            bind_actor(db, "op", "POST:/api/v1/routes/journeys")
            remapped = road.request_journey(
                db,
                db.get(User, "op"),
                "v",
                "d2",
                [{"lat": 21.18, "lng": 72.822}],
                preview=True,
            )
            assert remapped.driver_id == "d2" and remapped.state == "pending"
        # Fleet transfer keeps the source watermark and identity ledger visible
        # only to the new current vehicle scope; neither fleet can reset them.
        with Session(owner) as db:
            db.add(Fleet(id="transfer-fleet", name="Transfer QA", city="Surat"))
            db.flush()
            db.get(Vehicle, "v").fleet_id = "transfer-fleet"
            db.get(Driver, "d2").fleet_id = "transfer-fleet"
            db.get(User, "u2").fleet_id = "transfer-fleet"
            db.commit()
        clock[0] += timedelta(seconds=1)
        with Session(engines[0]) as db:
            bind_actor(db, "u2", "POST:/api/v1/routes/position")
            current_user = db.get(User, "u2")
            assert (
                road.accept_fix(
                    db,
                    current_user,
                    "v",
                    "d2",
                    road.Fix(
                        "second-capture", 102, clock[0], road.Point(72.8205, 21.18), 3
                    ),
                )["accepted"]
                is False
            )
            assert (
                road.accept_fix(
                    db,
                    current_user,
                    "v",
                    "d2",
                    road.Fix(
                        "transferred-capture",
                        103,
                        clock[0],
                        road.Point(72.8205, 21.18),
                        3,
                    ),
                )["accepted"]
                is True
            )
            assert db.get(RoadPosition, "v").fleet_id == "transfer-fleet"
        with owner.begin() as c:
            with pytest.raises(ValueError):
                provision(
                    c,
                    names[0],
                    expected_database=owner.url.database,
                    expected_schema=schema,
                    expected_head="0028_finance_reports",
                )
            c.exec_driver_sql("UPDATE alembic_version SET version_num='9999_unknown'")
            with pytest.raises(ValueError):
                provision(
                    c,
                    names[1],
                    expected_database=owner.url.database,
                    expected_schema=schema,
                    expected_head="0028_finance_reports",
                )
            c.exec_driver_sql(
                "UPDATE alembic_version SET version_num='0028_finance_reports'"
            )
    finally:
        for e in engines:
            e.dispose()
        with owner.begin() as c:
            for name in names:
                if c.scalar(
                    text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:r)"),
                    {"r": name},
                ):
                    c.exec_driver_sql(f"DROP OWNED BY {name}")
                    c.exec_driver_sql(f"DROP ROLE {name}")


@pytest.mark.parametrize("origin_problem", ["expired", "rejected"])
def test_changed_destination_retires_ready_route_before_gps_rejection(
    migration_db, monkeypatch, origin_problem
):
    from contextlib import contextmanager
    from dataclasses import replace
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.models import User, Vehicle
    from app.models.road import RoadJourney
    from app.services import road_authority as road
    from app.services.road_queue import complete
    from app.services.serving_access import bind_actor
    from road_engine_tests.test_engine import network, prepare
    from scripts.provision_serving import provision as provision_api
    from scripts.provision_road_worker import provision as provision_native

    owner = migration_db
    command.upgrade(Config("alembic.ini"), "head")
    schema = owner.url.query["options"].split("=", 1)[1]
    names = ["changeapi_" + uuid4().hex[:20], "changeworker_" + uuid4().hex[:20]]
    password = token_urlsafe(32)
    engines = [
        create_engine(
            owner.url.set(username=name, password=password), hide_parameters=True
        )
        for name in names
    ]
    clock = [datetime.now(timezone.utc)]
    n = network()
    n.dataset = replace(
        n.dataset,
        source_at=clock[0] - timedelta(days=1),
        built_at=clock[0] - timedelta(seconds=1),
    )
    monkeypatch.setattr(
        road, "runtime", SimpleNamespace(network=n, release_id="fixture-v1")
    )
    monkeypatch.setattr(road, "utcnow", lambda: clock[0])

    @contextmanager
    def api_session(purpose):
        with Session(engines[0]) as db:
            bind_actor(db, "u", purpose)
            yield db

    def capture(sequence, lon, accuracy=3):
        with api_session("POST:/api/v1/routes/position") as db:
            return road.accept_fix(
                db,
                db.get(User, "u"),
                "v",
                "d",
                road.Fix(
                    "changed-gps-" + str(sequence),
                    sequence,
                    clock[0],
                    road.Point(lon, 21.18),
                    accuracy,
                ),
            )

    destination = {"lat": 21.18, "lng": 72.822}
    try:
        with owner.begin() as c:
            _seed_operational(c, nullable=False)
            c.exec_driver_sql("UPDATE vehicles SET routing_profile='motor_scooter'")
            for name in names:
                c.exec_driver_sql(
                    f"CREATE ROLE {name} LOGIN NOINHERIT PASSWORD %s", (password,)
                )
            for provision, name in (
                (provision_api, names[0]),
                (provision_native, names[1]),
            ):
                provision(
                    c,
                    name,
                    expected_database=owner.url.database,
                    expected_schema=schema,
                    expected_head="0028_finance_reports",
                    apply=True,
                )
        assert capture(0, 72.82)["accepted"]
        with api_session("POST:/api/v1/routes/journeys") as db:
            identifier = road.request_journey(
                db, db.get(User, "u"), "v", "d", [destination], preview=True
            ).id
        with engines[1].begin() as c:
            assert (
                c.scalar(text("SELECT road_claim('change-lease')"))["id"] == identifier
            )
        with Session(engines[1]) as db:
            assert complete(
                db,
                identifier,
                "change-lease",
                [prepare(n, calculated_at=clock[0])],
                None,
                now=clock[0],
            )
        for sequence, lon in enumerate((72.82020, 72.82027, 72.82034), 1):
            clock[0] += timedelta(seconds=1)
            assert capture(sequence, lon)["accepted"]
        with api_session("POST:/api/v1/routes/score") as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            assert road.decision_context(db, db.get(Vehicle, "v"), destination)
        if origin_problem == "expired":
            clock[0] += timedelta(seconds=6)
        else:
            clock[0] += timedelta(seconds=1)
            assert not capture(4, 72.82035, None)["accepted"]
        with api_session("POST:/api/v1/routes/journeys") as db:
            with pytest.raises(HTTPException) as identical:
                road.request_journey(
                    db, db.get(User, "u"), "v", "d", [destination], preview=True
                )
            assert identical.value.detail == "gps_fix_required"
            assert db.get(RoadJourney, identifier).state == "ready"
        with api_session("POST:/api/v1/routes/journeys") as db:
            with pytest.raises(HTTPException) as changed:
                road.request_journey(
                    db,
                    db.get(User, "u"),
                    "v",
                    "d",
                    [{"lat": 21.18, "lng": 72.823}],
                    preview=True,
                )
            assert changed.value.status_code == 409
            assert changed.value.detail == "gps_fix_required"
        for sequence, lon in enumerate((72.82041, 72.82048, 72.82055), 5):
            clock[0] += timedelta(seconds=1)
            assert capture(sequence, lon)["accepted"]
        with api_session("GET:/api/v1/routes/journeys/" + identifier) as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            status = road.journey_status(db, db.get(User, "u"), identifier)
        with api_session("POST:/api/v1/routes/score") as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            context = road.decision_context(db, db.get(Vehicle, "v"), destination)
        assert (status["state"], bool(status["distance_evidence"]), bool(context)) == (
            "superseded",
            False,
            False,
        )
        with api_session("POST:/api/v1/routes/journeys") as db:
            replacement = road.request_journey(
                db, db.get(User, "u"), "v", "d", [destination], preview=True
            )
            assert replacement.id != identifier and replacement.state == "pending"
    finally:
        for engine in engines:
            engine.dispose()
        with owner.begin() as c:
            for name in names:
                if c.scalar(
                    text("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname=:role)"),
                    {"role": name},
                ):
                    c.exec_driver_sql(f"DROP OWNED BY {name}")
                    c.exec_driver_sql(f"DROP ROLE {name}")
