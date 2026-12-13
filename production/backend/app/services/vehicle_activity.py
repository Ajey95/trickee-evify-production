"""Evidence-qualified movement and reproducible paid-work assumptions, kept separate."""
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
from datetime import date,datetime,time,timedelta,timezone
from decimal import Decimal,ROUND_HALF_UP
from hashlib import sha256
from math import isfinite,ceil
from statistics import median
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from app.services.geo import haversine_km
from app.services.finance_quality import odometer_issues

VERSION='dataset-activity-v2'
TZ=ZoneInfo('Asia/Kolkata')
MAX_GAP=600
GEOGRAPHY='Coordinate masking/shift is unconfirmed. Numeric/time checks do not establish real-world places, road distance or tariff eligibility.'

def instant(value):
    if value is None:return None
    try:
        value=value if isinstance(value,datetime) else datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return value.astimezone(timezone.utc) if value.tzinfo else None
    except (ValueError,TypeError,OverflowError):return None

def number(value):
    try:return float(value) if value is not None and isfinite(float(value)) else None
    except (ValueError,TypeError,OverflowError):return None

def rounded(value):return str(Decimal(str(value)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
def sample(rows,limit):
    return rows if len(rows)<=limit else [rows[round(i*(len(rows)-1)/(limit-1))] for i in range(limit)]

def qualify_vehicle(rows,*,file_hash,vehicle,oem,cutoff):
    cutoff=instant(cutoff)
    if cutoff is None:raise ValueError('An aware evidence cutoff is required')
    quality=Counter(raw_rows=len(rows));gps=defaultdict(list);groups=defaultdict(list);last=None
    for ordinal,raw in enumerate(rows):
        recorded=instant(raw.get('recorded_at'))
        if recorded is None:quality['invalid_record_times']+=1;continue
        if last and recorded<last:quality['out_of_order_rows']+=1
        last=recorded
        if recorded>cutoff:quality['after_cutoff_rows']+=1;continue
        reference=f'{file_hash}:{raw.get("row_ordinal",ordinal)}'
        item={**raw,'at':recorded,'source_reference':reference}
        groups[recorded].append(item)
        lat,lon=number(raw.get('latitude')),number(raw.get('longitude'))
        if lat is None or lon is None:quality['missing_coordinate_rows']+=1;continue
        if not(-90<=lat<=90 and -180<=lon<=180) or (lat==0 and lon==0):quality['invalid_coordinate_rows']+=1;continue
        quality['basic_in_range_rows']+=1
        if raw.get('invalid_location') is True:quality['invalid_flag_rows']+=1;continue
        location=instant(raw.get('location_at'))
        if location is None:quality['missing_location_time_rows']+=1;continue
        age=(recorded-location).total_seconds()
        if age>300:quality['stale_locations']+=1;continue
        if age < -5 or location>cutoff:quality['future_location_rows']+=1;continue
        gps[location].append(dict(lat=lat,lng=lon,observed_at=location.isoformat(),recorded_at=recorded.isoformat(),source_reference=reference,evidence_status='provider_recorded',clock_basis=raw.get('location_clock_basis','provider_location_timestamp'),geographic_meaning='unconfirmed'))
        # A CAN reading on a different clock cannot label a cached GPS position.
        if raw.get('signal') and instant(raw.get('speed_at')) == location:
            gps[location][-1]['signal'] = raw['signal']
    points=[];by_clock={}
    for at,values in sorted(gps.items()):
        coordinates={(round(v['lat'],7),round(v['lng'],7)) for v in values}
        if len(coordinates)>1:quality['conflicting_fix_instants']+=1;quality['conflicting_fix_rows']+=len(values);continue
        quality['duplicate_fixes']+=len(values)-1
        point=values[0]
        signals = {v['signal'] for v in values if v.get('signal')}
        if signals:
            point['signal'] = next(iter(signals)) if len(signals) == 1 else 'conflict'
        if points:
            before=points[-1];seconds=(at-instant(before['observed_at'])).total_seconds()
            # Reject gross jumps; this screening distance is not a historical-distance claim.
            if 0<seconds<=MAX_GAP and haversine_km(before['lat'],before['lng'],point['lat'],point['lng'])>max(.3,150*seconds/3600):
                quality['implausible_jump_fixes']+=1;continue
        points.append(point);by_clock[at]=point
    events=[]
    for at,values in sorted(groups.items()):
        speeds={number(v.get('speed')) for v in values if instant(v.get('speed_at')) and -5<=(at-instant(v['speed_at'])).total_seconds()<=300}
        speeds={v for v in speeds if v is not None and 0<=v<=120}
        if len(speeds)>1:quality['speed_conflict_instants']+=1
        keys={v.get('ignition') for v in values if isinstance(v.get('ignition'),bool)}
        if len(keys)>1:quality['ignition_conflict_instants']+=1
        odometers={number(v.get('odometer')) for v in values if number(v.get('odometer')) is not None and (('odometer_at' not in v) or (instant(v.get('odometer_at')) and -5<=(at-instant(v['odometer_at'])).total_seconds()<=300))}
        if len(odometers)>1:quality['odometer_conflict_instants']+=1
        candidates=[by_clock[t] for v in values if (t:=instant(v.get('location_at'))) in by_clock and -5<=(at-t).total_seconds()<=300]
        events.append(dict(at=at.isoformat(),speed=next(iter(speeds)) if len(speeds)==1 else None,ignition=next(iter(keys)) if len(keys)==1 else None,odometer=next(iter(odometers)) if len(odometers)==1 else None,location=candidates[0] if candidates else None,source_references=[v['source_reference'] for v in sample(values,4)]))
    quality['qualified_fix_instants']=len(points);quality['activity_instants']=len(events)
    issues=odometer_issues([SimpleNamespace(event_at=instant(e['at']),values={'odometer_km':e['odometer'],'speed':e['speed']}) for e in events])
    quality['odometer_suspect_intervals']=len(issues)
    return dict(version=VERSION,vehicle=vehicle,oem=oem,file_hash=file_hash,quality=dict(quality),events=events,points=points,geographic_meaning='unconfirmed',geographic_note=GEOGRAPHY,source_period=dict(start=events[0]['at'] if events else None,end=events[-1]['at'] if events else None,coordinate_through=points[-1]['observed_at'] if points else None,selection_cutoff=cutoff.isoformat()))

def infer_activity(source):
    events=source['events'];times=[instant(e['at']) for e in events];point_times=[instant(p['observed_at']) for p in source['points']];days={}
    def append(blocks,start,end,state):
        if end<=start:return
        if blocks and blocks[-1]['state']==state and blocks[-1]['end']==start.isoformat():blocks[-1]['end']=end.isoformat();return
        blocks.append(dict(start=start.isoformat(),end=end.isoformat(),state=state,evidence_status='unknown' if state=='unobserved' else 'inferred'))
    for key in sorted({t.astimezone(TZ).date() for t in times}):
        begin=datetime.combine(key,time.min,TZ).astimezone(timezone.utc);end=begin+timedelta(days=1);blocks=[];cursor=begin;speed_km=0.0;speed_minutes=0.0
        first=max(0,bisect_left(times,begin)-1);last=min(len(events)-1,bisect_right(times,end))
        for i in range(first,last):
            left,right=events[i],events[i+1];a,b=times[i],times[i+1]
            if b<=begin or a>=end:continue
            start,finish=max(begin,a),min(end,b);append(blocks,cursor,start,'unobserved')
            state='unobserved';gap=(b-a).total_seconds();speed=left['speed']
            odo=right['odometer']-left['odometer'] if not source['quality'].get('odometer_suspect_intervals') and right['odometer'] is not None and left['odometer'] is not None else None
            if 0<gap<=MAX_GAP:
                if speed is not None:
                    speed_km+=(speed+(right['speed'] if right['speed'] is not None else speed))/2*(finish-start).total_seconds()/3600
                    speed_minutes+=(finish-start).total_seconds()/60
                if speed is not None and speed>=3 or odo is not None and 0<odo<=120*gap/3600:state='driving'
                elif speed is not None and speed<3 or odo==0:
                    state='parked' if left['ignition'] is False else 'waiting' if left['ignition'] is True else 'stationary'
            append(blocks,start,finish,state);cursor=finish
        append(blocks,cursor,end,'unobserved')
        minutes={state:0.0 for state in ['driving','waiting','parked','stationary','unobserved']};movements=[]
        for block in blocks:
            a,b=instant(block['start']),instant(block['end']);duration=(b-a).total_seconds()/60;minutes[block['state']]+=duration
            if block['state']=='driving':
                coordinates=source['points'][bisect_left(point_times,a):bisect_right(point_times,b)]
                movements.append(dict(id=sha256(f'{source["file_hash"]}:{source["vehicle"]}:{a}:{b}'.encode()).hexdigest()[:24],start=block['start'],end=block['end'],duration_minutes=round(duration,2),evidence_status='inferred',confirmed_paid_trip=False,distance_km=None,departure_window=[(a-timedelta(seconds=MAX_GAP)).isoformat(),a.isoformat()],arrival_window=[b.isoformat(),(b+timedelta(seconds=MAX_GAP)).isoformat()],coordinate_samples=sample(coordinates,48),method='Continuous eligible speed/odometer observations infer movement; stop boundaries are candidate windows, not passenger pickup/drop-off.',source_period=source['source_period']))
        for state in minutes:minutes[state]=round(minutes[state],2)
        minutes['unobserved']=round(1440-sum(v for k,v in minutes.items() if k!='unobserved'),2)
        coordinates=source['points'][bisect_left(point_times,begin):bisect_left(point_times,end)]
        days[str(key)]=dict(date=str(key),minutes=minutes,states=blocks,movements=movements,coordinate_samples=sample(coordinates,96),coordinate_count=len(coordinates),coordinate_sampling='Up to 96 retained samples; immutable source-file hash and row ordinals retain access to every observation.',speed_distance_estimate_km=round(speed_km,2) if speed_minutes else None,speed_coverage_minutes=round(speed_minutes,2),evidence_status='inferred',geographic_note=GEOGRAPHY,source_period=source['source_period'])
    speeds=[e['speed'] for e in events if e['speed'] is not None and e['speed']>=3]
    return {**source,'days':days,'pattern':dict(speed_kmh=round(median(speeds),2) if speeds else None,movement_minutes=round(median([m['duration_minutes'] for d in days.values() for m in d['movements']]),2) if any(d['movements'] for d in days.values()) else None)}

def estimate_trip_plan(source,day,km,pattern):
    distance=Decimal(str(km))
    if distance<=0:return []
    seed=sha256(f'{VERSION}:{source["vehicle"]}:{day}'.encode()).digest();target=max(4,min(24,float(pattern.get('trip_km') or 12)*(0.8+seed[0]/640)))
    count=max(1,min(100,ceil(float(distance)/target)));weights=[.7+sha256(seed+i.to_bytes(2,'big')).digest()[0]/255*.6 for i in range(count)];total=sum(weights);allocated=Decimal(0);result=[]
    evidence=(source.get('days') or {}).get(str(day),{});movements=evidence.get('movements') or []
    points=evidence.get('coordinate_samples') or sample(source.get('points') or [],32)
    for i,weight in enumerate(weights):
        part=Decimal(rounded(distance*Decimal(str(weight/total)))) if i<count-1 else distance-allocated;allocated+=part
        speed=max(8,min(55,float(pattern.get('speed_kmh') or 20)*(0.85+seed[(i+1)%len(seed)]/850)))
        def location(index,label):
            if points:
                p=points[min(len(points)-1,round(index*(len(points)-1)/count))];recorded=bool(evidence.get('coordinate_samples'))
                return dict(name=label,latitude=p['lat'],longitude=p['lng'],evidence_status='inferred' if recorded else 'estimated',coordinate_evidence='provider_recorded' if recorded else 'estimated',observed_at=p['observed_at'],source_reference=p['source_reference'],geographic_meaning='unconfirmed',method='Coordinate sample associated with this day; paid-trip boundary is assumed.' if recorded else 'Own-history location pattern; this day has no qualified fix.')
            peer=pattern.get('location') or {}
            return dict(name='Estimated work area',latitude=peer.get('lat'),longitude=peer.get('lng'),evidence_status='estimated' if peer else 'unknown',geographic_meaning='unconfirmed',method='Peer coordinate-pattern assumption; no observed GPS exists for this vehicle.' if peer else 'No qualified own or peer location anchor.')
        movement=movements[min(len(movements)-1,i*len(movements)//count)] if movements else None
        result.append(dict(km=rounded(part),moving_minutes=rounded(part/Decimal(str(speed))*60),turnaround_minutes=2+seed[(i+4)%len(seed)]%7,origin=location(i,'Departure area'),destination=location(i+1,'Arrival area'),evidence_status='estimated',movement_id=movement['id'] if movement else None,departure_window=movement['departure_window'] if movement else None,arrival_window=movement['arrival_window'] if movement else None,recorded_path=movement['coordinate_samples'] if movement else [],method='Estimated paid-work allocation of the canonical daily distance. Movement evidence does not confirm a passenger journey, fare or payment.',source_period=source['source_period'],assumptions=dict(speed_kmh=rounded(speed),distance_allocation='Vehicle/day deterministic weighted allocation with exact final residual',pattern_source=pattern.get('basis','Own-history/peer planning pattern'))))
    return result
