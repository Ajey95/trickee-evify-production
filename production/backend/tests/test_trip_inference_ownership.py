"""Telemetry may advance inferred trips, never an externally owned itinerary."""

from datetime import timedelta

import pytest

from app.models import Telemetry, Trip
from app.services.trip_inference import update_inferred_trip, update_inferred_trips_for_rows
from test_prediction_supervisor import seed_window


@pytest.mark.parametrize("bulk", [False, True])
@pytest.mark.parametrize("source", [None, "assigned_route"])
def test_ingestion_preserves_explicit_trip_even_with_newer_inferred_trip(db_session, bulk, source):
    now, vehicle, _, _, driver, _ = seed_window(db_session)
    explicit = Trip(vehicle_id=vehicle.id, driver_id=driver.id,
                    started_at=now-timedelta(minutes=2), dest_lat=21.20, dest_lng=72.84,
                    route_taken=source, soc_start=65)
    inferred = Trip(vehicle_id=vehicle.id, driver_id=driver.id,
                    started_at=now-timedelta(minutes=1), route_taken="gps_inferred")
    db_session.add_all([explicit, inferred]); db_session.commit()
    rows = [Telemetry(vehicle_id=vehicle.id, driver_id=driver.id, recorded_at=now+timedelta(seconds=i),
                      ignition_on=moving, speed=20 if moving else 0, lat=21.18, lng=72.83, soc=60)
            for i, moving in enumerate([True, False])]
    before = [(t.id, t.dest_lat, t.dest_lng, t.ended_at, t.soc_end) for t in [explicit, inferred]]
    if bulk:
        assert update_inferred_trips_for_rows(db_session, rows, update_personal_factor=False) == []
    else:
        for row in rows:
            assert update_inferred_trip(db_session, row) is None
    db_session.commit()
    after = [(t.id, t.dest_lat, t.dest_lng, t.ended_at, t.soc_end) for t in [explicit, inferred]]
    assert after == before
    assert db_session.query(Trip).count() == 2


@pytest.mark.parametrize("bulk", [False, True])
def test_inferred_trip_still_advances_and_closes_without_explicit_owner(db_session, monkeypatch, bulk):
    from app.services import trip_inference as inference
    monkeypatch.setattr(inference, "update_personal_factor_from_trip", lambda *args: None)
    now, vehicle, _, _, driver, _ = seed_window(db_session)
    rows = [Telemetry(vehicle_id=vehicle.id, driver_id=driver.id, recorded_at=now+timedelta(seconds=i),
                      ignition_on=moving, speed=20 if moving else 0, lat=21.18+i*.001, lng=72.83, soc=60-i)
            for i, moving in enumerate([True, True, False])]
    if bulk:
        update_inferred_trips_for_rows(db_session, rows, update_personal_factor=False)
    else:
        for row in rows:
            update_inferred_trip(db_session, row); db_session.flush()
    db_session.commit()
    trip = db_session.query(Trip).one()
    assert trip.route_taken == "gps_inferred"
    assert trip.dest_lat == rows[-1].lat
    assert trip.ended_at == rows[-1].recorded_at
    assert trip.soc_end == 58
