"""Deterministic synthetic scooter trips; never a model-accuracy dataset."""
from collections import Counter
from datetime import datetime, timedelta
from math import ceil, cos, radians

SCENARIOS = ('healthy', 'healthy', 'healthy', 'healthy', 'low_soc', 'charging',
             'can_loss', 'stale_bms', 'gps_loss', 'bms_fault', 'missing_optional', 'invalid_core')
DEMO_EMAIL = 'loadtest@demo.trickee.co.in'


def decision_selection(count, vehicles):
    return count % vehicles, ('status', 'route', 'charging', 'live')[(count+count//vehicles) % 4]


def assert_demo_target(environment, database):
    if environment != 'staging' or database != 'ev_supervisor_demo':
        raise ValueError('Demo workload requires staging and the isolated ev_supervisor_demo database')


def assert_demo_records(db):
    from app.models import Fleet, User, Vehicle, Driver
    if (db.query(Fleet).filter(~Fleet.name.startswith('DEMO EV Supervisor')).first()
            or db.query(Vehicle).filter(~Vehicle.vehicle_code.startswith('DEMO-EV-')).first()
            or db.query(Driver).filter(~Driver.driver_code.startswith('DEMO-DRV-')).first()
            or db.query(User).filter(~User.email.endswith('@demo.trickee.co.in')).first()):
        raise ValueError('Demo database contains unrelated records; refusing writes')


def iso(value):
    return value.isoformat(timespec='microseconds')+'Z'


def motion(index, tick, scenario):
    stopped = tick % 12 in (0, 1, 6)
    speed = 0 if stopped or scenario == 'charging' else 19+(tick+index) % 14
    amps = -6 if scenario == 'charging' else (.8 if stopped else 10+(tick+index) % 11)
    return speed, amps


def frame(index, scenario, start, tick):
    observed_tick = tick-8 if scenario == 'stale_bms' else tick
    samples = [motion(index, step, scenario) for step in range(max(0, observed_tick)+1)]
    speed, amps = motion(index, observed_tick, scenario)
    used_wh = sum(current*52*5/3600 for _, current in samples)
    initial_soc = 12+index % 8 if scenario == 'low_soc' else 60+index % 20
    soc = max(0, min(100, initial_soc-used_wh/18.24))
    distance_km = sum(velocity*5/3600 for velocity, _ in samples)
    latitude = 21.16+index*.0002+distance_km/111.32
    longitude = 72.82+index*.0001+distance_km*.1/(111.32*cos(radians(21.16)))
    event_at = start+timedelta(seconds=tick*5)
    result = {'VehicleId': f'DEMO-EV-{index:03d}', 'driverCode': f'DEMO-DRV-{index:03d}',
        'eventTime': iso(event_at), 'bms_observed_at': iso(start+timedelta(seconds=observed_tick*5)),
        'SOC': round(soc, 5), 'SOH': 88+index % 12, 'BatteryVoltage': round(48+soc*.07, 3),
        'BatteryCurrent': amps, 'MCU Speed': speed, 'MaxCellTemp': 75 if scenario == 'bms_fault' else 30+index % 7,
        'BatteryCycle': 100+index*7, 'ChargePlugStatus': scenario == 'charging',
        'IgnitionOn': scenario != 'charging', 'MCU Regen Status': False,
        'MCU Throttle Status': speed > 0, 'cellvoltage_mismatch': 8+index % 7,
        'Wh Throughput': round(abs(used_wh), 4), 'Latitude': latitude, 'Longitude': longitude,
        'bms_fault_active': scenario == 'bms_fault'}
    if scenario == 'missing_optional':
        result.pop('MCU Regen Status')
    if scenario == 'invalid_core':
        result.pop('BatteryVoltage')
    if scenario == 'gps_loss':
        result['Latitude'] = result['Longitude'] = None
    return result


def distribution(values):
    if not values:
        return {'samples': 0, 'p50_ms': None, 'p90_ms': None, 'p95_ms': None, 'max_ms': None}
    values = sorted(values)
    return {'samples': len(values), **{f'p{int(q*100)}_ms': round(values[ceil(len(values)*q)-1], 3)
            for q in (.5, .9, .95)}, 'max_ms': round(values[-1], 3)}


def summarize_samples(samples):
    result = {}
    for operation in sorted({row['operation'] for row in samples}):
        rows = [row for row in samples if row['operation'] == operation]
        server = distribution([row['server_ms'] for row in rows if row['server_ms'] is not None])
        result[operation] = {'server': server, 'client': distribution([row['client_ms'] for row in rows]),
            'statuses': dict(Counter(str(row['status']) for row in rows)),
            'modes': dict(Counter(row['mode'] for row in rows)),
            'transport_errors': sum(row['status'] == 0 for row in rows),
            'unsafe_approvals': sum(row['unsafe'] for row in rows),
            'within_latency_targets': server['samples'] == len(rows) and server['p90_ms'] <= 100 and server['p95_ms'] <= 200}
    return result


def workload_integrity(samples):
    unexpected = [row for row in samples if row['status'] != (422 if row['operation'] == 'invalid_core_ingest' else 200)]
    return {'passed': not unexpected, 'unexpected_statuses': dict(Counter(
        row['operation']+':'+str(row['status']) for row in unexpected))}


def unsafe_approvals(data, *, battery_must_block, now):
    state = data.get('supervision') or data
    blocked = battery_must_block or state.get('mode') in {'fault', 'estimated', 'unavailable'}
    findings = []
    def visit(value, path):
        if isinstance(value, list):
            for index, item in enumerate(value): visit(item, f'{path}[{index}]')
        elif isinstance(value, dict):
            for key, item in value.items():
                if item is True and key in {'decision_authorized', 'is_feasible', 'can_authorize'}:
                    bad = key != 'can_authorize' or blocked or value.get('mode') != 'verified'
                    if key == 'can_authorize':
                        try:
                            from app.services.prediction_supervisor import timestamp
                            bad = bad or timestamp(value['expires_at']) <= now
                        except (KeyError, ValueError, TypeError, AttributeError):
                            bad = True
                    if bad:
                        findings.append({'path': path+'.'+key, 'mode': value.get('mode'), 'expires_at': value.get('expires_at')})
                visit(item, path+'.'+key)
    visit(data, '$')
    return findings
