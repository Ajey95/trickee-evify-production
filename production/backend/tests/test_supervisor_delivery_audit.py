import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.models import ChargingDecisionRecord, NotificationPersonalizationLog, NudgeEvent, OrderAssignmentDecision, User, Vehicle, VehicleSafetyFaultEvent
from app.services.auth import get_current_user
from app.services.prediction_supervisor import timestamp, utcnow
from test_prediction_supervisor import seed_window
from test_supervisor_review_regressions import _order, decision_client as decision_client, set_verified_soc, verified_window as verified_window
from test_voice_pilot_postgres_migration import migration_db as migration_db


def test_successful_http_delivery_finalizes_assignment_audit(db_session, decision_client):
    client, vehicle, driver = decision_client
    response = client.post("/api/v1/intelligence/orders/assign", json={
        "available_drivers": [{"driver_id": driver.id, "vehicle_id": vehicle.id}],
        "order": _order("delivered-assignment"),
    })
    assert response.status_code == 200, response.text
    assert response.json()["data"]["decision_authorized"] is True
    record = db_session.get(OrderAssignmentDecision, response.json()["data"]["decision_record_id"])
    assert record.assigned_driver_id == driver.id
    assert record.outcome == "issued"
    assert record.result_payload["decision_authorized"] is True
    assert timestamp(record.result_payload["issued_at"]) < timestamp(record.result_payload["approval_expires_at"])


def abandon_response_body(path, payload):
    body = json.dumps(payload).encode()
    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "method": "POST", "path": path, "raw_path": path.encode(), "query_string": b"",
        "headers": [(b"content-type", b"application/json")], "scheme": "http",
        "server": ("testserver", 80), "client": ("disconnected", 5010),
        "root_path": "", "http_version": "1.1",
    }

    async def execute():
        received = False
        statuses = []
        response_body = []

        async def receive():
            nonlocal received
            if received:
                await asyncio.Event().wait()
            received = True
            return {"type": "http.request", "body": body}

        async def send(message):
            if message["type"] == "http.response.start":
                statuses.append(message["status"])
            else:
                response_body.append(message["body"])
                raise OSError("Fixture transport closed during response body")

        with pytest.raises(OSError, match="Fixture transport closed"):
            await app(scope, receive, send)
        assert statuses == [200]
        return json.loads(b"".join(response_body))["data"]

    return asyncio.run(execute())


def test_send_disconnect_leaves_assignment_history_non_authorizing(db_session, decision_client, monkeypatch):
    # Exercise an abort after an on-time response starts; a deadline rejection takes a different audit path.
    monkeypatch.setattr("app.services.decision_latency.perf_counter", lambda: 100.0)
    _, vehicle, driver = decision_client
    abandon_response_body("/api/v1/intelligence/orders/assign", {
        "available_drivers": [{"driver_id": driver.id, "vehicle_id": vehicle.id}],
        "order": _order("transport-failed"),
    })
    record = db_session.scalars(select(OrderAssignmentDecision).where(
        OrderAssignmentDecision.order_id == "transport-failed",
    )).one()
    assert record.outcome == "pending_delivery"
    assert not record.result_payload["decision_authorized"]
    assert record.assigned_driver_id is None


@pytest.mark.parametrize("disconnect", [False, True])
def test_low_soc_charging_stages_nested_route_until_delivered(
    db_session, decision_client, verified_window, monkeypatch, disconnect,
):
    client, vehicle, driver = decision_client
    set_verified_soc(db_session, verified_window, 24)
    monkeypatch.setattr("app.services.decision_latency.perf_counter", lambda: 100.0)
    path = "/api/v1/intelligence/charging/decision"
    request = {"driver": {"driver_id": driver.id, "vehicle_id": vehicle.id},
               "order": _order("mixed-delivery")}
    if disconnect:
        result = abandon_response_body(path, request)
    else:
        response = client.post(path, json=request)
        assert response.status_code == 200, response.text
        result = response.json()["data"]
    assert result["decision_authorized"] is False
    assert result["route_recommendation"]["decision_authorized"] is True

    record = db_session.get(ChargingDecisionRecord, result["decision_record_id"])
    assert record.result_payload["decision_authorized"] is False
    if disconnect:
        assert record.outcome == "pending_delivery"
        assert not record.result_payload.get("route_recommendation", {}).get("decision_authorized")
        assert db_session.query(NudgeEvent).filter_by(nudge_type="charging_decision").count() == 0
    else:
        assert record.outcome == "issued"
        assert record.result_payload["route_recommendation"]["decision_authorized"] is True
        assert timestamp(record.result_payload["issued_at"]) < timestamp(record.result_payload["approval_expires_at"])
        assert db_session.query(NudgeEvent).filter_by(nudge_type="charging_decision").count() == 1


@pytest.fixture
def postgres_safety_db(migration_db, monkeypatch):
    command.upgrade(Config("alembic.ini"), "0020_supervisor_safety_hardening")
    monkeypatch.setattr(get_settings(), "supervisor_model_cadence_seconds", 5)
    with Session(migration_db) as db:
        _, vehicle, _, _, driver, user = seed_window(db, historical_vehicle=True)
        yield migration_db, vehicle.id, driver.id, user.id


def test_concurrent_pg_fault_replay_increments_once(postgres_safety_db):
    from fastapi import HTTPException
    from app.services.telemetry_ingest import ingest_evify_payload

    engine, vehicle_id, _, user_id = postgres_safety_db
    with Session(engine) as db:
        code = db.get(Vehicle, vehicle_id).vehicle_code
    payload = {
        "RegNo": code, "bms_fault_active": True,
        "eventTime": "malformed source time", "bms_observed_at": utcnow().isoformat(),
    }
    start = Barrier(2)

    def submit():
        with Session(engine) as db:
            user = db.get(User, user_id)
            start.wait(timeout=5)
            with pytest.raises(HTTPException) as exc:
                ingest_evify_payload(db, payload, user=user)
            return exc.value.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: submit(), range(2))) == [422, 422]
    with Session(engine) as db:
        assert db.get(Vehicle, vehicle_id).safety_revision == 1
        assert db.query(VehicleSafetyFaultEvent).filter_by(vehicle_id=vehicle_id).count() == 1


def test_concurrent_pg_notification_retries_issue_once(postgres_safety_db):
    from fastapi.testclient import TestClient

    engine, vehicle_id, driver_id, user_id = postgres_safety_db
    gate = Barrier(2)

    def get_user():
        with Session(engine) as db:
            return db.get(User, user_id)

    def get_session():
        with Session(engine) as db:
            gate.wait(timeout=5)
            yield db

    app.dependency_overrides[get_current_user] = get_user
    app.dependency_overrides[get_db] = get_session
    body = {"driver_id": driver_id, "vehicle_id": vehicle_id, "alert_type": "driving_coaching",
            "severity": "low", "action": "Concurrent synthetic coaching"}

    def submit():
        response = client.post("/api/v1/notifications/personalize", json=body)
        assert response.status_code == 200, (response.text, response.headers.get("server-timing"))
        return response.json()["data"]["send"]

    try:
        # One started ASGI worker serves concurrent requests; creating a new
        # portal per request measures application construction inside the race.
        with TestClient(app) as client:
            with ThreadPoolExecutor(max_workers=2) as pool:
                assert sorted(pool.map(lambda _: submit(), range(2))) == [False, True]
    finally:
        app.dependency_overrides.clear()
    with Session(engine) as db:
        assert db.query(NotificationPersonalizationLog).filter_by(send=True).count() == 1


def test_fault_persisted_after_staging_is_announced_instead_of_issued(db_session, decision_client, monkeypatch):
    from sqlalchemy import event, update

    # Test the pre-delivery safety branch separately from the forced late-commit cases.
    monkeypatch.setattr("app.services.decision_latency.perf_counter", lambda: 100.0)

    client, vehicle, driver = decision_client
    vehicle_id = vehicle.id
    driver_id = driver.id

    def new_fault(_session):
        with db_session.get_bind().begin() as conn:
            conn.execute(update(Vehicle).where(Vehicle.id == vehicle_id).values(
                safety_hold_reason="reported_battery_fault", safety_revision=Vehicle.safety_revision + 1,
            ))

    event.listen(db_session, "after_commit", new_fault, once=True)
    response = client.post("/api/v1/intelligence/orders/assign", json={
        "available_drivers": [{"driver_id": driver_id, "vehicle_id": vehicle_id}],
        "order": _order("post-stage-fault"),
    })
    assert response.status_code == 503, response.text
    data = response.json()["data"]
    assert data is not None, (response.text, response.headers.get("server-timing"))
    assert data["mode"] == "fault"
    assert response.json()["data"]["decision_authorized"] is False
    record = db_session.scalars(select(OrderAssignmentDecision).where(OrderAssignmentDecision.order_id == "post-stage-fault")).one()
    assert record.assigned_driver_id is None and record.outcome == "pending_delivery"


def test_safety_ledger_refuses_downgrade_and_keeps_fault_key(postgres_safety_db):
    engine, vehicle_id, _, _ = postgres_safety_db
    now = utcnow()
    with Session(engine) as db:
        db.add(VehicleSafetyFaultEvent(vehicle_id=vehicle_id, observation_key="prior-fault",
                                     observed_at=now, latched_at=now, reason="reported_battery_fault"))
        db.commit()
    with pytest.raises(RuntimeError, match="removing fault identities"):
        command.downgrade(Config("alembic.ini"), "0019_voice_pilot_merge")
    with Session(engine) as db:
        assert db.get(VehicleSafetyFaultEvent, (vehicle_id, "prior-fault")) is not None


@pytest.mark.parametrize("persisted_after_review", [False, True], ids=["reviewed", "late-arrival"])
def test_pg_timestamp_only_fault_recovery_uses_stored_bms_observation(postgres_safety_db, persisted_after_review):
    from datetime import timedelta

    from app.models import Telemetry
    from app.services.telemetry_ingest import ingest_evify_payload

    engine, vehicle_id, _, user_id = postgres_safety_db
    with Session(engine) as db:
        vehicle = db.get(Vehicle, vehicle_id)
        user = db.get(User, user_id)
        original = db.scalars(
            select(Telemetry).where(Telemetry.vehicle_id == vehicle_id).order_by(Telemetry.recorded_at.desc()).limit(1)
        ).one()
        reviewed_at = utcnow() - timedelta(seconds=10)
        held_at = reviewed_at - timedelta(seconds=100)
        observed_at = held_at - timedelta(seconds=2)
        original.temp_max = 75
        original.recorded_at = observed_at + timedelta(milliseconds=100)
        original.input_quality = {**original.input_quality, "bms_observed_at": observed_at.isoformat() + "Z"}
        original.created_at = reviewed_at + timedelta(seconds=5) if persisted_after_review else held_at
        vehicle.safety_hold_at = held_at
        vehicle.safety_reviewed_at = reviewed_at
        vehicle.safety_revision = 2
        db.add(VehicleSafetyFaultEvent(
            vehicle_id=vehicle_id, observation_key="timestamp:" + observed_at.isoformat(timespec="microseconds"),
            observed_at=observed_at, latched_at=held_at, reason="hot_battery",
        ))
        db.commit()
        ingest_evify_payload(db, {
            "RegNo": vehicle.vehicle_code, "eventTime": (observed_at + timedelta(milliseconds=500)).isoformat(),
            "bms_observed_at": observed_at.isoformat(), "bms_fault_active": False,
            "soc": 50, "current": 3, "BatteryVoltage": 52, "Speed": 20, "soh": 95, "maxTemp": 75,
        }, user=user)
        db.refresh(vehicle)
        if persisted_after_review:
            assert vehicle.safety_hold_reason == "hot_battery" and vehicle.safety_revision == 3
            assert vehicle.safety_hold_at > reviewed_at
        else:
            assert vehicle.safety_hold_reason is None and vehicle.safety_revision == 2
            assert vehicle.safety_hold_at == held_at
        assert db.query(VehicleSafetyFaultEvent).filter_by(vehicle_id=vehicle_id).count() == 2
