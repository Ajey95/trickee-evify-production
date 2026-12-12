"""Fleet-scoped views over immutable status evidence and unchanged estimated charges."""
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from math import isfinite
from zoneinfo import ZoneInfo

from app.services.charging_observations import VERSION, canonical
from app.services.vehicle_activity import instant

TZ = ZoneInfo('Asia/Kolkata')
CATALOGUE = Path(__file__).parents[1] / 'data/provider_charging_activity_v1.json'


@lru_cache(maxsize=1)
def catalogue():
    try:
        value = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        if not isinstance(value, dict) or not isinstance(value.get('vehicles'), dict):
            return None
        body = {k: v for k, v in value.items() if k != 'projection_fingerprint'}
        if value.get('version') != VERSION or sha256(canonical(body).encode()).hexdigest() != value.get('projection_fingerprint'):
            return None
        return value
    except (OSError, ValueError, TypeError):
        return None


def recorded_for_asset(asset, start, end):
    data = catalogue()
    missing = dict(supported=False, reason='Charging source projection needs verification', periods=[], daily={})
    if not data:
        return missing
    mapping = asset.mapping or {}
    alignment = (mapping.get('dealer_profile') or {}).get('work_alignment') or {}
    history = mapping.get('oem_history') or {}
    source = data['vehicles'].get(asset.external_asset_id)
    # A matching display code alone must never attach this dataset's evidence to another account.
    recorded=mapping.get('recorded_activity') or {}
    bound=bool(source and recorded.get('source_sha256') and recorded.get('evidence_cutoff') and recorded.get('source_sha256')==source.get('source_sha256') and recorded.get('evidence_cutoff')==source.get('evidence_cutoff') and getattr(asset,'source',None)=='dealer-demo-history')
    legacy=alignment.get('activity_source_fingerprint')==data['source_fingerprint'] and history.get('dataset_version')==data['dataset_version']
    if (not source or not (bound or legacy)
            or (mapping.get('oem_profile') or {}).get('oem') != source['oem']):
        return {**missing, 'reason': 'Account is not bound to this immutable charging-status source'}
    begin = datetime.combine(start, time.min, TZ)
    finish = datetime.combine(end + timedelta(days=1), time.min, TZ)
    periods = []
    for period in source['periods']:
        if instant(period['last_observation']) >= begin and instant(period['first_observation']) < finish:
            periods.append({**period, 'source_values': [json.loads(v) for v in period['source_values']],
                            'counted_in_range': str(start) <= period['count_date'] <= str(end),
                            'evidence_type': 'provider_recorded'})
    return {**{k: v for k, v in source.items() if k not in ('periods', 'daily')},
            'periods': periods, 'daily': {day: row for day, row in source['daily'].items() if str(start) <= day <= str(end)},
            'source_fingerprint': data['source_fingerprint'], 'projection_fingerprint': data['projection_fingerprint']}


def _estimate(vehicle, day, charge, index):
    started = ended = None
    duration = charge.get('duration_minutes')
    try:
        if isinstance(duration, bool) or not isfinite(float(duration)) or not 0 <= float(duration) <= 1440:
            duration = None
    except (TypeError, ValueError):
        duration = None
    try:
        started = datetime.fromisoformat(day['date'] + 'T' + charge['time'])
        started = started.replace(tzinfo=TZ) if started.tzinfo is None else started.astimezone(TZ)
        if started.date().isoformat() != day['date']:
            raise ValueError('Ledger time conflicts with its assigned day')
        ended = started + timedelta(minutes=float(duration)) if duration is not None else None
    except (ValueError, TypeError, KeyError, OverflowError):
        started = ended = None
    try:
        power=round(float(charge['kwh'])/(float(duration)/60),4) if duration and float(charge['kwh'])>=0 and isfinite(float(charge['kwh'])) else None
    except (TypeError,ValueError,KeyError,OverflowError):power=None
    return dict(id=f"estimated:{vehicle['vehicle_id']}:{day['date']}:{index}:{charge.get('reference') or ''}",
                vehicle_id=vehicle['vehicle_id'], vehicle=vehicle['source_vehicle'], oem=vehicle['oem'],
                date=day['date'], evidence_type='estimated', source_field='work_ledger.charges',
                source_value='Estimated charging ledger entry', source_reference=charge.get('reference'),
                first_observation=None, last_observation=None, sample_count=None,
                estimated_start=started.isoformat() if started else None,
                estimated_end=ended.isoformat() if ended else None,
                estimated_duration_minutes=duration, modelled_wall_kwh=charge.get('kwh'), modelled_battery_kwh=charge.get('battery_delivered_kwh'), modelled_average_power_kw=power, session_boundaries_confirmed=False,
                boundary_status='assumed', activity_revision=vehicle.get('activity_revision'))


def charging_projection(vehicles, start, end):
    first, last = date.fromisoformat(str(start)), date.fromisoformat(str(end))
    dates = [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    coverage, recorded, estimated, series = [], [], [], []
    for vehicle in vehicles:
        source = vehicle.get('recorded_charging') or dict(supported=False, reason='Charging source mapping unavailable', daily={}, periods=[])
        scoped_daily = {day: row for day, row in source.get('daily', {}).items() if str(first) <= day <= str(last)}
        valid = sum(row['valid_observations'] for row in scoped_daily.values())
        positive = sum(row['charging_observations'] for row in scoped_daily.values())
        status = ('charging_observed' if positive else 'no_charging_observed' if valid else 'no_valid_observations') if source['supported'] else 'unavailable'
        coverage.append(dict(vehicle_id=vehicle['vehicle_id'], vehicle=vehicle['source_vehicle'], oem=vehicle['oem'],
                             status=status, supported=source['supported'], reason=source.get('reason'),
                             source_field=source.get('source_field'), source_clock=source.get('source_clock'),
                             source_value_counts=source.get('raw_value_counts'), source_file=source.get('source_file'),
                             source_sha256=source.get('source_sha256'), evidence_cutoff=source.get('evidence_cutoff'),
                             valid_observations=valid, charging_observations=positive,
                             daily=scoped_daily, median_cadence_seconds=source.get('median_cadence_seconds'),
                             max_gap_seconds=source.get('max_gap_seconds'), gap_rule=source.get('gap_rule'),
                             quality=source.get('quality')))
        for row in source.get('periods', []):
            a, b = instant(row['first_observation']), instant(row['last_observation'])
            if a is None or b is None or a >= datetime.combine(last + timedelta(days=1), time.min, TZ) or b < datetime.combine(first, time.min, TZ):
                continue
            recorded.append({**row, 'vehicle_id': vehicle['vehicle_id'], 'vehicle': vehicle['source_vehicle'], 'oem': vehicle['oem'],
                             'evidence_type': 'provider_recorded', 'source_field': source['source_field'],
                             'source_clock': source['source_clock'], 'source_file': source['source_file'],
                             'source_sha256': source['source_sha256'], 'max_gap_seconds': source['max_gap_seconds'],
                             'counted_in_range': str(first) <= row['count_date'] <= str(last)})
        for day in vehicle['days']:
            if day['date'] in dates:
                estimated.extend(_estimate(vehicle, day, charge, index) for index, charge in enumerate(day['charges']))
    for day in dates:
        observed = [v for v in coverage if v['daily'].get(day, {}).get('valid_observations', 0)]
        starts = [p for p in recorded if p['count_date'] == day]
        continuing = [p for p in recorded if p['count_date'] < day <= instant(p['last_observation']).astimezone(TZ).date().isoformat()]
        plans = [p for p in estimated if p['date'] == day]
        ledger_vehicles = sum(any(d['date'] == day for d in v['days']) for v in vehicles)
        series.append(dict(date=day, recorded_periods=len(starts) if observed else None,
                           estimated_sessions=len(plans) if ledger_vehicles else None,
                           recorded_available_vehicles=len(observed), selected_vehicles=len(vehicles),
                           estimated_available_vehicles=ledger_vehicles,
                           charging_observations=sum(v['daily'].get(day, {}).get('charging_observations', 0) for v in observed),
                           recorded_ids=[p['id'] for p in starts], continuing_ids=[p['id'] for p in continuing],
                           estimated_ids=[p['id'] for p in plans]))
    counted = [p for p in recorded if p['counted_in_range']]
    return dict(version=VERSION, timezone='Asia/Kolkata', decision_authorized=False, period=dict(start=str(first), end=str(last)),
                series=series, vehicles=coverage, recorded_periods=recorded, estimated_sessions=estimated,
                totals=dict(recorded_periods=len(counted) if any(v['valid_observations'] for v in coverage) else None,
                            estimated_sessions=len(estimated) if any(v['days'] for v in vehicles) else None,
                            recorded_available_vehicles=sum(v['valid_observations'] > 0 for v in coverage),
                            selected_vehicles=len(vehicles)),
                count_convention='Count each observed period once, on the Asia/Kolkata date of its first charging observation. Grouping precedes date filtering; continuing periods are shown but not counted again.',
                limitation='Recorded means supported provider status observations, not a confirmed complete physical session. Missing intervals are not filled. Status alone does not establish recommendation compliance, purchased/delivered electricity, cost, payment or AC/DC charger type.')
