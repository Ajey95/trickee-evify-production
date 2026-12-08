from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException

from app.models import Telemetry
from app.services.evify_adapter import normalize_evify_payload
from app.services.telemetry_ingest import ingest_evify_payload, ingest_evify_payloads_bulk


@pytest.mark.parametrize('bulk', [True, False])
def test_ingest_database_work_does_not_block_the_event_loop(monkeypatch, bulk):
    import asyncio
    import threading
    from types import SimpleNamespace
    from starlette.requests import Request
    from app.routers import telemetry
    main_thread = threading.get_ident()
    def worker_only(*args, **kwargs):
        assert threading.get_ident() != main_thread, 'Database work blocked the event loop'
    async def no_rate_limit(**kwargs): pass
    monkeypatch.setattr(telemetry, 'check_rate_limit', no_rate_limit)
    db = SimpleNamespace(commit=worker_only)
    request = Request({'type': 'http', 'headers': []})
    user = SimpleNamespace(id='test')
    if bulk:
        def store(*args, **kwargs): worker_only(); return []
        monkeypatch.setattr(telemetry, 'ingest_evify_payloads_bulk', store)
        monkeypatch.setattr(telemetry, '_publish_bulk_live_points', worker_only)
        asyncio.run(telemetry.ingest_evify_bulk([{}], request, db, user))
    else:
        def store(*args, **kwargs): worker_only(); return SimpleNamespace(vehicle_id='v', driver_id='d'), None
        def serialize(row): worker_only(); return {}
        monkeypatch.setattr(telemetry, 'ingest_evify_payload', store)
        monkeypatch.setattr(telemetry, 'telemetry_dict', serialize)
        asyncio.run(telemetry.ingest_evify(telemetry.EvifyIngestRequest(payload={}), request, db, user))


@pytest.mark.parametrize('field', ['soc', 'current', 'battery_voltage', 'soh', 'temp_max', 'speed', 'cycle_count', 'charge_plug', 'regen_status'])
def test_missing_signal_stays_unknown(field):
    row = normalize_evify_payload({'RegNo': 'V1', 'eventTime': '2026-12-07T00:00:00Z'})
    assert row[field] is None


@pytest.mark.parametrize('timestamp', [None, '', 'yesterday', '2026-99-99'])
def test_invalid_source_time_is_never_replaced_with_now(timestamp):
    with pytest.raises(ValueError):
        normalize_evify_payload({'RegNo': 'V1', 'eventTime': timestamp})


def test_real_zero_and_false_are_observations_not_missing():
    row = normalize_evify_payload({'RegNo': 'V1', 'eventTime': '2026-12-07T00:00:00Z',
                                   'current': 0, 'Speed': 0, 'soc': 0,
                                   'charge_plug_status': 0, 'regen_status': False})
    assert row['current'] == 0
    assert row['speed'] == 0
    assert row['soc'] == 0
    assert row['charge_plug'] is False
    assert 'current' in row['input_quality']['observed_fields']


@pytest.mark.parametrize('bad', [None, 'broken', float('nan'), float('inf')])
def test_bad_core_input_rejected_before_single_or_bulk_writes(db_session, bad):
    payload = {'RegNo': 'V1', 'eventTime': datetime.utcnow().isoformat(), 'soc': 50,
               'BatteryVoltage': bad, 'current': 3, 'Speed': 20, 'soH': 95, 'maxTemp': 30}
    for ingest, data in [(ingest_evify_payload, payload), (ingest_evify_payloads_bulk, [payload])]:
        with pytest.raises(HTTPException) as exc:
            ingest(db_session, data)
        assert exc.value.status_code == 422
        assert db_session.query(Telemetry).count() == 0


def test_rejected_packet_still_latches_reported_battery_fault(db_session):
    from app.models import Fleet, Vehicle
    vehicle = Vehicle(fleet=Fleet(name='Fault test', city='Surat'), vehicle_code='V1')
    db_session.add(vehicle); db_session.commit()
    with pytest.raises(HTTPException):
        ingest_evify_payload(db_session, {'RegNo': 'V1', 'eventTime': datetime.utcnow().isoformat(),
                                          'bms_fault_active': True})
    db_session.refresh(vehicle)
    assert vehicle.safety_hold_reason == 'reported_battery_fault'


def test_wrong_units_do_not_become_valid_core_measurements():
    row = normalize_evify_payload({'RegNo': 'V1', 'eventTime': datetime.utcnow().isoformat(),
                                   'current': '5 V', 'BatteryVoltage': '52 A', 'Speed': '20 rpm'})
    assert row['current'] is None
    assert row['battery_voltage'] is None
    assert row['speed'] is None


def test_first_hot_packet_latches_newly_created_vehicle(db_session):
    from app.models import Fleet, Vehicle
    db_session.add(Fleet(name='New vehicle fault', city='Surat')); db_session.commit()
    row, _ = ingest_evify_payload(db_session, {'RegNo': 'NEW-HOT', 'eventTime': datetime.utcnow().isoformat(),
        'soc': 50, 'BatteryVoltage': 52, 'current': 3, 'Speed': 0, 'soH': 95, 'maxTemp': 80})
    assert db_session.get(Vehicle, row.vehicle_id).safety_hold_reason == 'hot_battery'


def test_future_packet_cannot_poison_latest_vehicle_window(db_session):
    from datetime import timedelta
    payload = {'RegNo': 'V1', 'eventTime': (datetime.utcnow()+timedelta(days=1)).isoformat(),
               'soc': 50, 'BatteryVoltage': 52, 'current': 3, 'Speed': 20, 'soH': 95, 'maxTemp': 30}
    with pytest.raises(HTTPException) as exc:
        ingest_evify_payload(db_session, payload)
    assert exc.value.status_code == 422


@pytest.mark.parametrize('bulk', [False, True])
def test_trusted_ingest_cannot_bind_a_driver_from_another_fleet(db_session, bulk):
    from app.models import Driver, Fleet, User
    own, other = Fleet(name='Own', city='Fixture'), Fleet(name='Other', city='Fixture')
    user = User(fleet=own, email='binding@example.test', full_name='Operator', role='fleet_operator')
    foreign = Driver(fleet=other, driver_code='FOREIGN-DRIVER', full_name='Other driver')
    db_session.add_all([user, foreign]); db_session.commit()
    payload = {'RegNo': 'OWN-VEHICLE', 'driverID': foreign.driver_code, 'eventTime': datetime.utcnow().isoformat(),
               'soc': 50, 'BatteryVoltage': 52, 'current': 3, 'Speed': 20, 'soH': 95, 'maxTemp': 30}
    with pytest.raises(HTTPException) as exc:
        (ingest_evify_payloads_bulk(db_session, [payload], user=user) if bulk else ingest_evify_payload(db_session, payload, user=user))
    assert exc.value.status_code == 403


def test_zero_health_is_not_replaced_with_healthy_derived_values():
    from app.services.physics import compute_r_internal_mohm, compute_range_factors
    assert compute_r_internal_mohm(0, 0) == 82.5
    assert compute_range_factors(soc=50, soh=0, temp_max=30, power_density=0, max_range_km=85)['dynamic_range_km'] == 0

@pytest.mark.parametrize("bulk", [False, True])
@pytest.mark.parametrize("invalid", [False, True])
def test_fault_observation_is_latched_once_even_after_review(db_session, bulk, invalid):
    from app.models import Fleet, Vehicle

    db_session.add(Vehicle(fleet=Fleet(name="Fault replay fleet", city="Fixture"), vehicle_code="FAULT-RETRY"))
    db_session.commit()
    vehicle = db_session.query(Vehicle).filter_by(vehicle_code="FAULT-RETRY").one()
    observed = datetime.utcnow()
    packet = {"RegNo": vehicle.vehicle_code, "eventTime": observed.isoformat(),
              "soc": 50, "BatteryVoltage": 52, "current": 3, "Speed": 0, "soh": 95,
              "maxTemp": 30, "bms_fault_active": True}
    if invalid:
        del packet["BatteryVoltage"]

    def ingest(payload):
        if bulk:
            ingest_evify_payloads_bulk(db_session, [payload])
        else:
            ingest_evify_payload(db_session, payload)

    def submit(payload):
        if invalid:
            with pytest.raises(HTTPException) as error:
                ingest(payload)
            assert error.value.status_code == 422
        else:
            ingest(payload)
            db_session.commit()
        db_session.refresh(vehicle)

    submit(packet)
    assert vehicle.safety_revision == 1
    hold_at = vehicle.safety_hold_at
    submit(packet)
    assert vehicle.safety_revision == 1 and vehicle.safety_hold_at == hold_at
    vehicle.safety_hold_reason = None
    vehicle.safety_reviewed_at = datetime.utcnow()
    vehicle.safety_revision = 2
    db_session.commit()
    submit(packet)
    assert vehicle.safety_hold_reason is None and vehicle.safety_revision == 2
    submit({**packet, "eventTime": (observed + timedelta(milliseconds=100)).isoformat()})
    assert vehicle.safety_hold_reason == "reported_battery_fault" and vehicle.safety_revision == 3


def test_old_reviewed_fault_sample_is_not_reapplied_after_ledger_migration(db_session):
    from app.models import Fleet, Vehicle

    vehicle = Vehicle(fleet=Fleet(name="Historical fault fixture", city="Fixture"), vehicle_code="LEGACY-RETRY")
    db_session.add(vehicle)
    db_session.commit()
    observed = datetime.utcnow() - timedelta(seconds=2)
    packet = {"RegNo": vehicle.vehicle_code, "eventTime": observed.isoformat(),
              "bms_observed_at": observed.isoformat(), "soc": 50, "BatteryVoltage": 52,
              "current": 3, "Speed": 20, "soh": 95, "maxTemp": 30, "bms_fault_active": True}
    db_session.add(Telemetry(vehicle_id=vehicle.id, recorded_at=observed, created_at=observed, soc=50, battery_voltage=52,
                             current=3, speed=20, soh=95, temp_max=30, input_quality={
                                 "bms_fault_active": True, "bms_observed_at": observed.isoformat() + "Z",
                             }))
    vehicle.safety_reviewed_at = datetime.utcnow()
    vehicle.safety_revision = 4
    db_session.commit()

    ingest_evify_payload(db_session, packet)
    db_session.refresh(vehicle)
    assert vehicle.safety_hold_reason is None and vehicle.safety_revision == 4
