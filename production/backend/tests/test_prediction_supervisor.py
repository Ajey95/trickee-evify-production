from datetime import datetime, timedelta

import pytest

from app.config import get_settings
from app.models import Fleet, Vehicle, Telemetry, Prediction, Driver, User, MobileLocationPoint
from app.services import prediction_supervisor as supervisor


@pytest.fixture(autouse=True)
def test_cadence(monkeypatch):
    monkeypatch.setattr(get_settings(), "supervisor_model_cadence_seconds", 5)


def seed_window(db, *, now=None, historical_vehicle=False):
    now = now or datetime.utcnow()
    fleet = Fleet(name='Supervisor test', city='Surat')
    if historical_vehicle:
        # Rehearse the actual old DDL; current mappings may acquire new columns.
        from sqlalchemy import text
        from uuid import uuid4
        db.add(fleet); db.flush()
        vehicle_id = str(uuid4())
        db.execute(text("""INSERT INTO vehicles
            (id,fleet_id,vehicle_code,make,model,battery_capacity_kwh,max_range_km,
             battery_chemistry,manufacture_year,safety_revision,is_active,created_at,updated_at)
            VALUES (:id,:fleet,'SUP-1','Evify','S1 Pro',1.824,85,'LFP',2024,0,true,:now,:now)"""),
            {"id": vehicle_id, "fleet": fleet.id, "now": now})
        vehicle = db.get(Vehicle, vehicle_id)
    else:
        vehicle = Vehicle(fleet=fleet, vehicle_code='SUP-1', battery_capacity_kwh=1.824, max_range_km=85)
    driver = Driver(fleet=fleet, driver_code='SUP-D', full_name='Driver')
    user = User(fleet=fleet, driver=driver, email='sup@example.test', full_name='Ops', role='trickee_admin')
    db.add_all([vehicle, driver, user]); db.flush()
    rows = []
    for i in range(20):
        row = Telemetry(vehicle_id=vehicle.id, driver_id=driver.id, recorded_at=now-timedelta(seconds=(19-i)*5),
                        soc=50, current=3, battery_voltage=52, speed=20, temp_max=30, soh=95, lat=21.17, lng=72.83,
                        charge_plug=False, ignition_on=True, regen_status=False, throttle_status=True,
                        cycle_count=12, cell_imbalance_mv=5, wh_throughput=20,
                        power=156, power_density=.08, temp_rise_rate=0, voltage_sag_v=1, r_internal_mohm=55,
                        minute_of_day=500, day_of_week=1,
                        input_quality={'version': 1, 'source': 'evify', 'missing_fields': [], 'current_source': 'pack', 'bms_fault_active': False})
        row.input_quality = {**row.input_quality, "bms_observed_at": row.recorded_at.isoformat()+"Z"}
        db.add(row); rows.append(row)
    db.flush()
    prediction = Prediction(vehicle_id=vehicle.id, driver_id=driver.id, predicted_at=now,
                            actual_soc=50, predicted_delta_soc=-.1, predicted_next_soc=49.9,
                            dynamic_range_km=40, predicted_range_km=39.9, soh_factor=.95,
                            thermal_factor=1, aggression_factor=.98, window_size=20,
                            input_quality={'version': 1, 'policy_version': 'ev-supervisor-v1',
                                           'sample_ids': [r.id for r in rows],
                                           'input_end_at': now.isoformat()})
    db.add(prediction); db.commit()
    return now, vehicle, rows, prediction, driver, user


def test_only_fresh_bound_model_prediction_can_authorize(db_session):
    now, vehicle, rows, prediction, *_ = seed_window(db_session)
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result['mode'] == 'verified'
    assert result['can_authorize'] is True
    assert result['range_lower_km'] < 39.9
    prediction.input_quality = None; db_session.commit()
    assert supervisor.supervise_vehicle(db_session, vehicle, now=now)['can_authorize'] is False


@pytest.mark.parametrize('fault', ['stale', 'future', 'gap', 'missing', 'legacy', 'soc_jump', 'nonfinite', 'proxy_current', 'zero_health'])
def test_invalid_window_cannot_authorize(db_session, fault):
    now, vehicle, rows, prediction, *_ = seed_window(db_session)
    if fault == 'stale': now += timedelta(minutes=5)
    if fault == 'future': rows[-1].recorded_at = now+timedelta(minutes=1)
    if fault == 'gap': rows[0].recorded_at -= timedelta(minutes=5)
    if fault == 'missing': rows[-1].regen_status = None
    if fault == 'legacy': rows[-1].input_quality = None
    if fault == 'soc_jump': rows[-1].soc = 90
    if fault == 'nonfinite': rows[-1].current = float('inf')
    if fault == 'zero_health': rows[-1].soh = 0
    if fault == 'proxy_current': rows[-1].input_quality = {'version': 1, 'source': 'evify', 'current_source': 'mcu_dc'}
    db_session.commit()
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result['can_authorize'] is False
    assert result['reason_codes']


@pytest.mark.parametrize('fault', ['stale', 'mismatch', 'nonfinite', 'negative_range', 'soc_outlier', 'soc_range_disagreement'])
def test_bad_cached_prediction_does_not_bypass_supervisor(db_session, fault):
    now, vehicle, rows, prediction, *_ = seed_window(db_session)
    if fault == 'stale': prediction.predicted_at -= timedelta(minutes=2)
    if fault == 'mismatch': prediction.input_quality = {**prediction.input_quality, 'sample_ids': ['other']}
    if fault == 'nonfinite': prediction.predicted_range_km = float('inf')
    if fault == 'negative_range': prediction.predicted_range_km = -10
    if fault == 'soc_range_disagreement': prediction.predicted_range_km = 84
    if fault == 'soc_outlier': prediction.predicted_next_soc = 99
    db_session.commit()
    assert supervisor.supervise_vehicle(db_session, vehicle, now=now)['can_authorize'] is False


def add_gps(db, vehicle, driver, user, anchor, *, gap=False):
    for i in range(9):
        if gap and i in (3, 4, 5): continue
        db.add(MobileLocationPoint(vehicle_id=vehicle.id, driver_id=driver.id, user_id=user.id,
                                  lat=21.17+i*.0002, lng=72.83, accuracy_m=5, speed_mps=4.4,
                                  captured_at=anchor+timedelta(seconds=i*5)))
    db.commit()


def test_gps_fallback_consumes_since_anchor_and_never_approves(db_session):
    anchor, vehicle, rows, _, driver, user = seed_window(db_session)
    add_gps(db_session, vehicle, driver, user, anchor)
    result = supervisor.supervise_vehicle(db_session, vehicle, now=anchor+timedelta(seconds=40))
    assert result['mode'] == 'estimated'
    assert result['source'] == 'gps_vehicle_baseline'
    assert 0 < result['estimated_soc_pct'] < 50
    assert result['range_lower_km'] > 0
    assert result['can_authorize'] is False


def test_gps_gap_prevents_fallback(db_session):
    anchor, vehicle, rows, _, driver, user = seed_window(db_session)
    add_gps(db_session, vehicle, driver, user, anchor, gap=True)
    result = supervisor.supervise_vehicle(db_session, vehicle, now=anchor+timedelta(seconds=40))
    assert result['mode'] == 'unavailable'
    assert result['range_lower_km'] is None


def test_battery_fault_cannot_be_hidden_by_good_gps(db_session):
    anchor, vehicle, rows, _, driver, user = seed_window(db_session)
    rows[-1].temp_max = 80; db_session.commit()
    add_gps(db_session, vehicle, driver, user, anchor)
    result = supervisor.supervise_vehicle(db_session, vehicle, now=anchor+timedelta(seconds=40))
    assert result['mode'] == 'fault'
    assert result['range_lower_km'] is None


def test_expired_and_over_budget_decisions_are_withdrawn():
    now = datetime.utcnow()
    result = {'mode': 'verified', 'can_authorize': True, 'expires_at': (now-timedelta(seconds=1)).isoformat(),
              'reason_codes': [], 'range_lower_km': 40}
    assert supervisor.guard_decision(result, now=now)['can_authorize'] is False
    result['expires_at'] = (now+timedelta(seconds=10)).isoformat()
    assert supervisor.guard_decision(result, now=now, elapsed_ms=201)['can_authorize'] is False


def test_inference_refuses_old_window_before_running_model(db_session):
    from app.services.ai_engine import AiEngine
    now, vehicle, rows, *_ = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    engine = AiEngine.__new__(AiEngine)
    engine.ready = True
    engine.model = object()
    with pytest.raises(ValueError, match='stale_telemetry'):
        engine.infer_vehicle(db_session, vehicle)


def test_unconfigured_model_cadence_prevents_approval(db_session, monkeypatch):
    now, vehicle, *_ = seed_window(db_session)
    monkeypatch.setattr(get_settings(), 'supervisor_model_cadence_seconds', None)
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert not result['can_authorize']
    assert 'model_cadence_unconfigured' in result['reason_codes']


def test_latched_fault_cannot_be_cleared_by_new_healthy_window(db_session):
    now, vehicle, *_ = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'
    db_session.commit()
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result['mode'] == 'fault'
    assert result['can_authorize'] is False


def test_inference_window_rejects_hot_battery(db_session):
    now, _, rows, *_ = seed_window(db_session)
    rows[-1].temp_max = 80
    assert 'battery_fault' in supervisor.validate_window(rows, now=now)


def test_safety_hold_clear_requires_review_and_invalidates_old_prediction(db_session):
    from app.routers.predictions import SafetyHoldReviewRequest, clear_safety_hold
    from app.models import SecurityEvent
    now, vehicle, rows, prediction, driver, user = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'
    vehicle.safety_hold_at = rows[0].recorded_at-timedelta(seconds=1)
    db_session.commit()
    request = SafetyHoldReviewRequest(inspection_confirmed=True, review_note='Bench inspection and fault clearance verified.')
    result = clear_safety_hold(vehicle.id, request, db_session, user)
    assert result['data']['safety_hold_active'] is False
    assert db_session.query(SecurityEvent).filter_by(event_type='vehicle_safety_hold_cleared').count() == 1
    assert supervisor.supervise_vehicle(db_session, vehicle)['can_authorize'] is False


def test_committed_fault_is_not_hidden_by_vehicle_identity_cache(db_session):
    from sqlalchemy import text
    now, vehicle, *_ = seed_window(db_session)
    assert vehicle.safety_hold_reason is None
    with db_session.bind.begin() as connection:
        connection.execute(text('UPDATE vehicles SET safety_hold_reason=:reason WHERE id=:id'),
                           {'reason': 'reported_battery_fault', 'id': vehicle.id})
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result['mode'] == 'fault'
    assert not result['can_authorize']


def test_clearance_cannot_erase_new_fault_committed_during_review(db_session, monkeypatch):
    from sqlalchemy import text
    from fastapi import HTTPException
    from app.routers import predictions
    now, vehicle, rows, _, _, user = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'; vehicle.safety_hold_at = rows[0].recorded_at-timedelta(seconds=1)
    db_session.commit()
    actual = predictions.validate_window
    def validate(rows):
        result = actual(rows)
        with db_session.bind.begin() as connection:
            connection.execute(text('UPDATE vehicles SET safety_hold_reason=:reason,safety_hold_at=:at WHERE id=:id'),
                               {'reason': 'hot_battery', 'at': datetime.utcnow(), 'id': vehicle.id})
        return result
    monkeypatch.setattr(predictions, 'validate_window', validate)
    payload = predictions.SafetyHoldReviewRequest(inspection_confirmed=True, review_note='Previously observed physical inspection evidence.')
    with pytest.raises(HTTPException) as exc:
        predictions.clear_safety_hold(vehicle.id, payload, db_session, user)
    assert exc.value.status_code == 409
    assert db_session.execute(text('SELECT safety_hold_reason FROM vehicles WHERE id=:id'), {'id': vehicle.id}).scalar() == 'hot_battery'


def test_broken_model_asset_does_not_prevent_fallback_service_start(monkeypatch):
    from app.services.ai_engine import AiEngine
    def broken_asset(self):
        raise RuntimeError('Invalid checkpoint fixture')
    monkeypatch.setattr(AiEngine, 'load', broken_asset)
    engine = AiEngine()
    assert engine.ready is False
    assert engine.model is None


def test_gps_heartbeat_cannot_refresh_old_bms_signals(db_session):
    now, vehicle, rows, *_ = seed_window(db_session)
    for row in rows:
        row.input_quality = {**row.input_quality, 'bms_observed_at': min(row.recorded_at, now-timedelta(seconds=40)).isoformat()}
    db_session.commit()
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert not result['can_authorize']
    assert 'stale_bms_signals' in result['reason_codes']


def test_unknown_bms_observation_time_cannot_authorize(db_session):
    now, vehicle, rows, *_ = seed_window(db_session)
    rows[-1].input_quality = {key: value for key, value in rows[-1].input_quality.items() if key != 'bms_observed_at'}
    db_session.commit()
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert not result['can_authorize']
    assert 'bms_observation_time_unknown' in result['reason_codes']


def test_permit_expires_with_oldest_required_bms_observation(db_session):
    now, vehicle, rows, *_ = seed_window(db_session)
    for row in rows:
        row.input_quality = {**row.input_quality, 'bms_observed_at': (row.recorded_at-timedelta(seconds=14)).isoformat()}
    db_session.commit()
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result['can_authorize'] is True
    assert supervisor.timestamp(result['expires_at']) == now+timedelta(seconds=1)
    assert not supervisor.guard_decision(result, now=now+timedelta(seconds=2))['can_authorize']


@pytest.mark.parametrize('offset,reason', [(5, 'discontinuous_bms_window'), (10, 'discontinuous_bms_window'),
                                          (2, 'bms_cadence_mismatch')])
def test_healthy_packet_times_cannot_mask_bad_bms_sequence(db_session, offset, reason):
    now, vehicle, rows, *_ = seed_window(db_session)
    rows[-1].input_quality = {**rows[-1].input_quality, 'bms_observed_at': (now-timedelta(seconds=offset)).isoformat()}
    db_session.commit()
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result['can_authorize'] is False
    assert reason in result['reason_codes']


def test_fallback_uses_bms_anchor_time_not_newer_gps_packet_time(db_session):
    now, vehicle, rows, _, driver, user = seed_window(db_session)
    anchor_at = now-timedelta(seconds=40)
    for row in rows:
        row.input_quality = {**row.input_quality, "bms_observed_at": min(row.recorded_at, anchor_at).isoformat()+"Z"}
    db_session.commit()
    add_gps(db_session, vehicle, driver, user, anchor_at)
    result = supervisor.supervise_vehicle(db_session, vehicle, now=now)
    assert result["mode"] == "estimated"
    assert result["anchor_at"] == anchor_at.isoformat()+"Z"
    assert result["estimated_soc_pct"] < 50
