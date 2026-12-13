"""Read-only, dated alert projections. Never create/send/resolve application events."""
from collections import defaultdict
from datetime import date
from hashlib import sha256

from app.services.activity_metrics import bounds, instant
from app.services.closing_battery import numeric

VERSION = 'fleet-alert-evidence-v1'
TITLES = {
    'odometer_reset_or_rollover': 'Distance counter reset or reversal',
    'odometer_implausible_jump': 'Implausible distance counter jump',
    'odometer_stuck_during_movement': 'Distance counter unchanged during movement',
    'odometer_unit_assumed': 'Distance unit needs provider confirmation',
    'same_time_conflict': 'Conflicting readings at the same time',
    'gps_impossible_jump': 'Implausible position jump',
    'coordinate_masking_unconfirmed': 'GPS distance meaning needs confirmation',
}
SIGNALS = {'soc': 'battery percentage', 'soh': 'battery health', 'temp_max': 'battery temperature',
           'battery_voltage': 'battery voltage', 'energy_kwh': 'energy', 'current': 'current',
           'mode': 'operating mode', 'ignition_on': 'ignition', 'cycles': 'battery cycles',
           'reported_wh_km': 'reported energy consumption', 'charge_counter_kwh': 'charging energy counter'}


def title(rule):
    if rule in TITLES:
        return TITLES[rule]
    for key, label in SIGNALS.items():
        if rule == 'missing_or_unresolved_' + key:
            return f'{label.capitalize()} evidence unavailable'
        for suffix, explanation in [('stale_measurement_clock', 'measurement clock is stale'),
                                    ('future_measurement_clock', 'measurement clock is ahead'),
                                    ('same_time_signal_conflict', 'readings conflict')]:
            if rule == key + '_' + suffix:
                return f'{label.capitalize()} {explanation}'
    return 'Source values need review'


def project(vehicle, source, start, end):
    """One quality notice per rule/field, plus latest low SOC and coverage notices.

    First/last times are original observation windows, not processing times. Untimed
    checks and daily inventory estimates deliberately have no event timestamp.
    """
    rows = []
    a, b = bounds(start, end)
    period = dict(start=str(start), end=str(end), timezone='Asia/Kolkata')
    common = dict(vehicle_id=vehicle['vehicle_id'], vehicle_code=vehicle['source_vehicle'],
                  oem=vehicle['oem'], driver_name=None, driver_id=None, is_resolved=False,
                  source_period=vehicle.get('provider_period'), selection_period=period,
                  evidence_cutoff=(source or {}).get('source_period', {}).get('end'),
                  activity_revision=(source or {}).get('revision'),
                  known_at=(source or {}).get('known_at'), resolution_kind='session_dismissal',
                  notification_status='No notification event attached', version=VERSION)

    def add(key, **values):
        identity=f"{vehicle['vehicle_id']}:{start}:{end}:{key}:{common['activity_revision']}"
        rows.append(dict(common, id='activity-alert-'+sha256(identity.encode()).hexdigest()[:24],
                         created_at=None, ended_at=None, soc_at_alert=None, **values))

    if not source or source.get('reason'):
        add('unavailable', alert_type='source_coverage', title='Source evidence needs verification',
            evidence_type='unavailable', time_basis='source_period',
            message='The source evidence bundle could not be validated for this vehicle and period. Recorded alerts cannot be assessed; an empty result does not mean normal operation.',
            reason='Matching source evidence is missing or failed validation for this vehicle and date range.',
            source_error=(source or {}).get('reason') or 'No source-bound evidence is available.',
            suggested_action='Ask your data provider or workspace administrator to restore the matching source records before relying on these observations.',
            severity='review', metrics={}, limitations=['No physical battery condition or driver behaviour is established.'])
        return rows

    groups = defaultdict(list)
    selected = source.get('alert_days') or {}
    if not selected:
        add('no-source-days', alert_type='source_coverage', title='No provider records in the selected period',
            evidence_type='unavailable', time_basis='source_period', severity='review',
            message='No source days are available in this date range. Missing observations are not evidence of parking, zero work or a healthy battery.',
            reason='The selected period has no source-bound provider records.',
            suggested_action='Check the original evidence cutoff and choose a covered period or obtain additional provider records.',
            metrics={}, limitations=['Processing time is not fresh vehicle evidence.'])
    elif all(day.get('has_qualified_location') is False for day in selected.values()):
        add('position-unavailable', alert_type='source_coverage', title='No qualified vehicle position',
            evidence_type='unavailable', time_basis='source_period', severity='review',
            message=f"No qualified source position is available across {len(selected)} source day(s) in the selected period. Vehicle placement, road-path reconstruction and nearby charging access cannot be established from these records.",
            reason='The selected provider records have no qualified position fixes; this does not establish the vehicle was stationary.',
            suggested_action='Obtain a fresh valid location or a separately reported position before planning location-dependent work.',
            metrics=dict(source_days=len(selected)), limitations=['Illustrative planning locations are not observed GPS evidence.'])
    for day, data in selected.items():
        for issue in data.get('issues', []):
            # Reject invalid/reversed/outside windows; untimed source checks remain untimed.
            first, last = instant(issue.get('start')), instant(issue.get('end'))
            if (issue.get('start') and not first) or (issue.get('end') and not last):
                continue
            if first and last and first > last:
                continue
            if first and (first >= b or (last or first) < a):
                continue
            groups[(issue.get('rule') or 'unknown', issue.get('field'))].append((day, issue))
    for (rule, field), items in sorted(groups.items(), key=lambda item:str(item[0])):
        unique = {i.get('id') or f'{day}:{i.get("start")}:{i.get("end")}': i for day, i in items}
        issues = list(unique.values())
        first = min((instant(i['start']) for i in issues if instant(i.get('start'))), default=None)
        last = max((instant(i['end']) for i in issues if instant(i.get('end'))), default=first)
        counts = [numeric(i.get('count')) for i in issues]
        count = int(sum(counts)) if all(n is not None and n >= 0 and n.is_integer() for n in counts) else None
        days = sorted({day for day, _ in items})
        messages = list(dict.fromkeys(i.get('message') for i in issues if i.get('message')))
        metrics = sorted({m for i in issues for m in (i.get('affected_metrics') or [])})
        examples = [dict(start=i.get('start'), end=i.get('end'), values=i['calculation'], units=i.get('units'))
                    for i in issues if i.get('calculation')][:3]
        heading=title(rule)
        add('quality:'+rule+':'+str(field), alert_type='source_quality', title=heading,
            evidence_type='calculated', time_basis='source_window' if first else 'source_period',
            message=f"{heading}. {' '.join(messages)} Affects {', '.join(metrics) or 'source interpretation'} across {len(days)} source day(s), {days[0]}–{days[-1]}.",
            reason='Source validation checks flagged the observations; this is not a diagnosed vehicle fault.',
            suggested_action=next((i['guidance'] for i in issues if i.get('guidance')), 'Confirm the original values and timestamps with the provider before planning from this signal.'),
            severity='high' if any(i.get('severity')=='red' for i in issues) else 'review',
            first_observation=first.isoformat() if first else None,
            last_observation=last.isoformat() if last else None,
            metrics=dict(flagged_checks=count, affected_source_days=len(days), affected_metrics=metrics),
            source_field=field, rule=rule, calculation_examples=examples,
            limitations=['Counts describe source checks, not physical incidents. Times mark the first/last flagged observations; no continuous fault between them is implied.'],
            **{'source_time': first.isoformat() if first else None})

    samples = [sample for sample in (source.get('closing_observations') or {}).values()
               if instant(sample.get('at')) and a <= instant(sample['at']) < b
               and numeric(sample.get('value')) is not None and 0 <= numeric(sample['value']) <= 100]
    latest = max(samples, key=lambda sample:instant(sample['at']), default=None)
    if latest and numeric(latest['value']) < 25:
        soc=numeric(latest['value'])
        add('low-soc', alert_type='low_soc', title='Low battery in latest available observation',
            evidence_type='provider_recorded', time_basis='source_observation', source_time=latest['at'],
            first_observation=latest['at'], last_observation=latest['at'],
            message=f"Latest qualified SOC observation is {soc:.2f}%, below the 25.00% planning review threshold. This is dated source evidence, not the vehicle's current charge.",
            reason='Latest qualified battery percentage in the selected period is below the review threshold.',
            suggested_action='Obtain a fresh battery reading and check next-route energy and charging access before allocating work.',
            severity='high', metrics=dict(soc_pct=soc, review_below_pct=25), source_field=latest.get('source_field'),
            source_value=latest.get('raw_value'), source_clock=latest.get('source_clock'),
            limitations=[latest.get('unit_basis') or 'Provider unit interpretation needs confirmation.', 'No parking, paid charging, charger availability or driver responsibility is established.'])

    covered = [numeric(d.get('covered_seconds')) for d in selected.values()]
    if selected and all(n is not None and 0 <= n <= 86400 for n in covered):
        days = (date.fromisoformat(str(end))-date.fromisoformat(str(start))).days+1
        minutes = round(sum(covered)/60, 2)
        percent = round(sum(covered)/(days*86400)*100, 2)
        if percent < 80:
            add('coverage', alert_type='source_coverage', title='Recording coverage is incomplete',
                evidence_type='calculated', time_basis='source_period',
                message=f"Qualified interval coverage is {percent:.2f}% of the selected {days} calendar day(s): {minutes:,.2f} minutes covered. Gaps and dates outside the provider period do not establish parking, waiting or zero work.",
                reason='Less than 80% of the selected calendar period has qualified interval coverage; this is a review threshold, not an uptime score.',
                suggested_action='Inspect recording gaps and the provider cutoff; obtain missing records before comparing full-day utilisation.',
                severity='review', metrics=dict(covered_minutes=minutes, coverage_pct=percent, selected_days=days, source_days=len(selected)),
                limitations=['Coverage measures accepted source intervals, not GPS freshness or a complete activity record.'])

    work = max(vehicle.get('days') or [], key=lambda d:d['date'], default=None)
    if work and work['date'] not in (source.get('closing_observations') or {}):
        ledger=work.get('battery_ledger') or {};capacity=numeric(ledger.get('usable_kwh'));stock=numeric(ledger.get('closing_kwh'))
        soc=round(stock/capacity*100,2) if capacity and capacity>0 and stock is not None and 0<=stock<=capacity else None
        if soc is not None and soc < 25:
            add('planning-soc', alert_type='battery_plan', title='Estimated closing battery needs a charging plan',
                evidence_type='estimated', time_basis='planning_day', planning_date=work['date'],
                message=f"The shared ledger estimates {soc:.2f}% closing battery ({stock:.2f} of {capacity:.2f} kWh) on {work['date']}, below the 25.00% planning threshold. No qualified provider close is available for that day.",
                reason='Estimated closing inventory is below the planning review threshold.',
                suggested_action='Review the shared charging plan and obtain a battery reading; do not treat this estimate as a physical low-battery incident.',
                severity='review', metrics=dict(estimated_soc_pct=soc, closing_kwh=stock, capacity_kwh=capacity),
                limitations=['Daily inventory is a planning estimate. No event time, electricity purchase or completed charging is inferred.'])
    return rows


def ordered(rows):
    # Dated source observations first; undated reviews never borrow processing time.
    def key(row):
        at=instant(row.get('source_time'))
        return (at is not None, at.timestamp() if at else float('-inf'), row['id'])
    return sorted(rows, key=key, reverse=True)
