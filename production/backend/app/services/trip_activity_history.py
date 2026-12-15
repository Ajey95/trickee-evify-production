"""Read-only historical SOC and activity, never a replay of the forecast schedule."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from fastapi import HTTPException

from app.services.activity_metrics import finite, qualify
from app.services.soc_history import TZ, history_for_day
from app.services.vehicle_activity import instant
from app.services.waiting_categories import REASONS, LABELS

VERSION = 'trip-activity-history-v1'


def trip_window(trip, report_date):
    """An allocation window is not a confirmed pickup/drop-off boundary."""
    left, right = instant(trip.get('started_at')), instant(trip.get('ended_at'))
    evidence = trip.get('evidence_status') if trip.get('evidence_status') in ('inferred', 'estimated') else 'estimated'
    if not left or not right:
        try:
            left = datetime.fromisoformat(f"{report_date}T{trip['time']}")
            left = left.replace(tzinfo=TZ) if left.tzinfo is None else left.astimezone(TZ)
            minutes = finite(trip.get('moving_minutes'))
            right = left + timedelta(minutes=minutes) if minutes is not None and 0 < minutes <= 1440 else None
        except (ValueError, TypeError, KeyError):
            return None
    if not left or not right or not left < right or (right-left).total_seconds() > 86400:
        return None
    return dict(start=left.isoformat(), end=right.isoformat(), evidence_status=evidence,
                note='Selected work-allocation window; confirmed passenger-trip boundaries are not established.')


def timeline(report_date, provider, *, trip=None, scope='day', application=None):
    history = history_for_day(report_date, provider)
    begin = datetime.combine(report_date, datetime.min.time(), TZ)
    finish = begin + timedelta(days=1)
    allocation = trip_window(trip, report_date) if trip else None
    if scope == 'trip':
        if not allocation:
            raise HTTPException(422, 'This allocation has no usable time window. Open Full day to view available observations.')
        begin, finish = max(begin, instant(allocation['start'])), min(finish, instant(allocation['end']))
        if begin >= finish:
            raise HTTPException(422, 'The allocation does not overlap the selected IST day.')
    cutoff = instant(history['source'].get('evidence_cutoff'))
    changes = defaultdict(list)
    inputs = {}
    seen = set()

    def add(row, kind, evidence, label, source):
        original_start = instant(row.get('start') or row.get('first_observation'))
        original_end = instant(row.get('end') or row.get('last_observation'))
        if not original_start or not original_end:
            return
        a, b = max(begin, original_start), min(finish, original_end)
        if cutoff and source != 'driver_reported':
            b = min(b, cutoff)
        identity = (row.get('id'), original_start, original_end, kind, source)
        if a >= b or identity in seen:
            return
        seen.add(identity)
        key = len(inputs)
        inputs[key] = dict(kind=kind, evidence=evidence, label=label, source=source,
                           reference=str(row.get('id') or f'{source}:{original_start.isoformat()}'),
                           original_start=original_start.isoformat(), original_end=original_end.isoformat(),
                           source_field=row.get('source_field') or row.get('source'),
                           source_values=row.get('source_values') or [], ignition=row.get('ignition'))
        changes[a].append((True, key)); changes[b].append((False, key))

    activity = provider.get('activity') or {}
    for row in activity.get('movement_intervals') or []:
        add(row, 'driving', 'inferred', 'Driving · inferred movement', 'qualified_movement_intervals')
    for blocks in (activity.get('days') or {}).values():
        for row in blocks:
            add(row, 'stationary', 'inferred', 'Stationary · purpose unknown', 'qualified_stationary_index')
    for row in activity.get('ignition_spans') or []:
        add(row, 'ignition', 'recorded', 'OEM ignition observation', 'provider_recorded')
    for row in history['recorded_charging']:
        add(row, 'charging', 'recorded', 'Charging · OEM observed', 'provider_recorded')
    for row in history['inferred_charging']:
        add(row, 'charging_rise', 'inferred', 'Charging possible · SOC rise', 'soc_rise')
    application_exclusions=Counter()
    filtered={}
    for group in ('charging','waiting'):
        filtered[group],excluded=qualify((application or {}).get(group,[]),report_date,report_date)
        application_exclusions.update(excluded)
    for row in filtered['charging']:
        add(row, 'charging', 'recorded', 'Charging · driver reported', 'driver_reported')
    for row in filtered['waiting']:
        reason = REASONS.get(str(row.get('wait_type') or '').strip().lower(), 'reported_unknown')
        add(row, 'reported_wait', 'recorded', LABELS[reason], 'driver_reported')
    if len(inputs) > 50000:
        raise HTTPException(422, 'The selected activity window exceeds the bounded historical reader.')
    changes[begin]; changes[finish]
    active = set(); intervals = []
    clocks = sorted(changes)
    for a, b in zip(clocks, clocks[1:]):
        for entering, key in changes[a]:
            active.add(key) if entering else active.discard(key)
        rows = [inputs[key] for key in sorted(active)]
        kinds = {r['kind'] for r in rows}
        driving = 'driving' in kinds
        if driving and kinds.intersection({'stationary', 'charging', 'reported_wait'}):
            kind, evidence, label = 'unknown', 'unknown', 'Conflicting activity evidence'
        elif 'charging' in kinds:
            kind, evidence = 'charging', 'recorded'
            label = 'Charging · OEM observed' if any(r['kind']=='charging' and r['source']=='provider_recorded' for r in rows) else 'Charging · driver reported'
        elif driving:
            kind, evidence, label = 'driving', 'inferred', 'Driving · inferred movement'
        elif 'reported_wait' in kinds:
            labels = {r['label'] for r in rows if r['kind']=='reported_wait'}
            kind, evidence, label = 'waiting', 'recorded', next(iter(labels)) if len(labels)==1 else 'Reported wait · conflicting reasons'
        elif 'charging_rise' in kinds:
            kind, evidence, label = 'charging', 'inferred', 'Charging possible · SOC rise'
        elif 'stationary' in kinds:
            flags = {r['ignition'] for r in rows if r['kind']=='ignition'}
            kind, evidence = ('parked' if flags == {False} else 'waiting'), 'inferred'
            label = 'Parking · stationary with ignition off' if flags == {False} else 'Stationary · ignition on' if flags == {True} else 'Stationary · purpose unknown'
        else:
            kind, evidence, label = 'unknown', 'unknown', 'Activity unobserved'
        signature = (kind, evidence, label)
        refs = {r['reference'] for r in rows}
        if intervals and intervals[-1]['_signature']==signature and intervals[-1]['end']==a.isoformat():
            current = intervals[-1]; current['end'] = b.isoformat(); current['_references'].update(refs)
        else:
            current = dict(start=a.isoformat(), end=b.isoformat(), kind=kind, label=label, evidence_status=evidence,
                           boundaries_confirmed=False, _signature=signature, _references=refs,
                           sources=[{k:r[k] for k in ('source','source_field','source_values','reference','original_start','original_end')} for r in rows[:16]])
            intervals.append(current)
    totals = Counter()
    for row in intervals:
        row.pop('_signature'); references = sorted(row.pop('_references'))
        row.update(source_count=len(references), source_references=references[:16],
                   duration_minutes=(instant(row['end'])-instant(row['start'])).total_seconds()/60)
        totals[row['kind']] += row['duration_minutes']
    left, right = int(begin.timestamp()*1000), int(finish.timestamp()*1000)
    points = [p for p in history['points'] if left <= p['time'] <= right]
    curve = [p for p in history['curve'] if points and points[0]['time'] <= p['time'] <= points[-1]['time']]
    return dict(version=VERSION, date=str(report_date), timezone='Asia/Kolkata', scope=scope,
                start_time=left, end_time=right, trip_window=allocation, points=points, curve=curve,
                intervals=intervals, duration_minutes=(right-left)/60000,
                activity_minutes={k:totals[k] for k in ('driving','charging','waiting','parked','unknown')},
                first_soc=points[0]['soc'] if points else None, last_soc=points[-1]['soc'] if points else None,
                soc_change_pp=round(points[-1]['soc']-points[0]['soc'],3) if len(points)>1 else None,
                source=history['source'], exclusions=history['excluded'], application_exclusions=dict(application_exclusions),charging_supported=history['charging_supported'],
                recorded_charging=[r for r in history['recorded_charging'] if instant(r['first_observation'])<finish and instant(r['last_observation'])>=begin],
                inferred_charging=[r for r in history['inferred_charging'] if instant(r['first_observation'])<finish and instant(r['last_observation'])>=begin],
                soc_gaps=[r for r in history['connections'] if instant(r['start'])<finish and instant(r['end'])>begin],
                method='Original qualified SOC values and timestamps; no inventory or forecast values fill history. Movement uses accepted positive-distance intervals within the OEM cadence gap limit. Stationary periods use the qualified index; parking requires matching ignition-off observations. OEM charging reuses validated observed-period grouping; sustained SOC rises indicate a possible charging cause only. Driver reports remain separately labelled. Conflicts and unobserved activity stay unknown. Dashed SOC links do not establish intervening activity or a measured road path. All durations are exclusive clipped spans; source bounds remain incomplete. Charging does not establish cost, energy delivered, payment or recommendation compliance.')
