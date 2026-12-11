from datetime import datetime, timedelta
from types import SimpleNamespace

from app.services.finance_quality import odometer_issues, distance_interval


def samples(speed=10):
    return [SimpleNamespace(event_at=datetime(2026, 11, 1) + timedelta(minutes=i * 5),
                            values={"odometer_km": 0, "speed": speed}) for i in range(4)]


def test_generic_stuck_not_stationary_and_no_lookahead():
    rows = samples()
    assert odometer_issues(rows[:2]) == []
    issues = odometer_issues(rows)
    assert issues[0]["rule"] == "odometer_stuck_during_movement"
    assert issues[0]["detected_at"] == rows[2].event_at
    assert odometer_issues(samples(0)) == []
    assert distance_interval(rows[0], rows[1], suspect=True)[0] is None
    assert distance_interval(samples(0)[0], samples(0)[1])[0] == 0


def test_gaps_and_untrusted_gps_never_create_actual_distance():
    rows = samples()
    rows[1].event_at += timedelta(hours=1)
    assert distance_interval(rows[0], rows[1])[0] is None
    rows = samples()
    for row in rows:
        row.values.update(lat=28.6, lng=77.3)
    assert distance_interval(rows[0], rows[1], suspect=True)[0] is None
    assert distance_interval(rows[0], rows[1], suspect=True, trusted_gps=True) == (0, "gps_estimate")


def test_one_speed_observation_cannot_be_reused_as_three_corroborations():
    rows=samples()
    for row in rows:row.values["speed_observed_at"]=rows[0].event_at
    assert odometer_issues(rows)==[]
