import asyncio
from datetime import datetime
from starlette.requests import Request
from fastapi import HTTPException
import pytest
from app.models import MobileTripSession
from test_finance_completion import enrolled


def test_mobile_trip_end_enqueues_once_and_accepts_own_declared_amount(
    enrolled, monkeypatch
):
    from app.config import get_settings

    monkeypatch.setenv("FINANCE_ENABLED", "true")
    get_settings.cache_clear()
    from app.routers.mobile import end_trip, TripEndRequest
    from app.routers.finance import submit_driver_bill, DriverBillRequest
    from app.models.finance import FinanceEarningsOutbox, FinanceRideEarnings

    db, p, a, u, d, v = enrolled
    session = MobileTripSession(
        user_id=u.id,
        driver_id=d.id,
        vehicle_id=v.id,
        started_at=datetime(2026, 11, 26, 1),
        status="active",
        source="action_button",
        confidence=1,
    )
    db.add(session)
    db.commit()
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/mobile/trips/end",
            "headers": [],
            "client": ("127.0.0.1", 123),
        }
    )
    payload = TripEndRequest(
        trip_session_id=session.id,
        ended_at=datetime(2026, 11, 26, 2),
        commercial_ride_id="ride-test",
    )
    asyncio.run(end_trip(payload, request, db, u))
    asyncio.run(end_trip(payload, request, db, u))
    assert db.query(FinanceEarningsOutbox).count() == 1
    out = submit_driver_bill(
        session.id,
        DriverBillRequest(
            asset_id=a.id,
            ride_id="ride-test",
            gross="200",
            payout="150",
            currency="INR",
            source_reference="driver-declaration",
        ),
        db,
        u,
    )
    assert out["success"]
    assert db.query(FinanceRideEarnings).one().evidence_level == "driver_reported"
    other = DriverBillRequest(
        asset_id="foreign", ride_id="fake", gross="999", source_reference="fake"
    )
    with pytest.raises(HTTPException):
        submit_driver_bill(session.id, other, db, u)
    get_settings.cache_clear()
