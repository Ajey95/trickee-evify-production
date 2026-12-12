"""Reproducible charging-status periods, never energy, purchases or recommendations."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil
from statistics import median
from zoneinfo import ZoneInfo

from app.services.vehicle_activity import instant

VERSION = 'charging-status-periods-v1'
TZ = ZoneInfo('Asia/Kolkata')
POLICIES = {
    'montra': dict(field='vehicle_status', clock='event_utc_time', positive='CHARGING', negative={'STOP', 'MOVING', 'IDLE'}),
    'mahindra': dict(field='state', clock='last_connected', positive='CHARGING', negative={'IDLE', 'DRIVING'}),
    'piaggio': dict(field='battery_charging', clock='can_timestamp', positive=True, negative={False}),
}
UNSUPPORTED = {
    'jsa': ('battery_state', 'Numeric battery_state meanings have no verified provider dictionary; codes are not interpreted.'),
    'bajaj': ('ESS_BMS_iOvercharge_St_B_signal', 'An overcharge protection flag does not identify ordinary charging.'),
    'euler': ('vehicle_mode', 'Numeric vehicle_mode meanings have no verified charging-state dictionary.'),
}
GAP_RULE = 'Three times the median positive gap between distinct valid source-clock instants for this vehicle, rounded up to whole seconds and bounded to 60–600 seconds. Cadence uses the complete fixed source period, not the selected chart window. With fewer than two clock instants, a positive observation stands alone.'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def status(oem, value):
    policy = POLICIES.get(oem)
    if not policy:
        return None, None
    if oem == 'piaggio':
        return (value, str(value).lower()) if isinstance(value, bool) else (None, canonical(value))
    label = value.strip().upper() if isinstance(value, str) else None
    return (True if label == policy['positive'] else False if label in policy['negative'] else None), label


def row_ranges(ordinals):
    result = []
    for ordinal in sorted(set(ordinals)):
        if result and ordinal == result[-1][1] + 1:
            result[-1][1] = ordinal
        else:
            result.append([ordinal, ordinal])
    return result


def derive_vehicle(oem, vehicle, rows, file_hash, cutoff):
    cutoff = instant(cutoff)
    if cutoff is None:
        raise ValueError('An explicit aware evidence cutoff is required')
    policy = POLICIES.get(oem)
    field = policy['field'] if policy else UNSUPPORTED.get(oem, ('unknown', 'Charging mapping unavailable'))[0]
    raw_values = Counter(canonical(row.get(field)) for row in rows)
    result = dict(vehicle=vehicle, oem=oem, supported=bool(policy), source_file=oem + '.parquet',
                  source_sha256=file_hash, source_field=field, source_clock=policy['clock'] if policy else None,
                  raw_value_counts=dict(sorted(raw_values.items())), raw_rows=len(rows), periods=[], daily={},
                  evidence_cutoff=cutoff.isoformat(), policy_version=VERSION, gap_rule=GAP_RULE)
    if not policy:
        result.update(reason=UNSUPPORTED.get(oem, ('unknown', 'Charging mapping unavailable'))[1], quality={},
                      median_cadence_seconds=None, max_gap_seconds=None)
        return result

    cadence_times = set()
    for row in rows:
        at, received = instant(row.get(policy['clock'])), instant(row.get('recorded_at'))
        if at and received and at <= cutoff and received <= cutoff and (at - received).total_seconds() <= 5:
            cadence_times.add(at)
    ordered_times = sorted(cadence_times)
    gaps = [(b - a).total_seconds() for a, b in zip(ordered_times, ordered_times[1:]) if b > a]
    cadence = median(gaps) if gaps else None
    limit = min(600, max(60, ceil(cadence * 3))) if cadence is not None else 0
    result.update(median_cadence_seconds=cadence, max_gap_seconds=limit)
    quality = Counter(raw_rows=len(rows))
    grouped = defaultdict(list)
    partition = 0
    previous = None
    for index, row in enumerate(rows):
        at, received = instant(row.get(policy['clock'])), instant(row.get('recorded_at'))
        value, label = status(oem, row.get(field))
        if value is True:
            quality['raw_charging_rows'] += 1
        if (at and at > cutoff) or (received and received > cutoff):
            quality['after_cutoff_rows'] += 1
            continue
        reason = None
        if at is None or received is None:
            quality['invalid_clock_rows'] += 1
            reason = 'missing_or_invalid_clock'
        elif (at - received).total_seconds() > 5:
            quality['future_clock_rows'] += 1
            reason = 'future_source_clock'
        elif (received - at).total_seconds() > max(60, limit):
            quality['stale_clock_rows'] += 1
            reason = 'stale_source_clock'
        if reason:
            # A packet clock can mark uncertainty, never create a fresh charging observation.
            anchor = received or at
            if anchor is None:
                partition += 1
                quality['unplaced_clock_gaps'] += 1
                continue
            at, value, label = anchor, None, reason
        if previous and at < previous:
            quality['out_of_order_rows'] += 1
        previous = at
        grouped[at].append(dict(value=value, label=label, raw=row.get(field),
                                ordinal=row.get('source_row', index), partition=partition))

    points = []
    for at, samples in sorted(grouped.items()):
        labels = {s['label'] for s in samples}
        conflict = len(labels) > 1
        if conflict:
            quality['conflicting_instants'] += 1
            quality['conflicting_rows'] += len(samples)
        else:
            quality['duplicate_rows'] += len(samples) - 1
        value = samples[0]['value'] if not conflict else None
        points.append(dict(at=at, value=value, samples=samples,
                           partition=tuple(sorted({s['partition'] for s in samples})), conflict=conflict))
        local = at.astimezone(TZ).date().isoformat()
        day = result['daily'].setdefault(local, dict(valid_observations=0, charging_observations=0,
                                                    unknown_observations=0, conflicting_instants=0,
                                                    first_observation=None, last_observation=None))
        if value is None:
            day['unknown_observations'] += 1
        else:
            day['valid_observations'] += 1
            day['charging_observations'] += int(value)
            day['first_observation'] = day['first_observation'] or at.isoformat()
            day['last_observation'] = at.isoformat()
        day['conflicting_instants'] += int(conflict)
    quality['valid_status_instants'] = sum(d['valid_observations'] for d in result['daily'].values())
    quality['charging_instants'] = sum(d['charging_observations'] for d in result['daily'].values())
    quality['excessive_observation_gaps'] = sum((b['at'] - a['at']).total_seconds() > limit for a, b in zip(points, points[1:]))
    result['quality'] = dict(quality)

    def boundary(edge, other):
        if other is None:
            return dict(status='incomplete', reason='source_edge_or_cutoff', gap_seconds=None)
        seconds = abs((edge['at'] - other['at']).total_seconds())
        same_partition = edge['partition'] == other['partition']
        bracketed = other['value'] is False and same_partition and seconds <= limit
        reason = 'non_charging_status' if bracketed else 'excessive_gap' if seconds > limit else 'unplaced_clock_gap' if not same_partition else 'unknown_or_conflicting_status'
        return dict(status='bracketed' if bracketed else 'incomplete', reason=reason,
                    observed_at=other['at'].isoformat(), gap_seconds=seconds)

    run, before = [], None

    def emit(after):
        if not run:
            return
        first, last = run[0], run[-1]
        first_at, last_at = first['at'].isoformat(), last['at'].isoformat()
        begin, end = boundary(first, before), boundary(last, after)
        sample_gaps = [(b['at'] - a['at']).total_seconds() for a, b in zip(run, run[1:])]
        samples = [sample for point in run for sample in point['samples']]
        result['periods'].append(dict(
            id=sha256(f'{VERSION}:{file_hash}:{vehicle}:{first_at}:{last_at}'.encode()).hexdigest()[:24],
            first_observation=first_at, last_observation=last_at,
            count_date=first['at'].astimezone(TZ).date().isoformat(),
            observed_span_seconds=(last['at'] - first['at']).total_seconds(),
            sample_count=len(run), raw_sample_count=len(samples),
            source_values=sorted({canonical(s['raw']) for s in samples}),
            source_row_ranges=row_ranges([s['ordinal'] for s in samples]),
            max_internal_gap_seconds=max(sample_gaps, default=None),
            start_boundary=begin, end_boundary=end,
            boundary_status='status_changes_bracketed' if begin['status'] == end['status'] == 'bracketed' else 'incomplete',
            session_boundaries_confirmed=False,
        ))

    for index, point in enumerate(points):
        if point['value'] is True:
            if run and ((point['at'] - run[-1]['at']).total_seconds() > limit or point['partition'] != run[-1]['partition']):
                emit(point)
                run = []
            if not run:
                before = points[index - 1] if index else None
            run.append(point)
        else:
            emit(point)
            run = []
    emit(None)
    return result
