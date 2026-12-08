from datetime import datetime, timedelta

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


def test_nested_positive_guidance_is_detected_even_when_root_is_faulted():
    now = datetime.utcnow()
    result = {'supervision': {'mode': 'fault', 'can_authorize': False},
              'route_recommendation': {'decision_authorized': True},
              'legs': [{'is_feasible': True}]}
    findings = demo.unsafe_approvals(result, battery_must_block=False, now=now)
    assert {row['path'] for row in findings} == {'$.route_recommendation.decision_authorized', '$.legs[0].is_feasible'}
    assert demo.unsafe_approvals({'mode': 'verified', 'can_authorize': True,
        'expires_at': (now-timedelta(seconds=1)).isoformat()}, battery_must_block=False, now=now)


def test_auxiliary_failure_cannot_pass_mixed_workload_but_intended_rejection_can():
    assert demo.workload_integrity([{'operation': 'invalid_core_ingest', 'status': 422}])['passed']
    assert not demo.workload_integrity([{'operation': 'gps', 'status': 429}])['passed']
    assert not demo.workload_integrity([{'operation': 'telemetry', 'status': 500}])['passed']
    assert not demo.workload_integrity([{'operation': 'inference', 'status': 0}])['passed']


def test_vehicle_and_operation_selection_cover_every_pair():
    pairs = {demo.decision_selection(index, 50) for index in range(200)}
    assert pairs == {(vehicle, op) for vehicle in range(50) for op in ('status','route','charging','live')}


def test_terminal_workload_failure_still_uploads_partial_report(monkeypatch):
    import asyncio
    import json
    from types import SimpleNamespace
    from scripts import load_ev_cloud
    uploads = {}
    class Blob:
        def __init__(self, name): self.name = name
        def upload_from_string(self, value, **kwargs): uploads[self.name] = value
    bucket = SimpleNamespace(name='isolated-test', blob=Blob)
    monkeypatch.setattr(load_ev_cloud.storage, 'Client', lambda: SimpleNamespace(bucket=lambda name: bucket))
    monkeypatch.setenv('DEMO_REPORT_BUCKET', 'isolated-test')
    async def failed_seed(self): raise RuntimeError('Simulated failure after collecting a request')
    monkeypatch.setattr(load_ev_cloud.Workload, 'exercise', failed_seed)
    work = load_ev_cloud.Workload.__new__(load_ev_cloud.Workload)
    work.samples = [{'operation': 'route', 'phase': 'warmup', 'scenario': 'healthy',
        'status': 503, 'server_ms': 250, 'client_ms': 260, 'mode': 'no_decision', 'unsafe': False}]
    work.aux, work.cars, work.background_errors = [], [], []
    work.run_id, work.url = 'partial', 'https://isolated.invalid'
    asyncio.run(work.run())
    report = json.loads(uploads['ev-supervisor/partial/report.json'])
    assert report['terminal_errors'] == ['RuntimeError']
    assert report['strict_normal_load_passed'] is False
    assert json.loads(uploads['ev-supervisor/partial/samples.jsonl'])['status'] == 503
