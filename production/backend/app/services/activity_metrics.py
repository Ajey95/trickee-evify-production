"""Read-only duration evidence. Recommendations and money never prove outcomes."""
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import gzip
import io
import json
import os
import re

from sqlalchemy import or_
from app.models import MobileChargingSession, MobileWaitEvent, Vehicle, Driver
from app.services.vehicle_activity import instant

VERSION = 'activity-duration-evidence-v1'
APPLICATION_INTERVAL_LIMIT=50000
TZ = ZoneInfo('Asia/Kolkata')
UNSUPPORTED = ('time_saved_min', 'extra_orders_enabled', 'low_soc_risks_avoided',
               'optimized_charging_sessions', 'charge_minutes_captured',
               'charge_value_captured_inr', 'charging_kwh_captured', 'operating_value_inr')
LABELS = {
    'recorded_charging_minutes': 'Recorded charging duration',
    'modelled_charging_minutes': 'Modelled charging duration',
    'inferred_stationary_minutes': 'Inferred stationary duration—purpose unknown',
    'recorded_waiting_minutes': 'Recorded waiting duration',
    'assumed_turnaround_minutes': 'Assumed turnaround time',
    'charging_during_recorded_waiting_minutes': 'Charging during recorded waiting',
    'charging_during_inferred_stationary_minutes': 'Charging during inferred stationary time',
    'recorded_charging_sessions': 'Application charging sessions',
    'observed_charging_periods': 'Observed charging periods',
    'modelled_charging_sessions': 'Modelled charging sessions',
}


def bounds(start, end):
    return (datetime.combine(date.fromisoformat(str(start)), time.min, TZ),
            datetime.combine(date.fromisoformat(str(end)) + timedelta(days=1), time.min, TZ))


def utc(value):
    # Application tables store naive UTC; provider and projected intervals must be aware.
    return value.replace(tzinfo=timezone.utc).isoformat() if isinstance(value, datetime) and value.tzinfo is None else value.isoformat() if isinstance(value, datetime) else value


def finite(value):
    try:
        return float(value) if value is not None and not isinstance(value, bool) and isfinite(float(value)) else None
    except (ValueError, TypeError, OverflowError):
        return None


def qualify(rows, start, end, *, as_of=None):
    """Clip known intervals; latest known identity revision wins, then union for duration."""
    begin, finish = bounds(start, end)
    cutoff = instant(as_of) if as_of else None
    latest, excluded = {}, Counter()
    for row in rows:
        known = instant(row.get('known_at'))
        if cutoff and (known is None or known > cutoff):
            excluded['Revision not known at historical cutoff'] += 1
            continue
        key = (row.get('vehicle_id'), row.get('source'), row['id'])
        previous = latest.get(key)
        if previous and previous != row and known == instant(previous.get('known_at')):
            latest[key] = {**row, 'invalid_reason': 'Conflicting revisions at the same timestamp'}
        elif previous is None or (known or datetime.min.replace(tzinfo=timezone.utc)) > (instant(previous.get('known_at')) or datetime.min.replace(tzinfo=timezone.utc)):
            latest[key] = row
    accepted = []
    for row in latest.values():
        a, b = instant(row.get('start')), instant(row.get('end'))
        reason = row.get('invalid_reason')
        if b and instant(row.get('known_at')) and b>instant(row['known_at']):reason='Reported end is later than the recorded version timestamp'
        if row.get('status') in ('cancelled', 'superseded', 'revised'):
            reason = 'Cancelled or superseded interval'
        if not a or not b or b < a or (b == a and not row.get('observation_span')):
            reason = reason or 'Missing, incomplete or nonpositive timestamps'
        if reason:
            excluded[reason] += 1
            continue
        if a >= finish or b < begin or (b == begin and b != a):
            continue
        accepted.append({**row, 'original_start': a.isoformat(), 'original_end': b.isoformat(),
                         'start': max(a, begin).isoformat(), 'end': min(b, finish).isoformat()})
    return accepted, dict(excluded)


def union(rows):
    by_vehicle = defaultdict(list)
    for row in rows:
        by_vehicle[row['vehicle_id']].append((instant(row['start']), instant(row['end'])))
    result = []
    for vehicle, spans in by_vehicle.items():
        merged = []
        for a, b in sorted(spans):
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
            else:
                merged.append((a, b))
        result.extend((vehicle, a, b) for a, b in merged)
    return result


def duration(rows):
    totals=defaultdict(float)
    for vehicle,a,b in union(rows):totals[vehicle]+=(b-a).total_seconds()/60
    return round(sum(round(value,2) for value in totals.values()),2)


def overlap(charging, waiting):
    left, right = union(charging), union(waiting)
    matches = []
    for vehicle, a, b in left:
        for other, c, d in right:
            if vehicle == other and min(b, d) > max(a, c):
                matches.append(dict(id=f'{vehicle}:{max(a,c)}', vehicle_id=vehicle, start=max(a,c).isoformat(), end=min(b,d).isoformat()))
    return duration(matches)


def metric(key, value, classification, period, *, rows=(), selected=0, available=0, reasons=(), exclusions=None, assumptions=()):
    return dict(value=value, unit='count' if key.endswith(('sessions','periods')) else 'min', label=LABELS.get(key, key.replace('_', ' ')),
                classification=classification if value is not None else 'unavailable',
                source_status=sorted({r.get('source_status', classification) for r in rows}),
                period=period, coverage=dict(selected_vehicles=selected, available_vehicles=available,
                    contributing_vehicles=len({r['vehicle_id'] for r in rows}), partial=available < selected or bool(exclusions)),
                contributing_records=len(rows), records=list(rows)[:10], evidence_limit=10,
                calculation_version=VERSION, unavailable_reasons=list(reasons) if value is None else [],
                exclusions=exclusions or {}, assumptions=list(assumptions))


def duration_metrics(start, end, *, charging=(), waiting=(), stationary=(), modelled=(),
                     recorded_available=0, stationary_available=0, modelled_available=0, selected=0, turnaround=None, as_of=None):
    period=dict(start=str(start), end=str(end), timezone='Asia/Kolkata', as_of=as_of)
    groups, exclusions = {}, {}
    for key, rows in [('charging', charging), ('waiting', waiting), ('stationary', stationary), ('modelled', modelled)]:
        groups[key], exclusions[key] = qualify(rows, start, end, as_of=as_of)
    result = {}
    for key, group, classification, available in [
        ('recorded_charging_minutes', 'charging', 'recorded', recorded_available),
        ('recorded_waiting_minutes', 'waiting', 'recorded', 0),
        ('inferred_stationary_minutes', 'stationary', 'inferred', stationary_available),
        ('modelled_charging_minutes', 'modelled', 'modelled', modelled_available)]:
        rows = groups[group]
        available = max(available, len({r['vehicle_id'] for r in rows}))
        valid = bool(rows) or (available > 0 and not exclusions[group])
        assumptions = ['Observed span between qualified charging readings; exact physical session boundaries unconfirmed.'] if group == 'charging' else ['Stationary purpose unknown; gaps excluded. Qualified speed/odometer and ignition support intervals, not coordinate repetition alone. Sensor health is not independently verified.'] if group == 'stationary' else ['Unchanged battery ledger duration; energy/power/loss assumptions remain in the source calculation. No visit, purchase or payment proven.'] if group == 'modelled' else ['Driver-reported application intervals; not independently verified.']
        result[key] = metric(key, duration(rows) if valid else None, classification, period, rows=rows,
                             selected=selected, available=available, exclusions=exclusions[group], assumptions=assumptions,
                             reasons=[f'No qualifying {group} intervals or source coverage for this vehicle and period.'])
    for key, group in [('recorded_charging_sessions', 'charging'), ('modelled_charging_sessions', 'modelled')]:
        # Observed periods count on their original first-observation date, once in IST.
        rows=[r for r in groups[group] if group!='charging' or r.get('source')=='mobile_charging_sessions']
        count=sum(str(start) <= instant(r['original_start']).astimezone(TZ).date().isoformat() <= str(end) for r in rows)
        basis=result['recorded_charging_minutes' if group=='charging' else 'modelled_charging_minutes']
        result[key]=metric(key, count if (rows or group=='modelled' and basis['value'] is not None) else None, 'recorded' if group=='charging' else 'modelled', period,
                           rows=rows, selected=selected, available=basis['coverage']['available_vehicles'], reasons=basis['unavailable_reasons'],
                           assumptions=['Count original starts once in Asia/Kolkata. Provider entries are observed periods, not confirmed complete physical sessions.'])
    observed=[r for r in groups['charging'] if r.get('source_status')=='provider_recorded']
    result['observed_charging_periods']=metric('observed_charging_periods',sum(str(start)<=instant(r['original_start']).astimezone(TZ).date().isoformat()<=str(end) for r in observed) if recorded_available else None,'recorded',period,rows=observed,selected=selected,available=recorded_available,reasons=['No supported provider charging-status coverage.'])
    for key, other in [('charging_during_recorded_waiting_minutes', 'waiting'), ('charging_during_inferred_stationary_minutes', 'stationary')]:
        rows=groups[other]; charges=groups['charging']
        result[key]=metric(key, overlap(charges, rows) if {r['vehicle_id'] for r in charges}&{r['vehicle_id'] for r in rows} else None, 'recorded' if other=='waiting' else 'inferred', period,
                           rows=charges+rows, selected=selected, available=len({r['vehicle_id'] for r in rows} & {r['vehicle_id'] for r in charges}),
                           reasons=['Qualified charging and independent waiting/stationary intervals for the same vehicle are required.'],
                           assumptions=['Union intervals per vehicle, intersect, then sum. Overlap is not time saved. Modelled charging is excluded.'])
    result['assumed_turnaround_minutes']=metric('assumed_turnaround_minutes', turnaround, 'modelled', period,
        selected=selected, available=modelled_available, reasons=['Turnaround inputs unavailable.'], assumptions=['Sum explicit work-trip turnaround allowances. Legacy planning uses 3 minutes per illustrated trip. Never used as waiting, overlap or savings evidence.'])
    for key in UNSUPPORTED:
        result[key]=metric(key, None, 'unavailable', period, selected=selected,
            reasons=['No qualifying intervention, counterfactual and recorded outcome evidence. Charging expenditure, duration, resolved alerts and evaluations do not establish a benefit.'])
    return result


def application_intervals(db, vehicle_ids, start, end, *, as_of=None):
    """Two batched, vehicle-scoped reads; no financial receipts or driver PII."""
    result={'charging': [], 'waiting': []}
    if not vehicle_ids:
        return result
    a,b=bounds(start,end);a=a.astimezone(timezone.utc).replace(tzinfo=None);b=b.astimezone(timezone.utc).replace(tzinfo=None)
    for model, group in [(MobileChargingSession,'charging'),(MobileWaitEvent,'waiting')]:
        query=db.query(model).join(Vehicle,Vehicle.id==model.vehicle_id).join(Driver,Driver.id==model.driver_id).filter(Driver.fleet_id==Vehicle.fleet_id,model.vehicle_id.in_(vehicle_ids),model.started_at<b,
            or_(model.ended_at>=a,model.ended_at.is_(None)))
        for index,row in enumerate(query.order_by(model.started_at,model.id).limit(APPLICATION_INTERVAL_LIMIT+1).yield_per(256)):
            if index>=APPLICATION_INTERVAL_LIMIT:
                from fastapi import HTTPException
                raise HTTPException(422,'Narrow the reporting period or vehicle selection; too many application intervals')
            context=row.context or {}
            # Mutable tables cannot reconstruct a version preceding their latest update.
            known=row.updated_at or row.created_at
            result[group].append(dict(id=row.id,vehicle_id=row.vehicle_id,driver_id=row.driver_id,start=utc(row.started_at),end=utc(row.ended_at),
                known_at=utc(known),source=model.__tablename__,source_status='driver_reported',
                status='cancelled' if context.get('cancelled_at') else 'superseded' if context.get('superseded_by') else 'completed' if row.ended_at else 'incomplete',
                invalid_reason='Scenario-tagged application record' if context.get('demo_only') or context.get('provenance') in ('declared_scenario','demo_scenario') else 'Vehicle unspecified at session start' if context.get('start_vehicle_unspecified') else None,
                documented_duration_seconds=row.duration_seconds,wait_type=getattr(row,'wait_type',None)))
    return result


def dataset_metrics(vehicles,start,end,db=None,app=None):
    from app.services.charging_activity import charging_projection
    projection=charging_projection(vehicles,start,end)
    charging=[];modelled=[];stationary=[];stationary_vehicles=set();turnaround=0.;turnaround_known=bool(vehicles) and all(v['days'] for v in vehicles)
    for record in projection['recorded_periods']:
        charging.append(dict(id=record['id'],vehicle_id=record['vehicle_id'],start=record['first_observation'],end=record['last_observation'],
            source=record['source_field'],source_status='provider_recorded',observation_span=True,
            source_values=record.get('source_values'),max_gap_seconds=record.get('max_gap_seconds'),sample_count=record.get('sample_count'),
            source_reference=record.get('source_sha256'),boundary_status=record.get('boundary_status')))
    for record in projection['estimated_sessions']:
        modelled.append(dict(id=record['id'],vehicle_id=record['vehicle_id'],start=record['estimated_start'],end=record['estimated_end'],
            modelled_wall_kwh=record.get('modelled_wall_kwh'),modelled_battery_kwh=record.get('modelled_battery_kwh'),modelled_average_power_kw=record.get('modelled_average_power_kw'),source=record['source_field'],source_status='estimated',source_reference=record.get('source_reference'),activity_revision=record.get('activity_revision')))
    for v in vehicles:
        for day in v['days']+[dict(date=key,trips=[]) for key in (v.get('stationary_evidence') or {}) if key not in {d['date'] for d in v['days']}]:
            if v.get('stationary_source') or day.get('activity_version')=='recorded-distance-v3':turnaround_known=False
            intervals=day.get('history_intervals')
            if v.get('stationary_evidence') is not None:
                intervals=v['stationary_evidence'].get(day['date'])
            if isinstance(intervals,list):
                stationary_vehicles.add(v['vehicle_id'])
                for i,block in enumerate(intervals):
                    if block.get('state') in ('waiting','stationary','parked'):
                        stationary.append(dict(id=block.get('id') or f"{v['vehicle_id']}:{day['date']}:{i}",vehicle_id=v['vehicle_id'],start=block.get('start'),end=block.get('end'),
                            source='qualified_activity.states',source_status='inferred',activity_revision=v.get('activity_revision'),source_state=block['state'],
                            boundary_status='incomplete',first_observation=block.get('first_observation'),last_observation=block.get('last_observation'),known_at=(v.get('stationary_source') or {}).get('known_at'),max_observation_gap_seconds=(v.get('stationary_source') or {}).get('max_gap_seconds',600)))
            for trip in day.get('trips',[]):
                value=finite(trip.get('turnaround_minutes'))
                if value is None or value<0:turnaround_known=False
                else:turnaround+=value
    app=app if app is not None else application_intervals(db,[v['vehicle_id'] for v in vehicles],start,end) if db is not None else dict(charging=[],waiting=[])
    metrics=duration_metrics(start,end,charging=charging+app['charging'],waiting=app['waiting'],stationary=stationary,modelled=modelled,
        recorded_available=projection['totals']['recorded_available_vehicles'],stationary_available=len(stationary_vehicles),
        modelled_available=sum(bool(v['days']) for v in vehicles),selected=len(vehicles),turnaround=round(turnaround,2) if turnaround_known else None)
    metrics['modelled_charging_sessions']=metric('modelled_charging_sessions',projection['totals']['estimated_sessions'] if any(v['days'] for v in vehicles) else None,'modelled',dict(start=str(start),end=str(end),timezone='Asia/Kolkata'),rows=modelled,selected=len(vehicles),available=sum(bool(v['days']) for v in vehicles),reasons=['Modelled charging ledger unavailable.'],assumptions=['Count ledger entries on their assigned IST workday, independently of whether their duration is known. No actual station visit is established.'])
    coverage=[{k:row.get(k) for k in ('vehicle','oem','source_field','source_clock','valid_observations','charging_observations','status','reason','evidence_cutoff','max_gap_seconds','median_cadence_seconds')} for row in projection['vehicles']]
    for key in ('recorded_charging_minutes','observed_charging_periods'):
        metrics[key]['source_coverage']=coverage
        if projection['totals']['recorded_available_vehicles']:
            metrics[key]['source_status']=sorted(set(metrics[key]['source_status'])|{'provider_recorded'})
            metrics[key]['assumptions'].append('Zero means no positive charging span/period observed in available records, not proof that charging never occurred.')
    for key in ('modelled_charging_minutes','modelled_charging_sessions'):
        if metrics[key]['value'] is not None and not metrics[key]['source_status']:metrics[key]['source_status']=['estimated']
    if metrics['inferred_stationary_minutes']['value'] is not None and not metrics['inferred_stationary_minutes']['source_status']:metrics['inferred_stationary_minutes']['source_status']=['inferred']
    for value in metrics.values():
        value['source_periods']=[dict(vehicle_id=v['vehicle_id'],provider_period=v.get('provider_period') or (v.get('stationary_source') or {}).get('source_period'),reporting_at=v.get('reporting_at') or (v.get('stationary_source') or {}).get('known_at'),activity_revision=v.get('activity_revision') or (v.get('stationary_source') or {}).get('revision')) for v in vehicles]
        missing=[v.get('stationary_source',{}).get('reason') for v in vehicles if v.get('stationary_source',{}).get('reason')]
        if value['value'] is None:value['unavailable_reasons'].extend(missing)
        value['coverage']['incomplete_days']=sum((v.get('stationary_source') or {}).get('incomplete_days',0) for v in vehicles)
        if value['coverage']['incomplete_days']:value['coverage']['partial']=True
    return metrics


@lru_cache(maxsize=64)
def _checked_archive(path,expected,size,modified):
    return sha256(Path(path).read_bytes()).hexdigest()==expected


@lru_cache(maxsize=4)
def _stationary_manifest(path,size,modified):
    manifest=json.loads(gzip.decompress(Path(path).read_bytes()))
    body={k:v for k,v in manifest.items() if k!='revision'}
    digest=sha256(json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    if digest!=manifest.get('revision'):raise ValueError('Stationary manifest digest mismatch')
    return manifest


@lru_cache(maxsize=32)
def _stationary_catalogue(path,size,modified):
    return json.loads(gzip.decompress(Path(path).read_bytes()))


def recorded_stationary(asset,start,end,include_pace=False,include_closing=False,include_movements=False,include_ignition=False,ignition_start=None,include_alerts=False,include_signals=False,include_soc=False,include_distance=False,include_movement_intervals=False,include_routes=False):
    """Reuse the existing v3 stationary index, bound to its immutable source archive."""
    activation=(asset.mapping or {}).get('recorded_activity') or {}
    try:
        binding_mode='recorded_revision'
        if not activation:
            from app.services.fleet_evidence import deployment_activation
            activation=deployment_activation(asset)
            if not activation:return None
            binding_mode='read_only_deployment'
        location=os.environ.get('DATASET_EVIDENCE_DIR')
        if not location:raise ValueError('Qualified stationary evidence bundle is not mounted')
        root=Path(location).resolve()
        manifest_path=root/'manifest.json.gz';manifest_stat=manifest_path.stat()
        manifest=_stationary_manifest(str(manifest_path),manifest_stat.st_size,manifest_stat.st_mtime_ns)
        digest=manifest['revision']
        code=asset.external_asset_id;meta=manifest['vehicles'].get(code)
        if (not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',code) or not meta or not meta.get('source_sha256') or not instant(meta.get('evidence_cutoff')) or not instant(activation.get('published_at')) or manifest.get('version')!='recorded-distance-v3'
                or digest!=manifest['revision'] or activation.get('revision')!=digest
                or activation.get('vehicle')!=code or activation.get('source_sha256')!=meta.get('source_sha256')
                or activation.get('evidence_cutoff')!=meta.get('evidence_cutoff') or meta['file']!=code+'.json.gz'):
            raise ValueError('Stationary evidence source/revision binding needs verification')
        archive=root/meta['file'];stat=archive.stat()
        if not _checked_archive(str(archive),meta['sha256'],stat.st_size,stat.st_mtime_ns):raise ValueError('Stationary source archive digest mismatch')
        catalogue_path=root/'index'/code/'catalog.json.gz';catalogue_stat=catalogue_path.stat()
        catalogue=_stationary_catalogue(str(catalogue_path),catalogue_stat.st_size,catalogue_stat.st_mtime_ns)
        if catalogue.get('revision')!=digest or catalogue.get('archive_sha256')!=meta['sha256']:raise ValueError('Stationary evidence index revision mismatch')
        days={key:[] for key,day in meta['days'].items() if str(start)<=key<=str(end) and day.get('covered_seconds',0)>0}
        begin,finish=bounds(start,end)
        for key,blocks in catalogue.get('stationary_by_day',{}).items():
            if key>str(end):continue
            for block in blocks:
                a,b=instant(block.get('start')),instant(block.get('end'))
                if not a or not b or a>=finish or b<=begin:continue
                for day in days:
                    left,right=bounds(day,day)
                    if a<right and b>left:days[day].append({**{k:block.get(k) for k in ('id','start','end','first_observation','last_observation','sample_intervals')},'state':'stationary'})
        pace=[];movement_intervals=[]
        if include_pace or include_movement_intervals:
            for day,descriptor in catalogue.get('kinds',{}).get('intervals',{}).items():
                if not str(start)<=day<=str(end):continue
                if descriptor.get('file')!=f'intervals-{day}.json.gz':raise ValueError('Movement interval path needs verification')
                path=root/'index'/code/descriptor['file'];info=path.stat()
                if include_pace:pace.append(_pace_summary(str(path),info.st_size,info.st_mtime_ns,descriptor['sha256'],meta['continuity_seconds']))
                if include_movement_intervals:movement_intervals.extend(_qualified_movement_intervals(str(path),info.st_size,info.st_mtime_ns,descriptor['sha256'],meta['continuity_seconds']))
        closing={}
        if include_closing:
            for key,day in meta['days'].items():
                if not str(start)<=key<=str(end):continue
                sample=(day.get('latest_samples') or {}).get('soc') or {}
                at=instant(sample.get('at'));value=finite(sample.get('value'))
                if at and at<=instant(meta['evidence_cutoff']) and at.astimezone(TZ).date().isoformat()==key and value is not None and 0<=value<=100 and sample.get('reason') is None:
                    closing[key]={**sample,'value':round(value,2),'classification':'provider_recorded'}
        movements=[]
        if include_movements:
            for day,descriptor in catalogue.get('kinds',{}).get('journeys',{}).items():
                if day>str(end) or str(descriptor.get('last_end') or day)<str(start):continue
                if descriptor.get('file')!=f'journeys-{day}.json.gz':raise ValueError('Movement path needs verification')
                path=root/'index'/code/descriptor['file'];info=path.stat()
                movements.extend(_movement_summary(str(path),info.st_size,info.st_mtime_ns,descriptor['sha256']))
        ignition=[]
        if include_ignition:
            for day,descriptor in catalogue.get('kinds',{}).get('observations',{}).items():
                if not str(ignition_start or start)<=day<=str(end):continue
                if descriptor.get('file')!=f'observations-{day}.json.gz':raise ValueError('Ignition observation path needs verification')
                path=root/'index'/code/descriptor['file'];info=path.stat()
                ignition.extend(_ignition_summary(str(path),info.st_size,info.st_mtime_ns,descriptor['sha256'],meta['continuity_seconds']))
        alert_days={};alert_locations=[]
        if include_alerts or include_signals:
            for key,day in meta['days'].items():
                if str(start)<=key<=str(end):
                    fix=day.get('latest_location') or {};location_at=instant(fix.get('location_at'));packet_at=instant(fix.get('at'))
                    lat,lng=finite(fix.get('latitude')),finite(fix.get('longitude'))
                    eligible=bool(fix.get('coordinates_valid') is True and fix.get('invalid_location') is not True and fix.get('location_reason') is None
                            and location_at and packet_at and begin<=location_at<finish and location_at<=instant(meta['evidence_cutoff'])
                            and -5<=(packet_at-location_at).total_seconds()<=300 and lat is not None and lng is not None
                            and -90<=lat<=90 and -180<=lng<=180 and (lat!=0 or lng!=0))
                    if eligible:
                        alert_locations.append(dict(latitude=lat,longitude=lng,observed_at=location_at.isoformat(),
                            evidence_status='provider_recorded',geographic_meaning='unconfirmed'))
                    alert_days[key]={**{k:day.get(k) for k in ('covered_seconds','sample_count','complete_day')},
                        'has_qualified_location':eligible,
                        'issues':[{k:issue.get(k) for k in ('id','rule','message','start','end','count','field','severity','guidance','calculation','affected_metrics','detected_at','known_at','units')} for issue in day.get('issues',[])]}
        location=max(alert_locations,key=lambda p:instant(p['observed_at']),default=None)
        quality={}
        if include_routes:
            # Use the same source-bound, checksummed daily index as distance/activity.
            # Route coordinates never come from planning locations or peer vehicles.
            quality['route_observations']=[];quality['route_journeys']=[]
            for kind,target in [('observations','route_observations'),('journeys','route_journeys')]:
                for key,descriptor in catalogue.get('kinds',{}).get(kind,{}).items():
                    if not str(start)<=key<=str(end):continue
                    if descriptor.get('file')!=f'{kind}-{key}.json.gz':raise ValueError('Route index path needs verification')
                    path=root/'index'/code/descriptor['file'];info=path.stat()
                    rows=_soc_samples(str(path),info.st_size,info.st_mtime_ns,descriptor['sha256'])
                    fields=('id','at','latitude','longitude','location_at','packet_at','coordinates_valid','invalid_location','location_reason','reason','speed','ignition','source_row','source_sha256','source_field') if kind=='observations' else ('id','start','end','distance_km','source','method','boundaries_confirmed','interval_ids')
                    quality[target].extend({k:r.get(k) for k in fields} for r in rows)
            quality['route_source']=dict(vehicle=code,oem=meta['oem'],source_sha256=meta['source_sha256'],revision=digest,evidence_cutoff=meta['evidence_cutoff'],continuity_seconds=meta['continuity_seconds'],geographic_meaning='unconfirmed')
        if include_distance:
            quality['work_history']=[dict(date=key,km=str(day['distance_km']),partial_coverage=not day.get('complete_day'),basis=day.get('distance_basis'))
                for key,day in meta['days'].items() if str(start)<=key<=str(end) and finite(day.get('distance_km')) is not None
                and 0<=float(day['distance_km'])<=500 and (float(day['distance_km'])>0 or day.get('qualified_zero_day') or day.get('complete_day'))]
        if include_soc:
            samples=[]
            for key,descriptor in catalogue.get('soc_series',{}).items():
                if not str(start)<=key<=str(end):continue
                if descriptor.get('file')!=f'soc-{key}.json.gz':raise ValueError('SOC source path needs verification')
                path=root/'index'/code/descriptor['file'];info=path.stat()
                samples.extend(_soc_samples(str(path),info.st_size,info.st_mtime_ns,descriptor['sha256']))
            quality['soc_samples']=samples
            quality['soc_source']=dict(vehicle=code,oem=meta['oem'],source_sha256=meta['source_sha256'],
                revision=digest,evidence_cutoff=meta['evidence_cutoff'],continuity_seconds=meta['continuity_seconds'],
                sampling='Retained provider SOC trace; not every original packet')
        if include_signals:
            from app.services.provider_signal_quality import projection
            quality['signal_quality']=projection(meta,start,end,location,activation.get('published_at'),catalogue.get('odometer_by_day'))
            quality['signal_quality'].update(source_revision=digest,source_sha256=meta['source_sha256'])
        return dict(days=days,pace_summary=pace,closing_observations=closing,movements=movements,ignition_spans=ignition,**(dict(movement_intervals=movement_intervals) if include_movement_intervals else {}),**(dict(alert_days=alert_days,alert_location=location) if include_alerts else {}),**quality,source_period=dict(end=meta['evidence_cutoff']),known_at=activation.get('published_at'),revision=digest,
            max_gap_seconds=meta['continuity_seconds'],incomplete_days=sum(not d.get('complete_day') for key,d in meta['days'].items() if str(start)<=key<=str(end)),reason=None,binding_mode=binding_mode)

    except (ValueError,KeyError,TypeError,OSError,EOFError) as error:
        return dict(days=None,reason=str(error))


@lru_cache(maxsize=128)
def _soc_samples(path,size,modified,expected):
    if size>4_000_000:raise ValueError('SOC source index exceeds bounded read')
    encoded=Path(path).read_bytes()
    if sha256(encoded).hexdigest()!=expected:raise ValueError('SOC source index checksum mismatch')
    with gzip.GzipFile(fileobj=io.BytesIO(encoded)) as source:body=source.read(32_000_001)
    if len(body)>32_000_000:raise ValueError('SOC source index exceeds bounded expansion')
    rows=json.loads(body)
    if not isinstance(rows,list) or len(rows)>50000 or any(not isinstance(r,dict) for r in rows):raise ValueError('SOC source rows need verification')
    return rows


@lru_cache(maxsize=512)
def _qualified_movement_intervals(path,size,modified,expected,continuity):
    if size>4_000_000:raise ValueError('Movement index exceeds the bounded scorecard window')
    encoded=Path(path).read_bytes()
    if sha256(encoded).hexdigest()!=expected:raise ValueError('Movement index checksum mismatch')
    with gzip.GzipFile(fileobj=io.BytesIO(encoded)) as source:body=source.read(32_000_001)
    if len(body)>32_000_000:raise ValueError('Movement index is too large')
    rows=json.loads(body)
    if not isinstance(rows,list) or len(rows)>50000:raise ValueError('Movement index rows need verification')
    qualified=[]
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Movement index row needs verification')
        a,b=instant(row.get('start')),instant(row.get('end'));km=finite(row.get('distance_km'))
        if row.get('status')!='accepted' or row.get('timing_confidence')!='inferred' or row.get('daily_allocation')!='same_business_day' or not a or not b or km is None or km<=0:continue
        span=(b-a).total_seconds()
        if not 0<span<=continuity or a.astimezone(TZ).date()!=b.astimezone(TZ).date():continue
        qualified.append(dict(id=row.get('id'),start=a.isoformat(),end=b.isoformat(),distance_km=km,source=row.get('source'),first_observation=row.get('first_observation'),last_observation=row.get('last_observation')))
    return qualified


@lru_cache(maxsize=512)
def _pace_summary(path,size,modified,expected,continuity):
    rows=_qualified_movement_intervals(path,size,modified,expected,continuity)
    # Retain the original accumulation order; Python's float sum can round
    # differently from repeated addition used by the existing money pipeline.
    distance=seconds=0.
    for row in rows:
        distance+=row['distance_km']
        seconds+=(instant(row['end'])-instant(row['start'])).total_seconds()
    return dict(km=distance,moving_seconds=seconds,intervals=len(rows))


@lru_cache(maxsize=128)
def _movement_summary(path,size,modified,expected):
    if size>4_000_000:raise ValueError('Movement history index is too large')
    encoded=Path(path).read_bytes()
    if sha256(encoded).hexdigest()!=expected:raise ValueError('Movement history checksum mismatch')
    with gzip.GzipFile(fileobj=io.BytesIO(encoded)) as source:body=source.read(16_000_001)
    if len(body)>16_000_000:raise ValueError('Movement history exceeds the bounded reader')
    rows=json.loads(body)
    if not isinstance(rows,list) or len(rows)>50000:raise ValueError('Movement history rows need verification')
    return [{k:r.get(k) for k in ('id','start','end','distance_km','evidence_type','method','source','boundaries_confirmed')} for r in rows if isinstance(r,dict)]


@lru_cache(maxsize=256)
def _ignition_summary(path,size,modified,expected,continuity):
    """Only matching Boolean observations across short, source-qualified time intervals."""
    if size>4_000_000:raise ValueError('Ignition index is too large')
    encoded=Path(path).read_bytes()
    if sha256(encoded).hexdigest()!=expected:raise ValueError('Ignition index checksum mismatch')
    with gzip.GzipFile(fileobj=io.BytesIO(encoded)) as source:body=source.read(32_000_001)
    if len(body)>32_000_000:raise ValueError('Ignition index exceeds bounded reader')
    rows=json.loads(body)
    if not isinstance(rows,list) or len(rows)>50000:raise ValueError('Ignition index rows need verification')
    groups=defaultdict(list)
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Ignition observation needs verification')
        at=instant(row.get('at'))
        if at:groups[at].append(row)
    points=[]
    for at,items in sorted(groups.items()):
        values={r.get('ignition') for r in items if isinstance(r.get('ignition'),bool)}
        valid=len(values)==1 and all(isinstance(r.get('ignition'),bool) and r.get('id') and not r.get('reason') for r in items)
        points.append((at,next(iter(values)) if valid else None,str(items[0].get('id'))))
    spans=[]
    for left,right in zip(points,points[1:]):
        a,signal,first=left;b,other,last=right
        if signal is None or signal!=other or not 0<(b-a).total_seconds()<=continuity:continue
        if a.astimezone(TZ).date()!=b.astimezone(TZ).date():continue
        if spans and spans[-1]['ignition']==signal and spans[-1]['end']==a.isoformat():spans[-1].update(end=b.isoformat(),last_observation=last)
        else:spans.append(dict(start=a.isoformat(),end=b.isoformat(),ignition=signal,first_observation=first,last_observation=last))
    return [dict(**r,id='ignition:'+r['first_observation']+':'+r['last_observation'],source='qualified Boolean OEM ignition observations') for r in spans]


def legacy_values(evidence):
    return {**{key:None for key in UNSUPPORTED}, 'wait_minutes':None,
            **{key:item['value'] for key,item in evidence.items() if key not in UNSUPPORTED}}


COMPATIBILITY = {'version':VERSION,'deprecated_fields':list(UNSUPPORTED)+['wait_minutes'],
    'policy':'Legacy benefit/capture aliases remain present as null. Consume metric_evidence and explicitly named duration fields. No compatibility alias silently changes meaning.'}
