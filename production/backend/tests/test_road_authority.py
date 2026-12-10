"""Server journey authority around the unchanged, separately qualified engine."""

from datetime import datetime, timedelta, timezone
import pytest

from app.services.external_context import external_context
from test_prediction_supervisor import seed_window


def test_google_process_cache_is_never_road_authority():
    origin, destination = {"lat": 21.18, "lng": 72.82}, {"lat": 21.19, "lng": 72.83}
    key = (21.18, 72.82, 21.19, 72.83)
    external_context._decision_directions_cache[key] = {
        "source": "google_directions",
        "distance_km": 1,
        "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat(),
    }
    assert external_context.cached_decision_directions(origin, destination) is None


def test_unqualified_provider_outcome_cannot_train_eta(db_session, monkeypatch):
    from app.models import Trip
    from app.services.trip_outcome import update_personal_factor_from_trip

    now, vehicle, _, _, driver, _ = seed_window(db_session)
    trip = Trip(
        vehicle_id=vehicle.id,
        driver_id=driver.id,
        started_at=now - timedelta(minutes=10),
        ended_at=now,
    )
    db_session.add(trip)
    db_session.flush()
    before = driver.personal_factor
    result = update_personal_factor_from_trip(db_session, trip, google_eta_min=5)
    assert result["status"] == "skipped"
    assert driver.personal_factor == before


def test_journey_generation_coalesces_and_destination_change_withdraws(
    db_session, monkeypatch
):
    from app.services import road_authority as road
    from types import SimpleNamespace
    from road_engine_tests.test_engine import network, NOW

    now, vehicle, _, _, driver, user = seed_window(
        db_session, now=NOW.replace(tzinfo=None)
    )
    vehicle.routing_profile = "motor_scooter"
    db_session.commit()
    monkeypatch.setattr(
        road, "runtime", SimpleNamespace(network=network(), release_id="fixture-v1")
    )
    monkeypatch.setattr(road, "utcnow", lambda: NOW)
    road.accept_fix(
        db_session,
        user,
        vehicle.id,
        driver.id,
        road.Fix(
            "gps-1", 1, now.replace(tzinfo=timezone.utc), road.Point(72.82, 21.18), 3
        ),
    )
    a = road.request_journey(
        db_session,
        user,
        vehicle.id,
        driver.id,
        [{"lat": 21.18, "lng": 72.822}],
        preview=True,
    )
    b = road.request_journey(
        db_session,
        user,
        vehicle.id,
        driver.id,
        [{"lat": 21.18, "lng": 72.822}],
        preview=True,
    )
    assert a.id == b.id
    c = road.request_journey(
        db_session,
        user,
        vehicle.id,
        driver.id,
        [{"lat": 21.18, "lng": 72.823}],
        preview=True,
    )
    assert c.id != a.id
    assert road.journey_status(db_session, user, a.id)["state"] == "superseded"
    assert road.journey_status(db_session, user, c.id)["state"] == "pending"


@pytest.fixture
def journey(db_session, monkeypatch):
    from types import SimpleNamespace
    from app.services import road_authority as road
    from road_engine_tests.test_engine import network, NOW, prepare

    now, vehicle, _, _, driver, user = seed_window(
        db_session, now=NOW.replace(tzinfo=None)
    )
    vehicle.routing_profile = "motor_scooter"
    db_session.commit()
    monkeypatch.setattr(
        road, "runtime", SimpleNamespace(network=network(), release_id="fixture-v1")
    )
    clock = [NOW]
    monkeypatch.setattr(road, "utcnow", lambda: clock[0])
    road.accept_fix(
        db_session,
        user,
        vehicle.id,
        driver.id,
        road.Fix("initial", 0, NOW, road.Point(72.82, 21.18), 3),
    )
    j = road.request_journey(
        db_session,
        user,
        vehicle.id,
        driver.id,
        [{"lat": 21.18, "lng": 72.822}],
        preview=True,
    )
    return road, j, vehicle, driver, user, clock, prepare()


def test_worker_completion_cannot_restore_changed_generation(db_session, journey):
    road, j, v, d, u, clock, r = journey
    from app.services import road_queue

    claim = road_queue.claim(db_session, "worker-1", now=clock[0])
    assert claim["id"] == j.id
    road.request_journey(
        db_session, u, v.id, d.id, [{"lat": 21.18, "lng": 72.823}], preview=True
    )
    assert not road_queue.complete(
        db_session, j.id, "worker-1", [r], None, now=clock[0]
    )
    assert road.journey_status(db_session, u, j.id)["state"] == "superseded"


def test_expired_ready_route_and_fix_cannot_regain_authority(db_session, journey):
    road, j, v, d, u, clock, r = journey
    from app.services import road_queue
    from app.services.serving_access import ServingScope

    road_queue.claim(db_session, "worker-1", now=clock[0])
    assert road_queue.complete(db_session, j.id, "worker-1", [r], None, now=clock[0])
    db_session.info["serving_scope"] = ServingScope(actor=u.id)
    for i, lon in enumerate((72.82020, 72.82027, 72.82034), 1):
        clock[0] += timedelta(seconds=1)
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix("moving-" + str(i), i, clock[0], road.Point(lon, 21.18), 3),
        )
    context = road.decision_context(db_session, v, {"lat": 21.18, "lng": 72.822})
    assert context and context["distance_km"] >= 0.208
    clock[0] += timedelta(seconds=5)
    assert road.decision_context(db_session, v, {"lat": 21.18, "lng": 72.822}) is None
    assert road.journey_status(db_session, u, j.id)["distance_evidence"] is None


@pytest.mark.parametrize("origin_problem", ["expired", "rejected"])
def test_changed_destination_with_unusable_origin_cannot_revive_old_route(
    db_session, journey, origin_problem
):
    from fastapi import HTTPException
    from app.models import Trip, User
    from app.services import road_queue
    from app.services.serving_access import ServingScope

    road, j, v, d, u, clock, route = journey
    destination = {"lat": 21.18, "lng": 72.822}
    road_queue.claim(db_session, "change-lease", now=clock[0])
    assert road_queue.complete(
        db_session, j.id, "change-lease", [route], None, now=clock[0]
    )
    db_session.info["serving_scope"] = ServingScope(actor=u.id)
    for sequence, lon in enumerate((72.82020, 72.82027, 72.82034), 1):
        clock[0] += timedelta(seconds=1)
        assert road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "before-change-" + str(sequence),
                sequence,
                clock[0],
                road.Point(lon, 21.18),
                3,
            ),
        )["accepted"]
    assert road.decision_context(db_session, v, destination)
    other_user = User(
        email="other-changed-route@example.test",
        full_name="Other operator",
        role="fleet_operator",
        fleet_id=v.fleet_id,
    )
    trip = Trip(
        vehicle_id=v.id,
        driver_id=d.id,
        started_at=clock[0].replace(tzinfo=None),
        dest_lat=21.18,
        dest_lng=72.822,
    )
    db_session.add_all([other_user, trip])
    db_session.commit()
    other = road.request_journey(
        db_session, other_user, v.id, d.id, [destination], trip_id=trip.id
    )
    assert road.decision_context(db_session, v, destination)
    if origin_problem == "expired":
        clock[0] += timedelta(seconds=6)
    else:
        clock[0] += timedelta(seconds=1)
        assert not road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix("rejected-change", 4, clock[0], road.Point(72.82035, 21.18), None),
        )["accepted"]

    # An identical request has not changed intent and must not retire A.
    with pytest.raises(HTTPException) as identical:
        road.request_journey(db_session, u, v.id, d.id, [destination], preview=True)
    assert identical.value.detail == "gps_fix_required"
    assert j.state == "ready"
    with pytest.raises(HTTPException) as changed:
        road.request_journey(
            db_session,
            u,
            v.id,
            d.id,
            [{"lat": 21.18, "lng": 72.823}],
            preview=True,
        )
    assert changed.value.status_code == 409
    assert changed.value.detail == "gps_fix_required"
    for sequence, lon in enumerate((72.82041, 72.82048, 72.82055), 5):
        clock[0] += timedelta(seconds=1)
        assert road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "after-change-" + str(sequence),
                sequence,
                clock[0],
                road.Point(lon, 21.18),
                3,
            ),
        )["accepted"]

    status = road.journey_status(db_session, u, j.id)
    assert (
        status["state"],
        bool(status["distance_evidence"]),
        bool(road.decision_context(db_session, v, destination)),
    ) == ("superseded", False, False)
    assert other.state == "pending" and road.current(db_session, other) is None
    replacement = road.request_journey(
        db_session, u, v.id, d.id, [destination], preview=True
    )
    assert replacement.id != j.id and replacement.state == "pending"
    assert road.journey_status(db_session, u, j.id)["state"] == "superseded"
    assert other.state == "pending"


def test_fault_and_durable_replay_withdraw_existing_positive(db_session, journey):
    road, j, v, d, u, clock, r = journey
    from app.services import road_queue

    road_queue.claim(db_session, "worker-1", now=clock[0])
    road_queue.complete(db_session, j.id, "worker-1", [r], None, now=clock[0])
    for i, lon in enumerate((72.82020, 72.82027, 72.82034), 1):
        clock[0] += timedelta(seconds=1)
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix("moving-" + str(i), i, clock[0], road.Point(lon, 21.18), 3),
        )
    assert road.journey_status(db_session, u, j.id)["distance_evidence"]
    result = road.accept_fix(
        db_session,
        u,
        v.id,
        d.id,
        road.Fix("initial", 100, clock[0], road.Point(72.8204, 21.18), 3),
    )
    assert result["reason"] == "fix_replayed_or_out_of_order"
    assert road.journey_status(db_session, u, j.id)["distance_evidence"] is None
    v.safety_revision += 1
    v.safety_hold_reason = "reported_battery_fault"
    db_session.commit()
    assert road.journey_status(db_session, u, j.id)["reason"] == "vehicle_fault_hold"


def test_queue_lease_recovery_and_global_two_slot_limit(db_session, journey):
    road, j, v, d, u, clock, r = journey
    from app.models.road import RoadJourney
    from app.services import road_queue
    from uuid import uuid4

    for i in range(2):
        copy = RoadJourney(
            id=str(uuid4()),
            actor_id=u.id,
            vehicle_id=v.id,
            driver_id=d.id,
            fleet_id=v.fleet_id,
            binding=j.binding,
            binding_hash=j.binding_hash,
            state="pending",
            created_at=j.created_at,
            expires_at=j.expires_at,
            routes=[],
            match_state={},
            attempts=0,
            leg=0,
            revision=0,
        )
        db_session.add(copy)
    db_session.commit()
    assert road_queue.claim(db_session, "one", now=clock[0])
    assert road_queue.claim(db_session, "two", now=clock[0])
    assert road_queue.claim(db_session, "three", now=clock[0]) is None
    clock[0] += timedelta(seconds=31)
    recovered = road_queue.claim(db_session, "recovered", now=clock[0])
    assert recovered and recovered["attempts"] == 2


@pytest.mark.parametrize("state,age,attempts,lease_seconds", [
    ("pending", 120, 0, None),
    ("leased", 121, 1, -1),
    ("leased", 121, 1, 10),
    ("leased", 10, 3, -1),
])
def test_reprepare_replaces_jobs_the_worker_cannot_claim(db_session, journey, state, age, attempts, lease_seconds):
    road, old, vehicle, driver, user, clock, _ = journey
    from app.services.road_queue import claim
    old.state, old.attempts = state, attempts
    old.created_at = road.naive(clock[0] - timedelta(seconds=age))
    old.lease_until = road.naive(clock[0] + timedelta(seconds=lease_seconds)) if lease_seconds else None
    db_session.commit()
    replacement = road.request_journey(db_session, user, vehicle.id, driver.id, old.binding["waypoints"], preview=True)
    assert replacement.id != old.id
    assert old.state == "superseded" and old.distance is None
    assert claim(db_session, "recovered-generation", now=clock[0])["id"] == replacement.id


def test_reprepare_preserves_an_active_worker_lease(db_session, journey):
    road, old, vehicle, driver, user, clock, _ = journey
    old.state, old.attempts = "leased", 3
    old.created_at = road.naive(clock[0] - timedelta(seconds=10))
    old.lease_until = road.naive(clock[0] + timedelta(seconds=10))
    db_session.commit()
    assert road.request_journey(db_session, user, vehicle.id, driver.id, old.binding["waypoints"], preview=True).id == old.id


def test_replacement_reuses_its_own_slot_in_a_full_tenant_queue(db_session, journey):
    road, old, vehicle, driver, user, clock, _ = journey
    from app.models.road import RoadJourney
    from uuid import uuid4
    old.created_at = road.naive(clock[0] - timedelta(minutes=3))
    for _ in range(99):
        db_session.add(RoadJourney(id=str(uuid4()), actor_id=user.id, vehicle_id=vehicle.id,
            driver_id=driver.id, fleet_id=vehicle.fleet_id, binding=old.binding,
            binding_hash=old.binding_hash, state="pending", created_at=old.created_at,
            expires_at=old.expires_at, routes=[], match_state={}, attempts=0, leg=0, revision=0))
    db_session.commit()
    replacement = road.request_journey(db_session, user, vehicle.id, driver.id, old.binding["waypoints"], preview=True)
    assert replacement.id != old.id and old.state == "superseded"
    assert db_session.query(RoadJourney).filter(RoadJourney.state == "pending").count() == 100


def test_rejected_fault_frame_emits_durable_minimal_invalidation(
    db_session, monkeypatch
):
    from app.services.telemetry_ingest import ingest_evify_payload
    from app.services.ws_manager import manager
    from app.services.operational_invalidation import wire, current
    from fastapi import HTTPException

    _, vehicle, _, _, driver, user = seed_window(db_session)
    events = []

    def capture(event, redis_url):
        db_session.expire_all()
        assert (
            db_session.get(type(vehicle), vehicle.id).safety_hold_reason
            == "reported_battery_fault"
        )
        events.append(wire(event))

    monkeypatch.setattr(manager, "schedule_operational_invalidation", capture)
    with pytest.raises(HTTPException):
        ingest_evify_payload(
            db_session,
            {"RegNo": vehicle.vehicle_code, "bms_fault_active": True},
            user=user,
        )
    assert len(events) == 1
    event = events[0]
    assert (
        event["invalidate"] is True
        and event["safety_revision"] == 1
        and event["driver_id"] == driver.id
    )
    assert (
        not {"lat", "lng", "soc", "fleet_id", "range_lower_km", "decision_authorized"}
        & event.keys()
    )
    assert current(db_session, user=user)[0]["safety_revision"] == 1


def test_provider_exception_and_success_transport_logs_redact_secret(
    db_session, monkeypatch, caplog
):
    import logging
    from app.services.external_context import external_context

    sentinel = "DO_NOT_LOG_SENTINEL_CREDENTIAL"
    monkeypatch.setattr(external_context.settings, "google_maps_api_key", sentinel)

    class BrokenClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, *args, **kwargs):
            raise RuntimeError("https://maps.googleapis.com/?key=" + sentinel)

    monkeypatch.setattr("app.services.external_context.httpx.Client", BrokenClient)
    caplog.set_level(logging.INFO)
    logging.getLogger("httpx").info(
        "HTTP Request: GET https://provider.invalid/?key=%s", sentinel
    )
    result = external_context._fetch_elevation(
        {"lat": 21.18, "lng": 72.82}, {"lat": 21.18, "lng": 72.822}
    )
    assert sentinel not in json_repr(result) + caplog.text


def json_repr(value):
    import json

    return json.dumps(value)


def test_scope_round_trip_cannot_reactivate_old_generation(db_session, journey):
    road, j, v, d, u, clock, r = journey
    assert road.current(db_session, j) is None
    original = u.role
    u.role = "finance_partner"
    db_session.commit()
    u.role = original
    db_session.commit()
    assert road.current(db_session, j) == "scope_changed"


def test_preview_scope_cannot_supersede_other_actors_trip(db_session, journey):
    from app.models import Trip, User

    road, j, v, d, u, clock, r = journey
    trip = Trip(
        vehicle_id=v.id,
        driver_id=d.id,
        started_at=clock[0].replace(tzinfo=None),
        dest_lat=21.18,
        dest_lng=72.822,
    )
    other = User(
        email="other-road@example.test",
        full_name="Other operator",
        role="fleet_operator",
        fleet_id=v.fleet_id,
    )
    db_session.add_all([trip, other])
    db_session.commit()
    actual = road.request_journey(
        db_session, other, v.id, d.id, [{"lat": 21.18, "lng": 72.822}], trip_id=trip.id
    )
    road.request_journey(
        db_session, u, v.id, d.id, [{"lat": 21.18, "lng": 72.823}], preview=True
    )
    assert road.current(db_session, actual) is None
    assert actual.state == "pending"
    with pytest.raises(Exception):
        road.journey_status(db_session, u, actual.id)


def test_road_http_rejects_caller_manifest_without_echoing_input(db_session, journey):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.routers.road import router
    from app.database import get_db
    from app.services.auth import get_current_user

    road, j, v, d, u, clock, r = journey
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_user] = lambda: u
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/journeys",
            json={
                "vehicle_id": v.id,
                "driver_id": d.id,
                "waypoints": [{"lat": 21.18, "lng": 72.822}],
                "preview": True,
                "manifest": "PRIVATE_SENTINEL_BODY",
            },
        )
    assert response.status_code == 422
    assert "PRIVATE_SENTINEL_BODY" not in response.text and "21.18" not in response.text
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "case",
    [
        "missing_accuracy",
        "poor_accuracy",
        "future",
        "stale",
        "off_route",
        "reverse",
        "out_of_order",
    ],
)
def test_unusable_new_fix_withdraws_a_previous_positive(db_session, journey, case):
    from app.services import road_queue

    road, j, v, d, u, clock, r = journey
    road_queue.claim(db_session, "lease", now=clock[0])
    road_queue.complete(db_session, j.id, "lease", [r], None, now=clock[0])
    for i, lon in enumerate((72.82020, 72.82027, 72.82034), 1):
        clock[0] += timedelta(seconds=1)
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix("before-" + str(i), i, clock[0], road.Point(lon, 21.18), 3),
        )
    assert road.journey_status(db_session, u, j.id)["distance_evidence"]
    clock[0] += timedelta(seconds=1)
    captured = clock[0]
    point = road.Point(72.82042, 21.18)
    accuracy = 3
    sequence = 4
    if case == "missing_accuracy":
        accuracy = None
    if case == "poor_accuracy":
        accuracy = 30
    if case == "future":
        captured += timedelta(microseconds=1)
    if case == "stale":
        captured -= timedelta(seconds=5)
    if case == "off_route":
        point = road.Point(72.82042, 21.181)
    if case == "reverse":
        point = road.Point(72.82001, 21.18)
    if case == "out_of_order":
        sequence = 2
    road.accept_fix(
        db_session,
        u,
        v.id,
        d.id,
        road.Fix("unusable", sequence, captured, point, accuracy),
    )
    assert road.journey_status(db_session, u, j.id)["distance_evidence"] is None


def test_two_directed_legs_advance_only_at_actual_pickup(db_session, journey):
    from road_engine_tests.test_engine import encode, prepare
    from app.road_engine.prepare import TerminalContext
    from app.services import road_queue

    road, j, v, d, u, clock, r = journey
    n = road.runtime.network
    shape = encode(((72.822, 21.18), (72.821, 21.18), (72.82, 21.18)))
    trace = {
        "shape": shape,
        "admins": [{"country_code": "IN", "state_code": "GJ"}],
        "edges": [
            {
                "id": 200,
                "way_id": 10,
                "begin_shape_index": 0,
                "end_shape_index": 1,
                "length": 0.104,
                "drive_on_right": False,
                "end_node": {"admin_index": 0, "time_zone": "Asia/Kolkata"},
            },
            {
                "id": 201,
                "way_id": 10,
                "begin_shape_index": 1,
                "end_shape_index": 2,
                "length": 0.104,
                "drive_on_right": False,
                "end_node": {"admin_index": 0},
            },
        ],
    }
    r2 = prepare(
        trace=trace,
        route_shape=shape,
        origin=road.Point(72.822, 21.18),
        destination=road.Point(72.82, 21.18),
        terminal=TerminalContext(
            road.Point(72.82, 21.18),
            "IN",
            "GJ",
            False,
            "Asia/Kolkata",
            n.dataset.admin_sha256,
            n.dataset.timezone_sha256,
            "verified_polygon_contains",
        ),
    )
    j = road.request_journey(
        db_session,
        u,
        v.id,
        d.id,
        [{"lat": 21.18, "lng": 72.822}, {"lat": 21.18, "lng": 72.82}],
        preview=True,
    )
    road_queue.claim(db_session, "two", now=clock[0])
    assert road_queue.complete(db_session, j.id, "two", [r, r2], None, now=clock[0])
    for sequence, lon in enumerate(
        (
            72.8202,
            72.82027,
            72.82034,
            72.8206,
            72.8208,
            72.821,
            72.8212,
            72.8214,
            72.8216,
            72.8218,
            72.8219,
            72.82198,
        ),
        1,
    ):
        clock[0] += timedelta(seconds=1)
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "two-" + str(sequence), sequence, clock[0], road.Point(lon, 21.18), 2
            ),
        )
        if sequence < 10:
            assert j.leg == 0
    assert j.leg == 1 and j.distance is None
    for sequence, lon in enumerate((72.82194, 72.82186, 72.82178), 13):
        clock[0] += timedelta(seconds=1)
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "two-" + str(sequence), sequence, clock[0], road.Point(lon, 21.18), 2
            ),
        )
    assert j.distance and j.leg == 1


def test_fix_identity_cannot_reappear_after_matcher_recent_window(db_session, journey):
    road, j, v, d, u, clock, r = journey
    for sequence in range(1, 73):
        clock[0] += timedelta(seconds=1)
        assert road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "long-" + str(sequence),
                sequence,
                clock[0],
                road.Point(72.8202, 21.18),
                3,
            ),
        )["accepted"]
    clock[0] += timedelta(seconds=1)
    result = road.accept_fix(
        db_session,
        u,
        v.id,
        d.id,
        road.Fix("initial", 100, clock[0], road.Point(72.8203, 21.18), 3),
    )
    assert (
        result["accepted"] is False
        and result["reason"] == "fix_replayed_or_out_of_order"
    )


def _blocked_native(pipe, folder):
    import time

    pipe.send({"ready": True})
    pipe.recv()
    time.sleep(30)


def test_native_deadline_terminates_real_child_process():
    from app.workers.road import NativeProcess

    with NativeProcess("unused", _target=_blocked_native, startup_seconds=10) as native:
        result = native.solve(
            {"lat": 21.18, "lng": 72.82},
            {"lat": 21.18, "lng": 72.822},
            "motor_scooter",
            timeout_seconds=0.05,
        )
        assert result.reason == "native_solve_deadline"
        assert native.process.is_alive() is False


def test_later_native_transport_failure_releases_only_its_current_job(monkeypatch):
    from types import SimpleNamespace
    from app.workers import road as worker

    binding = {"origin": {"lat": 21, "lng": 72}, "waypoints": [{"lat": 21.1, "lng": 72.1}], "scope": {"profile": "motor_scooter"}}
    jobs = iter([{"id": "first", "binding": binding}, {"id": "second", "binding": binding}])
    completed = []
    alive = True
    solves = 0

    def solve(*args):
        nonlocal solves
        solves += 1
        if solves == 2:
            raise OSError("private native transport detail must not enter a reason")
        return "first-route"

    def close():
        nonlocal alive
        alive = False

    monkeypatch.setattr(worker, "claim", lambda db, token: next(jobs))
    monkeypatch.setattr(worker, "complete", lambda db, job, token, routes, reason: completed.append((job, token, routes, reason)))
    native = SimpleNamespace(process=SimpleNamespace(is_alive=lambda: alive), solve=solve, close=close)
    assert worker.run_once(None, native)
    assert worker.run_once(None, native)
    assert [(job, routes, reason) for job, _, routes, reason in completed] == [
        ("first", ["first-route"], None), ("second", [], "native_runtime_unavailable")]
    assert completed[0][1] != completed[1][1]
    assert worker.run_once(None, native) is False


def test_authenticated_invalidation_push_filters_private_fields_and_rechecks_scope(
    db_session, monkeypatch
):
    import asyncio
    from sqlalchemy.orm import sessionmaker
    from app.services.ws_manager import ConnectionManager, ConnectionScope

    _, v, _, _, d, u = seed_window(db_session)
    monkeypatch.setattr(
        "app.services.ws_manager.SessionLocal", sessionmaker(bind=db_session.get_bind())
    )
    frames = []

    class Socket:
        async def accept(self, **kwargs):
            pass

        async def send_json(self, frame):
            frames.append(frame)

    async def run():
        manager = ConnectionManager()
        socket = Socket()
        await manager.connect(socket, ConnectionScope.for_user(u))
        event = dict(
            vehicle_id=v.id,
            driver_id=d.id,
            fleet_id=v.fleet_id,
            safety_revision=1,
            reason="battery_fault_requires_review",
            invalidate=True,
            version=1,
            source_observed_at=None,
            delivery_kind="durable_latch_publish",
            private_budget="SENTINEL",
            time_provenance={"private_budget": "SENTINEL"},
        )
        await manager.broadcast_operational_invalidation(event)
        assert len(frames) == 1 and frames[0]["type"] == "operational_invalidation"
        assert "SENTINEL" not in json_repr(frames)
        u.is_active = False
        db_session.commit()
        await manager.broadcast_operational_invalidation(event)
        assert len(frames) == 1

    asyncio.run(run())


def test_authenticated_ws_fault_delivery_without_healthy_telemetry(
    db_session, monkeypatch
):
    """Local ASGI transport timing; hosted TCP/Redis/device qualification is separate."""
    import os, time, json
    from pathlib import Path
    from concurrent.futures import ThreadPoolExecutor
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from app.routers import ws
    from app.services import ws_manager
    from app.services.auth import create_access_token
    from app.services.telemetry_ingest import ingest_evify_payload
    from app.models import User, Telemetry

    _, v, _, _, _, u = seed_window(db_session)
    factory = sessionmaker(bind=db_session.get_bind())
    manager = ws_manager.ConnectionManager()
    monkeypatch.setattr(ws, "SessionLocal", factory)
    monkeypatch.setattr(ws_manager, "SessionLocal", factory)
    monkeypatch.setattr(ws, "manager", manager)
    monkeypatch.setattr(ws_manager, "manager", manager)
    monkeypatch.setattr(external_context.settings, "redis_url", None)
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "redis_url", None)
    app = FastAPI()
    app.include_router(ws.router)

    @app.post("/fault")
    def fault(sample: int):
        with factory() as db:
            ingest_evify_payload(
                db,
                {
                    "RegNo": v.vehicle_code,
                    "eventTime": datetime.now(timezone.utc).isoformat(),
                    "bms_fault_active": True,
                },
                user=db.get(User, u.id),
            )

    ticket = create_access_token({"sub": u.id, "purpose": "ws_live_map"})
    elapsed = []
    source_latencies = []
    revisions = []
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        with TestClient(app) as client:
            with client.websocket_connect(
                "/ws/live-map",
                subprotocols=["trickee.live.v1", "trickee.ticket." + ticket],
            ) as connection:
                assert connection.receive_json()["type"] == "live_map"

                def receive_event():
                    while True:
                        frame = connection.receive_json()
                        if frame["type"] == "operational_invalidation":
                            return frame["data"]

                for sample in range(100):
                    start = time.perf_counter()
                    future = pool.submit(receive_event)
                    assert (
                        client.post("/fault", params={"sample": sample}).status_code
                        == 422
                    )
                    event = future.result(timeout=2)
                    elapsed.append((time.perf_counter() - start) * 1000)
                    assert event["invalidate"] is True
                    assert event["delivery_kind"] == "durable_latch_publish"
                    revisions.append(event["safety_revision"])
                    accepted = datetime.fromisoformat(
                        event["accepted_at"].replace("Z", "+00:00")
                    )
                    published = datetime.fromisoformat(
                        event["published_at"].replace("Z", "+00:00")
                    )
                    source_latencies.append(
                        (published - accepted).total_seconds() * 1000
                    )
        assert revisions == list(range(1, 101))
        assert (
            db_session.query(Telemetry).filter(Telemetry.vehicle_id == v.id).count()
            == 20
        )
        ordered = sorted(elapsed)
        p90 = ordered[89]
        p95 = ordered[94]
        assert p90 <= 100 and p95 <= 200
        if os.environ.get("ROAD_QA_METRICS_FILE"):
            Path(os.environ["ROAD_QA_METRICS_FILE"]).write_text(
                json.dumps(
                    {
                        "samples": 100,
                        "provenance": "synthetic_fault_observations__authenticated_local_asgi_websocket__no_tcp_redis_device",
                        "client_elapsed_clock": "same_test_process_perf_counter",
                        "accepted_publish_clocks": "same_local_SQLite_application_UTC",
                        "source_clock": "reported_bms_unverified",
                        "client_p90_ms": p90,
                        "client_p95_ms": p95,
                        "client_max_ms": max(elapsed),
                        "accept_to_publish_p95_ms": sorted(source_latencies)[94],
                    },
                    indent=2,
                )
            )
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def test_worker_provisioning_cli_closes_configuration_errors(monkeypatch):
    import os, subprocess, sys

    environment = dict(os.environ)
    environment["SERVING_DDL_DATABASE_URL"] = "PRIVATE_INVALID_CONFIGURATION_SENTINEL"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.provision_road_worker",
            "--login",
            "road_qa",
            "--database",
            "synthetic",
            "--schema",
            "synthetic",
            "--head",
            "0027_road_authority",
        ],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert result.stderr == ""
    assert result.stdout.strip() == '{"state": "road_worker_provision_unavailable"}'


def test_clearance_snapshot_keeps_revision_and_original_source_time(db_session):
    from app.models import VehicleSafetyFaultEvent
    from app.services.operational_invalidation import current, wire

    now, vehicle, _, _, _, user = seed_window(db_session)
    observed = now - timedelta(days=1)
    vehicle.safety_revision = 2
    vehicle.safety_hold_reason = None
    vehicle.safety_reviewed_at = now
    db_session.add(
        VehicleSafetyFaultEvent(
            vehicle_id=vehicle.id,
            observation_key="historical-fault",
            observed_at=observed,
            latched_at=now - timedelta(minutes=10),
            reason="reported_battery_fault",
        )
    )
    db_session.commit()
    first = wire(current(db_session, user=user)[0])
    second = wire(current(db_session, user=user)[0])
    assert first == second
    assert first["safety_revision"] == 2
    assert first["reason"] == "current_status_required"
    assert first["delivery_kind"] == "snapshot_replay"
    assert first["published_at"] is None
    assert first["accepted_at"] == now.isoformat() + "Z"
    assert first["source_observed_at"] == observed.isoformat() + "Z"
    assert first["time_provenance"]["source_observed_at"] == "reported_bms_unverified"


@pytest.mark.parametrize("negative", ["missing_accuracy", "future", "stale"])
def test_rejected_capture_fences_delayed_lower_sequence(db_session, journey, negative):
    from fastapi import HTTPException
    from app.services import road_queue

    road, j, v, d, u, clock, route = journey
    road_queue.claim(db_session, "fence", now=clock[0])
    assert road_queue.complete(db_session, j.id, "fence", [route], None, now=clock[0])
    for sequence, lon in enumerate((72.82020, 72.82027, 72.82034), 1):
        clock[0] += timedelta(seconds=1)
        assert road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "before-" + str(sequence), sequence, clock[0], road.Point(lon, 21.18), 3
            ),
        )["accepted"]
    assert road.journey_status(db_session, u, j.id)["distance_evidence"]
    clock[0] += timedelta(seconds=1)
    captured = clock[0] + timedelta(
        seconds=30 if negative == "future" else -30 if negative == "stale" else 0
    )
    assert (
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "unusable-capture",
                10,
                captured,
                road.Point(72.82035, 21.18),
                None if negative == "missing_accuracy" else 3,
            ),
        )["accepted"]
        is False
    )
    delayed = road.accept_fix(
        db_session,
        u,
        v.id,
        d.id,
        road.Fix(
            "delayed-capture",
            9,
            clock[0] - timedelta(milliseconds=100),
            road.Point(72.8204, 21.18),
            3,
        ),
    )
    assert delayed["accepted"] is False
    assert delayed["reason"] == "fix_replayed_or_out_of_order"
    with pytest.raises(HTTPException) as refused:
        road.request_journey(
            db_session, u, v.id, d.id, [{"lat": 21.18, "lng": 72.822}], preview=True
        )
    assert refused.value.detail == "gps_fix_required"
    for sequence, lon in enumerate((72.82041, 72.82048, 72.82055), 11):
        clock[0] += timedelta(seconds=1)
        assert road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix(
                "recovery-" + str(sequence),
                sequence,
                clock[0],
                road.Point(lon, 21.18),
                3,
            ),
        )["accepted"]
        assert bool(road.journey_status(db_session, u, j.id)["distance_evidence"]) is (
            sequence == 13
        )
    clock[0] += timedelta(seconds=1)
    assert (
        road.accept_fix(
            db_session,
            u,
            v.id,
            d.id,
            road.Fix("unusable-capture", 100, clock[0], road.Point(72.8206, 21.18), 3),
        )["reason"]
        == "fix_replayed_or_out_of_order"
    )


def test_restarted_readiness_releases_retired_cycles():
    import subprocess
    import sys
    import textwrap

    # GC state is process-wide; this must not change the suite's frozen heap.
    program = textwrap.dedent("""
        import gc
        import weakref
        from app.services.decision_runtime import prepare_memory

        prepare_memory()
        class RetiredContext:
            pass
        retired = RetiredContext()
        retired.cycle = retired
        gc.collect()
        reference = weakref.ref(retired)
        del retired
        assert reference() is not None
        prepare_memory()
        assert reference() is None, 'retired context survived restarted readiness'
    """)
    result = subprocess.run(
        [sys.executable, "-c", program], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stderr


def test_subject_batches_fresh_identity_reads_with_assignment_and_revocation(db_session,journey):
    from sqlalchemy import event,update
    from app.models import User
    from fastapi import HTTPException
    road,j,v,d,u,clock,r=journey
    vehicle_id,driver_id,user_id=v.id,d.id,u.id
    reads=[]
    def observe(c,cursor,sql,params,context,many):
        if sql.lstrip().upper().startswith("SELECT"):reads.append(sql)
    bind=db_session.get_bind();event.listen(bind,"before_cursor_execute",observe)
    try:
        subject=road.subject(db_session,u,vehicle_id,driver_id)
        assert (subject[0].id,subject[1].id,subject[2].id)==(user_id,vehicle_id,driver_id)
        assert len(reads)<=3,"Subject snapshot plus both assignment checks exceed the realtime SQL round-trip budget"
        db_session.execute(update(User).where(User.id==user_id).values(is_active=False).execution_options(synchronize_session=False))
        with pytest.raises(HTTPException) as error:road.subject(db_session,u,vehicle_id,driver_id)
        assert error.value.status_code==403
    finally:event.remove(bind,"before_cursor_execute",observe)
