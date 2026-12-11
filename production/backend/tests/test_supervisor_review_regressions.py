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
    from app.services import road_authority
    monkeypatch.setattr(road_authority, "decision_context", lambda *args, **kwargs: {
        "source": "osm_geofabrik_valhalla", "distance_km": 2,
        "generation": "delivery-audit-fixture", "revision": 1,
        "legs": [{"distance_km": 1}, {"distance_km": 1}],
        "expires_at": (utcnow() + timedelta(seconds=10)).isoformat(),
    })
    monkeypatch.setattr(road_authority, "verify_delivery", lambda *args: True)
    try:
        # Exercise the serving lifecycle: readiness prepares the route/dependency
        # metadata and stable heap before any deadline-guarded request arrives.
        with TestClient(app) as client:
            yield client, vehicle, driver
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


def set_verified_soc(db, window, soc):
    _, vehicle, rows, _, _ = window
    for row in rows:
        row.soc = soc
    prediction = db.query(Prediction).filter_by(vehicle_id=vehicle.id).one()
    prediction.actual_soc = soc
    prediction.predicted_next_soc = soc
    prediction.predicted_range_km = 18
    db.commit()


@pytest.mark.parametrize("operation", ["assignment", "charging", "charging_mixed"])
def test_delayed_commit_does_not_store_undelivered_approval(db_session, decision_client, verified_window, operation):
    client, vehicle, driver = decision_client
    if operation == "charging_mixed":
        set_verified_soc(db_session, verified_window, 24)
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
    assert not record.result_payload.get("route_recommendation", {}).get("decision_authorized")
    assert record.outcome == "pending_delivery"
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


@pytest.mark.parametrize("historical_packet", [False, True])
@pytest.mark.parametrize("fault_active,temperature,reason", [
    (True, 30, "reported_battery_fault"),
    (False, 82, "hot_battery"),
    (True, 75, "reported_battery_fault"),
])
def test_distinct_fault_signal_at_same_bms_time_relatches(
    db_session, historical_packet, fault_active, temperature, reason,
):
    from app.models import Fleet, Telemetry, Vehicle
    from app.services.telemetry_ingest import ingest_evify_payload

    vehicle = Vehicle(fleet=Fleet(name="Shared BMS timestamp", city="Fixture"), vehicle_code="COMMON-TIME")
    db_session.add(vehicle)
    db_session.commit()
    observed_at = utcnow() - timedelta(seconds=10)
    frame = {
        "RegNo": vehicle.vehicle_code, "eventTime": observed_at.isoformat(), "bms_observed_at": observed_at.isoformat(),
        "soc": 50, "current": 3, "BatteryVoltage": 52, "Speed": 20, "maxTemp": 75, "soh": 95,
        "bms_fault_active": False,
    }

    if historical_packet:
        db_session.add(Telemetry(
            vehicle_id=vehicle.id, recorded_at=observed_at, created_at=observed_at, soc=50, current=3,
            battery_voltage=52, speed=20, temp_max=75, soh=95, input_quality={
                "bms_fault_active": False, "bms_observed_at": observed_at.isoformat() + "Z",
            },
        ))
    else:
        ingest_evify_payload(db_session, frame)
        db_session.refresh(vehicle)
        assert vehicle.safety_hold_reason == "hot_battery"

    vehicle.safety_hold_reason = None
    vehicle.safety_reviewed_at = utcnow()
    vehicle.safety_revision = 2
    db_session.commit()

    # The exact reviewed report still deduplicates.
    ingest_evify_payload(db_session, frame)
    db_session.refresh(vehicle)
    assert vehicle.safety_hold_reason is None and vehicle.safety_revision == 2

    evolved = {
        **frame, "bms_fault_active": fault_active, "maxTemp": temperature,
        "eventTime": frame["eventTime"] if historical_packet else (observed_at + timedelta(seconds=1)).isoformat(),
    }
    ingest_evify_payload(db_session, evolved)
    db_session.refresh(vehicle)
    assert vehicle.safety_hold_reason == reason and vehicle.safety_revision == 3
    hold_at = vehicle.safety_hold_at

    # Wall/frame timestamps may be restamped by the gateway while the BMS signal is replayed.
    replay = {
        **evolved, "eventTime": (observed_at + timedelta(seconds=2)).isoformat(),
        "bms_fault_active": "true" if fault_active else "false", "maxTemp": f"{temperature} C",
    }
    ingest_evify_payload(db_session, replay)
    db_session.refresh(vehicle)
    assert vehicle.safety_hold_reason == reason and vehicle.safety_revision == 3
    assert vehicle.safety_hold_at == hold_at


@pytest.mark.parametrize(("reviewed", "evidence"), [
    (False, "equivalent"),
    (True, "equivalent"),
    (True, "different"),
    (True, "missing"),
    (True, "conflicting"),
    (True, "superseded_latch"),
], ids=["active-exact", "reviewed-restamped", "different", "missing", "conflicting", "superseded-latch"])
def test_first_timestamp_only_fault_replay_preserves_original_hold(db_session, reviewed, evidence):
    from app.models import Fleet, Telemetry, Vehicle, VehicleSafetyFaultEvent
    from app.services.telemetry_ingest import ingest_evify_payload

    now = utcnow()
    observed_at = now - timedelta(seconds=15)
    original_frame_at = observed_at + timedelta(seconds=4)
    held_at = now - timedelta(seconds=9)
    revision = 2 if reviewed else 1
    reason = None if reviewed else "hot_battery"
    vehicle = Vehicle(
        fleet=Fleet(name="Legacy claim fixture", city="Fixture"),
        vehicle_code="FIRST-LEGACY-REPLAY",
        safety_revision=revision, safety_hold_reason=reason, safety_hold_at=held_at,
        safety_reviewed_at=now - timedelta(seconds=5) if reviewed else None,
    )
    db_session.add(vehicle)
    db_session.flush()
    legacy_key = "timestamp:" + observed_at.isoformat(timespec="microseconds")
    db_session.add(VehicleSafetyFaultEvent(
        vehicle_id=vehicle.id, observation_key=legacy_key, observed_at=observed_at,
        latched_at=held_at, reason="hot_battery",
    ))
    if evidence == "superseded_latch":
        # The stored clearance belongs to a subsequent latch. The earlier clearance time is unknown.
        vehicle.safety_hold_at = held_at + timedelta(seconds=2)
        vehicle.safety_revision = revision = 4
    if evidence != "missing":
        temperatures = [75, 82] if evidence == "conflicting" else [75]
        for index, temperature in enumerate(temperatures):
            db_session.add(Telemetry(
                vehicle_id=vehicle.id, recorded_at=original_frame_at + timedelta(milliseconds=100 * index),
                created_at=held_at + timedelta(milliseconds=50 + 100 * index),
                soc=50, current=4, battery_voltage=52, speed=20, soh=95, temp_max=temperature,
                input_quality={"bms_observed_at": observed_at.isoformat() + "Z", "bms_fault_active": False},
            ))
    db_session.commit()
    retry_at = original_frame_at + timedelta(seconds=1) if reviewed else original_frame_at
    packet = {
        "RegNo": vehicle.vehicle_code, "eventTime": retry_at.isoformat(),
        "bms_observed_at": observed_at.isoformat(), "bms_fault_active": False,
        "soc": 50, "current": 4, "BatteryVoltage": 52, "Speed": 20, "soh": 95,
        "maxTemp": 82 if evidence == "different" else 75,
    }
    ingest_evify_payload(db_session, packet)
    db_session.refresh(vehicle)
    if evidence == "equivalent":
        assert (vehicle.safety_revision, vehicle.safety_hold_reason, vehicle.safety_hold_at) == (
            revision, reason, held_at,
        )
    else:
        assert vehicle.safety_revision == revision + 1
        assert vehicle.safety_hold_reason == "hot_battery"
        assert vehicle.safety_hold_at > held_at
    claims = db_session.query(VehicleSafetyFaultEvent).filter_by(vehicle_id=vehicle.id).all()
    assert len(claims) == 2 and all(claim.observed_at == observed_at for claim in claims)
    assert legacy_key in {claim.observation_key for claim in claims}


@pytest.mark.parametrize("legacy_claim", [True, False], ids=["timestamp-only", "pre-ledger"])
@pytest.mark.parametrize("recorded_offset,created_offset", [
    (-1, 5), (5, -1), (-1, 0), (0, -1),
], ids=["persisted-after", "recorded-after", "persisted-at-clearance", "recorded-at-clearance"])
def test_first_replay_needs_fault_evidence_before_clearance(db_session, legacy_claim, recorded_offset, created_offset):
    from app.models import Fleet, Telemetry, Vehicle, VehicleSafetyFaultEvent
    from app.services.telemetry_ingest import ingest_evify_payload

    reviewed_at = utcnow() - timedelta(seconds=10)
    held_at = reviewed_at - timedelta(seconds=100)
    observed_at = held_at - timedelta(seconds=2)
    recorded_at = reviewed_at + timedelta(seconds=recorded_offset)
    vehicle = Vehicle(fleet=Fleet(name="Review chronology", city="Fixture"), vehicle_code="REVIEW-CUTOFF",
                      safety_revision=2, safety_hold_at=held_at, safety_reviewed_at=reviewed_at)
    db_session.add(vehicle)
    db_session.flush()
    if legacy_claim:
        db_session.add(VehicleSafetyFaultEvent(
            vehicle_id=vehicle.id, observation_key="timestamp:" + observed_at.isoformat(timespec="microseconds"),
            observed_at=observed_at, latched_at=held_at, reason="hot_battery",
        ))
    # The original hot packet left no sample. Only a later 82 C packet shares its BMS time.
    db_session.add(Telemetry(
        vehicle_id=vehicle.id, recorded_at=recorded_at, created_at=reviewed_at + timedelta(seconds=created_offset),
        soc=50, current=4, battery_voltage=52, speed=20, soh=95, temp_max=82,
        input_quality={"bms_observed_at": observed_at.isoformat() + "Z", "bms_fault_active": False},
    ))
    db_session.commit()
    frame_time = utcnow() if legacy_claim else recorded_at
    packet = {"RegNo": vehicle.vehicle_code, "eventTime": frame_time.isoformat(),
              "bms_observed_at": observed_at.isoformat(), "bms_fault_active": False,
              "soc": 50, "current": 4, "BatteryVoltage": 52, "Speed": 20, "soh": 95, "maxTemp": 82}
    ingest_evify_payload(db_session, packet)
    db_session.refresh(vehicle)
    assert (vehicle.safety_revision, vehicle.safety_hold_reason) == (3, "hot_battery")
    assert vehicle.safety_hold_at > reviewed_at
    new_hold_at = vehicle.safety_hold_at
    ingest_evify_payload(db_session, packet)
    db_session.refresh(vehicle)
    assert (vehicle.safety_revision, vehicle.safety_hold_at) == (3, new_hold_at)
