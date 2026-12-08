from datetime import timedelta
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.config import Settings
from app.database import get_db
from app.main import app
from app.models import ChargingDecisionRecord, Driver, NotificationPersonalizationLog, NudgeEvent, OrderAssignmentDecision, Prediction
from app.services.auth import get_current_user
from app.services.evify_adapter import normalize_evify_payload
from app.services.external_context import external_context
from app.services.prediction_supervisor import supervise_vehicle, utcnow
from test_prediction_supervisor import seed_window


@pytest.fixture
def verified_window(db_session, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "supervisor_model_cadence_seconds", 5)
    now, vehicle, rows, _, driver, user = seed_window(db_session)
    for row in rows:
        row.input_quality = {**row.input_quality, "bms_fault_active": False}
    db_session.commit()
    return now, vehicle, rows, driver, user


@pytest.fixture
def decision_client(db_session, verified_window, monkeypatch):
    _, vehicle, _, driver, user = verified_window

    def session():
        yield db_session

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = session
    monkeypatch.setattr(external_context, "cached_decision_directions", lambda *args: {
        "source": "google_directions", "distance_km": 1,
        "expires_at": (utcnow() + timedelta(seconds=10)).isoformat(),
    })
    try:
        yield TestClient(app), vehicle, driver
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("flag,expected_mode", [(False, "verified"), (True, "fault"), (None, "unavailable"), ("unknown", "unavailable")])
def test_fault_status_evidence_controls_inference_and_status(db_session, verified_window, flag, expected_mode):
    from app.services.ai_engine import AiEngine
    import numpy as np
    import torch

    now, vehicle, rows, _, _ = verified_window
    raw = {"eventTime": now.isoformat()}
    if flag is not None:
        raw["bms_fault_active"] = flag
    window_state = normalize_evify_payload(raw)["input_quality"]
    rows[-1].input_quality = {**rows[-1].input_quality, "bms_fault_active": window_state["bms_fault_active"]}
    db_session.commit()

    engine = AiEngine.__new__(AiEngine)
    engine.ready = True
    engine.model = lambda value: torch.tensor([[-0.1]])
    engine.scaler = type("Scaler", (), {"transform": staticmethod(lambda value: value)})()
    engine.y_scaler = type("ScaleTarget", (), {"inverse_transform": staticmethod(lambda y: np.asarray(y))})()
    previous_count = db_session.query(Prediction).count()
    if flag is False:
        engine.infer_vehicle(db_session, vehicle)
        assert db_session.query(Prediction).count() == previous_count + 1
    else:
        with pytest.raises(ValueError, match="battery_fault|fault_status_unknown"):
            engine.infer_vehicle(db_session, vehicle)
        assert db_session.query(Prediction).count() == previous_count
    status = supervise_vehicle(db_session, vehicle)
    assert status["mode"] == expected_mode
    assert status["can_authorize"] is (flag is False)


def test_rejected_fault_requires_new_bms_window_before_clearance(db_session, verified_window):
    from fastapi import HTTPException
    from app.routers.predictions import SafetyHoldReviewRequest, clear_safety_hold
    from app.services.telemetry_ingest import ingest_evify_payload

    now, vehicle, rows, _, user = verified_window
    payload = {"RegNo": vehicle.vehicle_code, "eventTime": now.isoformat(), "bms_fault_active": True}
    with pytest.raises(HTTPException) as rejected:
        ingest_evify_payload(db_session, payload, user=user)
    assert rejected.value.status_code == 422
    db_session.refresh(vehicle)
    assert vehicle.safety_hold_at > rows[-1].recorded_at
    review = SafetyHoldReviewRequest(inspection_confirmed=True, review_note="Fixture inspection established clearance.")
    with pytest.raises(HTTPException) as blocked:
        clear_safety_hold(vehicle.id, review, db_session, user)
    assert blocked.value.status_code == 409
    assert db_session.get(type(vehicle), vehicle.id).safety_hold_reason == "reported_battery_fault"


def _order(order_id):
    return {
        "order_id": order_id, "restaurant_location": {"lat": 21.18, "lng": 72.84},
        "customer_location": {"lat": 21.19, "lng": 72.85}, "delivery_distance_km": 1,
    }


@pytest.mark.parametrize("association", ["unobserved", "superseded"])
def test_assignment_requires_current_driver_vehicle_pair(db_session, decision_client, verified_window, association):
    client, vehicle, existing = decision_client
    _, _, rows, _, _ = verified_window
    other = Driver(fleet_id=vehicle.fleet_id, driver_code="PAIR-OTHER", full_name="Other fixture driver")
    db_session.add(other)
    db_session.flush()
    candidate = other
    if association == "superseded":
        rows[-1].driver_id = other.id
        candidate = existing
    db_session.commit()
    response = client.post("/api/v1/intelligence/orders/assign", json={
        "available_drivers": [{"driver_id": candidate.id, "vehicle_id": vehicle.id, "soc": 100}],
        "order": _order(f"pair-{association}"),
    })
    assert response.status_code == 200, response.text
    assert response.json()["data"]["decision_authorized"] is False


def test_decision_settings_refuse_more_than_200_ms():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(decision_deadline_ms=201)
    assert Settings(decision_deadline_ms=180, decision_target_p95_ms=180).decision_deadline_ms == 180


@pytest.mark.parametrize("operation", ["assignment", "charging"])
def test_delayed_commit_does_not_store_undelivered_approval(db_session, decision_client, operation):
    client, vehicle, driver = decision_client
    pair = {"vehicle_id": vehicle.id, "driver_id": driver.id}
    if operation == "assignment":
        endpoint = "/api/v1/intelligence/orders/assign"
        payload = {"available_drivers": [pair], "order": _order("slow-approval")}
        model = OrderAssignmentDecision
    else:
        endpoint = "/api/v1/intelligence/charging/decision"
        payload = {"driver": pair, "order": _order("slow-approval")}
        model = ChargingDecisionRecord

    def slow_commit(_connection):
        time.sleep(0.25)

    event.listen(db_session.get_bind(), "commit", slow_commit)
    try:
        response = client.post(endpoint, json=payload)
    finally:
        event.remove(db_session.get_bind(), "commit", slow_commit)
    assert response.status_code == 503
    assert response.headers["x-decision-deadline-missed"] == "true"
    record = db_session.scalars(select(model).where(model.order_id == "slow-approval")).one()
    assert record.result_payload["decision_authorized"] is False
    if operation == "assignment":
        assert record.assigned_driver_id is None
    else:
        assert record.chosen_option == "UNAVAILABLE"
        assert db_session.query(NudgeEvent).filter_by(nudge_type="charging_decision").count() == 0


def test_late_response_keeps_fault_and_inspection_instruction(decision_client, verified_window, db_session):
    client, vehicle, _ = decision_client
    vehicle, user = verified_window[1], verified_window[-1]
    vehicle.safety_hold_reason = "reported_battery_fault"
    db_session.commit()

    # Add latency in a real middleware request dependency while preserving the endpoint response.
    def slow_user():
        time.sleep(0.23)
        return user

    app.dependency_overrides[get_current_user] = slow_user
    response = client.get(f"/api/v1/predictions/{vehicle.id}/status")
    assert response.status_code == 503
    data = response.json()["data"]
    assert data["mode"] == "fault" and data["can_authorize"] is False
    assert "inspection" in data["instruction"].lower()


def test_notification_retry_suppresses_same_driver_vehicle_and_alert(db_session, decision_client):
    client, vehicle, driver = decision_client
    body = {"driver_id": driver.id, "vehicle_id": vehicle.id, "alert_type": "driving_coaching",
            "severity": "low", "action": "Fixture replay"}
    responses = [client.post("/api/v1/notifications/personalize", json=body) for _ in range(2)]
    assert [response.status_code for response in responses] == [200, 200]
    assert [response.json()["data"]["send"] for response in responses] == [True, False]
    assert db_session.query(NotificationPersonalizationLog).filter_by(send=True).count() == 1
