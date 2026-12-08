import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from starlette.requests import Request

from app.models import (
    AIInteractionLog,
    AssistantMessage,
    Fleet,
    Driver,
    MobileChargingSession,
    MobileIssueEvent,
    MobileLocationPoint,
    MobileTripSession,
    MobileWaitEvent,
    Telemetry,
    User,
    Vehicle,
)
from app.services.mobile import resolve_destination_text
from app.routers.mobile import (
    ChargingStartRequest,
    IssueRequest,
    LocationPingRequest,
    TripStartRequest,
    VoiceCopilotRequest,
    WaitingEndRequest,
    WaitingStartRequest,
    record_location,
    start_charging,
    start_trip,
    start_waiting,
    voice_copilot,
    end_waiting,
    create_issue,
)


def _seed_driver(db_session):
    fleet = Fleet(name="Pilot Fleet", city="Surat")
    driver = Driver(fleet=fleet, driver_code="DRV-1", full_name="Pilot Rider")
    vehicle = Vehicle(fleet=fleet, vehicle_code="EV-1")
    user = User(
        email="driver@example.com",
        full_name="Pilot Rider",
        role="driver",
        driver=driver,
        fleet=fleet,
        auth_provider="supabase",
    )
    latest = Telemetry(
        vehicle=vehicle,
        driver=driver,
        recorded_at=datetime(2026, 5, 29, 10, 0, 0),
        soc=64.0,
        current=3.0,
        battery_voltage=52.0,
        speed=18.0,
        temp_max=33.0,
        soh=97.0,
        lat=21.1702,
        lng=72.8311,
    )
    db_session.add_all([fleet, driver, vehicle, user, latest])
    db_session.commit()
    return user, driver, vehicle


def _request(path="/api/v1/mobile/test"):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [],
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


def test_mobile_trip_start_is_driver_scoped_and_idempotent(db_session):
    user, _, vehicle = _seed_driver(db_session)
    response = asyncio.run(
        start_trip(
            TripStartRequest(
                destination_text="Go to Phoenix Marketcity",
                origin={"lat": 21.17, "lng": 72.83},
                idempotency_key="trip-1",
            ),
            _request("/api/v1/mobile/trips/start"),
            db_session,
            user,
        )
    )
    data = response["data"]
    assert data["vehicle_id"] == vehicle.id
    assert data["destination_text"] == "Phoenix Marketcity"
    assert data["status"] == "active"

    duplicate = asyncio.run(
        start_trip(
            TripStartRequest(destination_text="Different", idempotency_key="trip-1"),
            _request("/api/v1/mobile/trips/start"),
            db_session,
            user,
        )
    )
    assert duplicate["data"]["id"] == data["id"]
    assert db_session.query(MobileTripSession).count() == 1


def test_mobile_location_is_stored_separately_from_vehicle_telemetry(db_session):
    user, _, vehicle = _seed_driver(db_session)
    before = db_session.query(Telemetry).count()
    response = asyncio.run(
        record_location(
            LocationPingRequest(
                lat=21.171,
                lng=72.832,
                accuracy_m=12,
                speed_mps=4.5,
                battery_pct=81,
                tracking_state="trip_active",
                idempotency_key="loc-1",
            ),
            _request("/api/v1/mobile/location"),
            db_session,
            user,
        )
    )
    data = response["data"]
    assert data["vehicle_id"] == vehicle.id
    assert data["source"] == "android_app"
    assert db_session.query(MobileLocationPoint).count() == 1
    assert db_session.query(Telemetry).count() == before


def test_charging_waiting_and_issue_events_attach_to_active_trip(db_session):
    user, _, _ = _seed_driver(db_session)
    trip_id = asyncio.run(
        start_trip(
            TripStartRequest(destination_text="HSR Layout", idempotency_key="trip-flow"),
            _request("/api/v1/mobile/trips/start"),
            db_session,
            user,
        )
    )["data"]["id"]

    wait = asyncio.run(
        start_waiting(
            WaitingStartRequest(
                trip_session_id=trip_id,
                location={"lat": 21.18, "lng": 72.84},
                wait_type="restaurant_pickup",
                idempotency_key="wait-1",
            ),
            _request("/api/v1/mobile/waiting/start"),
            db_session,
            user,
        )
    )["data"]
    assert wait["trip_session_id"] == trip_id
    assert wait["wait_type"] == "restaurant_pickup"

    ended_wait = asyncio.run(
        end_waiting(
            WaitingEndRequest(
                wait_event_id=wait["id"],
                ended_at=datetime.utcnow() + timedelta(minutes=7),
            ),
            _request("/api/v1/mobile/waiting/end"),
            db_session,
            user,
        )
    )["data"]
    assert ended_wait["duration_seconds"] > 0

    charging = asyncio.run(
        start_charging(
            ChargingStartRequest(
                trip_session_id=trip_id,
                location={"lat": 21.19, "lng": 72.85},
                soc_start=32,
                idempotency_key="charge-1",
            ),
            _request("/api/v1/mobile/charging/start"),
            db_session,
            user,
        )
    )["data"]
    assert charging["trip_session_id"] == trip_id
    assert charging["soc_start"] == 32

    issue = asyncio.run(
        create_issue(
            IssueRequest(
                trip_session_id=trip_id,
                issue_type="low_battery",
                message="Need charger",
                location={"lat": 21.2, "lng": 72.86},
                idempotency_key="issue-1",
            ),
            _request("/api/v1/mobile/issues"),
            db_session,
            user,
        )
    )["data"]
    assert issue["trip_session_id"] == trip_id
    assert issue["status"] == "open"
    assert db_session.query(MobileWaitEvent).count() == 1
    assert db_session.query(MobileChargingSession).count() == 1
    assert db_session.query(MobileIssueEvent).count() == 1


def test_voice_destination_resolution_keeps_uncertain_results_explicit():
    result = resolve_destination_text("Go to Phoenix Marketcity")
    assert result["destination_text"] == "Phoenix Marketcity"
    assert result["confidence"] >= 0.7
    assert result["map_resolution_status"] == "pending_backend_geocoder"

    unclear = resolve_destination_text("go")
    assert unclear["needs_confirmation"] is True


def test_voice_copilot_routes_to_grounded_assistant(db_session):
    user, _, _ = _seed_driver(db_session)
    response = asyncio.run(
        voice_copilot(
            VoiceCopilotRequest(
                transcript="What is my battery status?",
                current_location={"lat": 21.1702, "lng": 72.8311},
            ),
            _request("/api/v1/mobile/voice/copilot"),
            db_session,
            user,
        )
    )["data"]
    assert response["orchestrator_agent"] == "driver_copilot_orchestrator"
    assert response["specialist_agent"] == "battery_guard_agent"
    assert response["voice_response"]
    assert response["destination_resolution"]["intent"] == "start_trip"


def test_voice_copilot_uses_fresh_mobile_context_for_live_status(db_session):
    user, _, _ = _seed_driver(db_session)
    recorded_at = datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

    response = asyncio.run(
        voice_copilot(
            VoiceCopilotRequest(
                transcript="What speed am I doing now?",
                current_location={"lat": 21.1702, "lng": 72.8311},
                live_context={
                    "speed_kmh": 42.0,
                    "soc": 63.0,
                    "recorded_at": recorded_at,
                },
            ),
            _request("/api/v1/mobile/voice/copilot"),
            db_session,
            user,
        )
    )["data"]

    assert response["intent"] == "LIVE_VEHICLE_STATUS"
    assert "The app reports: 42 km/h" in response["voice_response"]
    assert response["fallback_used"] is True
    assert response["data_freshness"]["live_context_recorded_at"] == recorded_at


def test_voice_copilot_grounds_driver_performance_questions(db_session):
    user, _, _ = _seed_driver(db_session)

    response = asyncio.run(
        voice_copilot(
            VoiceCopilotRequest(transcript="How was my driving today?"),
            _request("/api/v1/mobile/voice/copilot"),
            db_session,
            user,
        )
    )["data"]

    assert response["intent"] == "DRIVER_PERFORMANCE"
    assert set(response["tools_called"]) >= {
        "get_driver_profile",
        "get_driver_baseline",
        "get_trip_history",
        "get_vehicle_state",
    }
    assert db_session.query(AIInteractionLog).filter(AIInteractionLog.feature == "assistant").count() == 1
    assert db_session.query(AssistantMessage).filter(AssistantMessage.channel == "voice").count() == 1


def test_final_simultaneous_charging_starts_create_one_open_session(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from app.database import Base
    from fastapi import HTTPException
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(f"sqlite:///{tmp_path / 'two-starts.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as seed:
        user, _, vehicle = _seed_driver(seed)
        uid, vid = user.id, vehicle.id
    ready = Barrier(2)

    def start(action):
        with sessions() as db:
            actor = db.get(User, uid)
            ready.wait(timeout=10)
            try:
                response = asyncio.run(
                    start_charging(
                        ChargingStartRequest(vehicle_id=vid, idempotency_key=action),
                        _request(),
                        db,
                        actor,
                    )
                )
                return response["data"]["id"]
            except HTTPException as error:
                assert error.status_code == 409
                return None

    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = list(workers.map(start, ["sheet-action", "native-action"]))
        with sessions() as db:
            row = db.query(MobileChargingSession).one()
            assert row.id in outcomes and all(
                value in (row.id, None) for value in outcomes
            )
            row.ended_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.commit()
            replay = asyncio.run(
                start_charging(
                    ChargingStartRequest(
                        vehicle_id=vid, idempotency_key=row.idempotency_key
                    ),
                    _request(),
                    db,
                    db.get(User, uid),
                )
            )
            assert (
                replay["data"]["id"] == row.id
                and db.query(MobileChargingSession).count() == 1
            )
    finally:
        engine.dispose()


def test_final_reassigned_vehicle_cannot_open_another_accounts_active_charge(
    db_session,
):
    import pytest
    from fastapi import HTTPException

    user, driver, vehicle = _seed_driver(db_session)
    old = MobileChargingSession(
        driver_id=driver.id,
        user_id=user.id,
        vehicle_id=vehicle.id,
        started_at=datetime.now(timezone.utc).replace(tzinfo=None),
        charger_name="First account's station",
    )
    successor = Driver(
        fleet_id=driver.fleet_id, full_name="Next rider", driver_code="DRV-2"
    )
    next_user = User(
        email="next@example.com",
        full_name="Next rider",
        role="driver",
        driver=successor,
    )
    db_session.add_all([old, next_user])
    db_session.flush()
    latest = db_session.query(Telemetry).filter_by(vehicle_id=vehicle.id).one()
    latest.driver_id = successor.id
    db_session.commit()
    with pytest.raises(HTTPException) as conflict:
        asyncio.run(
            start_charging(
                ChargingStartRequest(
                    vehicle_id=vehicle.id, idempotency_key="next-start"
                ),
                _request(),
                db_session,
                next_user,
            )
        )
    assert conflict.value.status_code == 409
    assert (
        old.id not in conflict.value.detail
        and old.charger_name not in conflict.value.detail
    )
    assert db_session.query(MobileChargingSession).count() == 1


@pytest.mark.parametrize("winner", ["cancel", "end"])
def test_recovery_cancel_and_end_have_one_terminal_outcome(
    tmp_path, monkeypatch, winner
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from fastapi import BackgroundTasks, HTTPException
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from app.config import get_settings
    from app.database import Base
    from app.models import FinanceChargingCost, SecurityEvent
    from app.models.finance import FinanceAsset, FinancePartner
    from app.routers.admin import CancelChargingRequest, cancel_charging_session
    from app.routers.mobile import ChargingEndRequest, end_charging
    from app.services.charging_sessions import charging_status

    monkeypatch.setenv("FINANCE_ENABLED", "true")
    get_settings.cache_clear()
    engine = create_engine(f"sqlite:///{tmp_path / 'race.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        user, driver, vehicle = _seed_driver(db)
        admin = User(
            email="recovery@example.org", full_name="Admin", role="trickee_admin"
        )
        partner = FinancePartner(name="Company")
        db.add_all([admin, partner])
        db.flush()
        db.add(
            FinanceAsset(
                partner_id=partner.id,
                source="test",
                external_asset_id="EV",
                operational_driver_id=driver.id,
                operational_vehicle_id=vehicle.id,
                enrollment_active=True,
                enrolled_at=datetime(2026, 1, 1),
            )
        )
        charge = MobileChargingSession(
            driver_id=driver.id,
            user_id=user.id,
            vehicle_id=vehicle.id,
            started_at=datetime(2026, 12, 4, 8),
        )
        db.add(charge)
        db.commit()
        aid, uid, sid = admin.id, user.id, charge.id
    writing, waiting = Event(), Event()

    def run(kind):
        with sessions() as db:
            actor = db.get(User, aid if kind == "cancel" else uid)
            if kind == winner:

                def hold_commit(*args):
                    writing.set()
                    assert waiting.wait(10)

                event.listen(db, "before_commit", hold_commit, once=True)
            else:
                assert writing.wait(10)

                def attempted_lock(conn, cursor, stmt, params, ctx, many):
                    if stmt.upper().startswith("UPDATE DRIVERS"):
                        waiting.set()

                event.listen(db.connection(), "before_cursor_execute", attempted_lock)
            try:
                if kind == "cancel":
                    return cancel_charging_session(
                        sid,
                        CancelChargingRequest(
                            action_id="cancel", reason="Account no longer assigned"
                        ),
                        db,
                        actor,
                    )["data"]["status"]
                return asyncio.run(
                    end_charging(
                        ChargingEndRequest(
                            charging_session_id=sid,
                            charged_kwh=2,
                            ended_at=datetime(2026, 12, 4, 9),
                        ),
                        _request(),
                        BackgroundTasks(),
                        db,
                        actor,
                    )
                )["data"]["status"]
            except HTTPException as exc:
                return exc.status_code

    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            first = workers.submit(run, winner)
            second = workers.submit(run, "end" if winner == "cancel" else "cancel")
            expected = "cancelled" if winner == "cancel" else "completed"
            assert first.result(timeout=16) == expected
            assert second.result(timeout=16) == 409
        with sessions() as db:
            assert charging_status(db.get(MobileChargingSession, sid)) == expected
            assert db.query(FinanceChargingCost).count() == (
                1 if winner == "end" else 0
            )
            assert db.query(SecurityEvent).filter_by(
                event_type="charging_session_cancelled"
            ).count() == (1 if winner == "cancel" else 0)
    finally:
        engine.dispose()
        get_settings.cache_clear()
