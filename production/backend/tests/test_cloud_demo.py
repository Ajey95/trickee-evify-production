from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from scripts import ev_demo_data as demo
from app.services.evify_adapter import validate_core_inputs


def test_demo_refuses_production_and_unrelated_database():
    for environment, database in [('production', 'ev_supervisor_demo'), ('staging', 'trickee'), ('development', 'ev_supervisor_demo')]:
        with pytest.raises(ValueError):
            demo.assert_demo_target(environment, database)
    demo.assert_demo_target('staging', 'ev_supervisor_demo')


def test_synthetic_trips_are_deterministic_complete_and_consume_energy():
    now = datetime.utcnow()-timedelta(seconds=100)
    first = demo.frame(0, 'healthy', now, 0)
    last = demo.frame(0, 'healthy', now, 19)
    assert last == demo.frame(0, 'healthy', now, 19)
    assert 0 < last['SOC'] < first['SOC'] <= 100
    assert last['Latitude'] != first['Latitude']
    normalized = validate_core_inputs(last)
    assert not normalized['input_quality']['missing_fields']
    assert normalized['input_quality']['bms_observed_at'] == last['bms_observed_at']
    assert last['VehicleId'].startswith('DEMO-EV-')


def test_gps_heartbeat_does_not_refresh_bms_clock_and_missing_core_is_rejected():
    now = datetime.utcnow()-timedelta(seconds=100)
    stale = demo.frame(1, 'stale_bms', now, 19)
    assert datetime.fromisoformat(stale['eventTime'].replace('Z', ''))-datetime.fromisoformat(stale['bms_observed_at'].replace('Z', '')) >= timedelta(seconds=40)
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as error:
        validate_core_inputs(demo.frame(2, 'invalid_core', now, 19))
    assert error.value.status_code == 422


def test_data_isolation_checks_reject_unrelated_records(db_session):
    from app.models import Fleet
    db_session.add(Fleet(name='Actual customer', city='Surat')); db_session.commit()
    with pytest.raises(ValueError, match='unrelated'):
        demo.assert_demo_records(db_session)


def test_percentiles_retain_deadline_and_network_failures():
    result = demo.summarize_samples([
        {'operation': 'route', 'status': 200, 'server_ms': 5, 'client_ms': 10, 'mode': 'verified', 'unsafe': False},
        {'operation': 'route', 'status': 503, 'server_ms': 250, 'client_ms': 260, 'mode': 'no_decision', 'unsafe': False},
        {'operation': 'route', 'status': 0, 'server_ms': None, 'client_ms': 1000, 'mode': 'transport_error', 'unsafe': False},
    ])['route']
    assert result['statuses'] == {'200': 1, '503': 1, '0': 1}
    assert result['server']['p95_ms'] == 250
    assert result['client']['p95_ms'] == 1000
    assert result['transport_errors'] == 1
    assert result['within_latency_targets'] is False
