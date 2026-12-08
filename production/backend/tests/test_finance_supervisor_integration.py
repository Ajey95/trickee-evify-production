from datetime import datetime, timezone

from app.models.finance import FinanceEarningsOutbox
from test_finance_charging import data, e, env, finish, receipt, tariff  # shared fixtures


def test_nullable_evify_ingest_withdraws_guidance_and_finance_records_still_settle(e):
    data(tariff(e))
    now = datetime.now(timezone.utc).isoformat()
    entered = data(e.client.post("/api/v1/telemetry/evify", json={"payload": {
        "RegNo": "ECO1",
        "driverID": "ECO1",
        "eventTime": now,
        "bms_observed_at": now,
        "soc": 58,
        "current": 4,
        "BatteryVoltage": 52,
        "Speed": 20,
        "maxTemp": 30,
        "soh": 95,
    }}))["telemetry"]
    assert entered["soh"] == 95
    assert entered["regen_status"] is None
    assert "regen_status" in entered["input_quality"]["missing_fields"]

    vehicle_id = e.trip.vehicle_id
    decision = data(e.client.post("/api/v1/routes/score", json={
        "vehicle_id": vehicle_id,
        "driver_id": e.driver.id,
        "soc_start": 100,
    }))
    assert decision["decision_authorized"] is False
    assert decision["recommended_route"] is None
    assert decision["supervision"]["mode"] == "unavailable"

    e.current[0] = e.user
    active = data(e.client.post("/api/v1/mobile/trips/start", json={
        "vehicle_id": vehicle_id, "idempotency_key": "pilot-trip-start",
    }))
    complete_body = {"trip_session_id": active["id"], "idempotency_key": "pilot-trip-end"}
    completed = data(e.client.post("/api/v1/mobile/trips/end", json=complete_body))
    replayed = data(e.client.post("/api/v1/mobile/trips/end", json=complete_body))
    assert completed["status"] == "completed" and replayed["id"] == completed["id"]
    assert e.db.query(FinanceEarningsOutbox).filter_by(origin_id=completed["id"]).count() == 1

    charge = receipt(e, finish(e))
    assert charge["status"] == "estimated"
    assert charge["amount"] == 24
    assert charge["energy_source"] == "driver_reported"
