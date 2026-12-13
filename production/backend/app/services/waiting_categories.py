"""Exclusive stationary spans: signal state is not a verified business-purpose label."""
from collections import Counter,defaultdict
from datetime import datetime,time,timedelta
from decimal import Decimal,ROUND_HALF_UP
from hashlib import sha256
from fastapi import HTTPException
from app.services.activity_metrics import TZ,bounds,qualify,application_intervals
from app.services.charging_activity import charging_projection
from app.services.vehicle_activity import instant
from app.services.waiting_time import BANDS

VERSION='waiting-categories-v1'
LABELS={'parked':'Parked · ignition off','ignition_on':'Stationary · ignition on','unknown':'Stationary · reason unspecified',
 'charging':'Stationary during observed charging','reported_unknown':'Reported wait · reason unspecified','reported_conflict':'Reported wait · conflicting reasons',
 'traffic':'Traffic wait · driver reported','pickup':'Pickup wait · driver reported','customer':'Customer wait · driver reported',
 'loading':'Loading / unloading · driver reported','queue':'Queue wait · driver reported','break':'Break · driver reported','reported_charging':'Charging wait · driver reported'}
REASONS={'traffic':'traffic','traffic_wait':'traffic','pickup':'pickup','restaurant':'pickup','restaurant_wait':'pickup','order_pickup':'pickup',
 'customer':'customer','customer_wait':'customer','loading':'loading','unloading':'loading','queue':'queue','break':'break','rest':'break','charging':'reported_charging'}

def minutes(seconds):return str((Decimal(str(seconds))/60).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))

def ignition_state(row):
    state=False if row.get('state')=='parked' else True if row.get('state')=='waiting' else None
    signal=row.get('ignition') if isinstance(row.get('ignition'),bool) else None
    if state is not None and signal is not None and state!=signal:return None
    return signal if signal is not None else state

def chart_view(activity):
    counts=Counter();preview=[]
    for record in activity['records']:
        if counts[record['category']]<10:preview.append(record);counts[record['category']]+=1
    return {**activity,'records':preview,'record_count':len(activity['records']),'preview_limited':len(preview)<len(activity['records'])}

def stationary_rows(vehicles,start,end):
    rows=[];available=set();seen=set()
    for vehicle in vehicles:
        source=vehicle.get('stationary_evidence')
        if isinstance(source,dict):days=source.items()
        else:days=((day['date'],day.get('history_intervals',day.get('activity',{}).get('states'))) for day in vehicle['days'])
        for day,blocks in days:
            if not str(start)<=day<=str(end) or not isinstance(blocks,list):continue
            available.add((vehicle['vehicle_id'],day))
            for i,block in enumerate(blocks):
                if block.get('state') not in ('waiting','stationary','parked'):continue
                a,b=instant(block.get('start')),instant(block.get('end'))
                identity=block.get('id') or f'{day}:{i}'
                # The same source-bound stop can overlap two indexed IST dates.
                key=(vehicle['vehicle_id'],identity,a,b)
                if key in seen:continue
                seen.add(key)
                rows.append(dict(id=identity,vehicle_id=vehicle['vehicle_id'],source='qualified_stationary_index' if isinstance(source,dict) else 'activity.states',source_status='inferred',
                    start=block.get('start'),end=block.get('end'),state=block['state'],ignition=block.get('ignition'),source_reference=identity,
                    original_start=block.get('start'),original_end=block.get('end'),boundary_status='incomplete',max_gap_seconds=(vehicle.get('stationary_source') or {}).get('max_gap_seconds')))
    return rows,available

def categorized_waiting(vehicles,start,end,db=None,*,application=None,charging=None):
    owned={v['vehicle_id']:v for v in vehicles};base,available=stationary_rows(vehicles,start,end)
    base,excluded=qualify(base,start,end)
    application=application if application is not None else application_intervals(db,list(owned),start,end) if db is not None else dict(charging=[],waiting=[])
    waits,bad_waits=qualify(application['waiting'],start,end)
    waits=[row for row in waits if row['vehicle_id'] in owned]
    charging=charging if charging is not None else charging_projection(vehicles,start,end)
    charges=[dict(id=r['id'],vehicle_id=r['vehicle_id'],source='OEM charging status',source_status='provider_recorded',start=r['first_observation'],end=r['last_observation'],observation_span=True) for r in charging['recorded_periods']]
    charges,_=qualify(charges,start,end)
    ignition=[]
    for vehicle in vehicles:
        for item in vehicle.get('ignition_evidence') or []:
            ignition.append({**item,'vehicle_id':vehicle['vehicle_id'],'source_status':'provider_recorded'})
    ignition,_=qualify(ignition,start,end)
    if len(base)+len(waits)+len(charges)+len(ignition)>50000:raise HTTPException(422,'Narrow the waiting activity period or vehicle selection')
    events=defaultdict(lambda:defaultdict(list));inputs={}
    for kind,rows in [('stationary',base),('reported',waits),('charging',charges),('ignition',ignition)]:
        for index,row in enumerate(rows):
            key=(kind,index);inputs[key]=row;a,b=instant(row['start']),instant(row['end'])
            if a>=b:continue
            events[row['vehicle_id']][a].append((True,key));events[row['vehicle_id']][b].append((False,key))
    spans=[]
    for vehicle_id,changes in events.items():
        begin,finish=bounds(start,end);midnight=begin
        while midnight<finish:
            changes[midnight];midnight+=timedelta(days=1)
        active=set();clocks=sorted(changes)
        for index,a in enumerate(clocks[:-1]):
            for entering,key in changes[a]:active.add(key) if entering else active.discard(key)
            b=clocks[index+1];stops=[inputs[key] for key in active if key[0]=='stationary'];reported=[inputs[key] for key in active if key[0]=='reported'];charge=[inputs[key] for key in active if key[0]=='charging']
            flags=[inputs[key] for key in active if key[0]=='ignition']
            if a>=b or not (stops or reported):continue
            if reported:
                reasons={REASONS.get(str(row.get('wait_type') or '').strip().lower(),'reported_unknown') for row in reported}
                category=next(iter(reasons)) if len(reasons)==1 else 'reported_conflict';evidence='recorded';parents=reported;source='mobile_wait_events';origin='waiting_recorded'
            else:
                signals={ignition_state(row) for row in flags} if flags else {ignition_state(row) for row in stops}
                category='charging' if charge else 'parked' if signals=={False} else 'ignition_on' if signals=={True} else 'unknown'
                evidence='inferred';parents=stops;source='qualified stationary observations';origin='stationary'
            refs=sorted({row['id'] for row in parents});charge_refs=sorted({row['id'] for row in charge});day=str(a.astimezone(TZ).date())
            signature=(vehicle_id,day,category,tuple(refs),tuple(charge_refs))
            if spans and spans[-1]['_signature']==signature and spans[-1]['end']==a.isoformat():spans[-1]['end']=b.isoformat();continue
            vehicle=owned[vehicle_id]
            spans.append(dict(_signature=signature,id='',vehicle_id=vehicle_id,vehicle=vehicle['source_vehicle'],oem=vehicle.get('oem'),date=day,
                category=category,label=LABELS[category],evidence_type=evidence,source_field=source,source_status='driver_reported' if reported else 'inferred',timestamp=a.isoformat(),start=a.isoformat(),end=b.isoformat(),
                history_group=origin,source_reference='; '.join(refs),source_values=sorted({str(row.get('wait_type') or 'unknown') for row in reported}),
                source_records=[{k:row.get(k) for k in ('id','source','start','end','original_start','original_end','state','wait_type','max_gap_seconds')} for row in parents[:8]],
                charging_source_ids=charge_refs[:8],session_boundaries_confirmed=False,
                ignition_source_ids=[r['id'] for r in flags[:8]],
                note='Driver-reported reason, not independently verified.' if reported else 'Category describes available signals, not a verified business purpose. Charging overlap establishes neither payment nor delivered energy.'))
    counts=Counter();seconds=Counter();bins=[dict(band=label,count=0,minutes=Decimal(0)) for _,label in BANDS]
    for row in spans:
        row.pop('_signature');row['duration_minutes']=minutes((instant(row['end'])-instant(row['start'])).total_seconds())
        row['id']='wait-span:'+sha256(f"{row['vehicle_id']}:{row['start']}:{row['end']}:{row['category']}:{row['source_reference']}".encode()).hexdigest()[:24]
        counts[row['category']]+=1;seconds[row['category']]+=Decimal(row['duration_minutes'])
        bucket=next(i for i,(upper,_) in enumerate(BANDS) if upper is None or Decimal(row['duration_minutes'])<upper)
        bins[bucket]['count']+=1;bins[bucket]['minutes']+=Decimal(row['duration_minutes'])
    categories=[dict(category=key,label=LABELS[key],count=counts[key],minutes=str(Decimal(seconds[key]).quantize(Decimal('.01'))),evidence_type='recorded' if key in REASONS.values() or key.startswith('reported_') else 'inferred') for key in LABELS]
    known=bool(available or waits) and not (bool(excluded or bad_waits) and not base and not waits);total=sum(seconds.values(),Decimal(0))
    selected_days=(datetime.fromisoformat(str(end)).date()-datetime.fromisoformat(str(start)).date()).days+1
    return dict(version=VERSION,categories=categories,bins=[{**b,'minutes':str(b['minutes'].quantize(Decimal('.01')))} for b in bins],records=sorted(spans,key=lambda r:(r['start'],r['id']),reverse=True),count=sum(counts.values()) if known else None,selected_vehicle_days=selected_days*len(vehicles),missing_source_days=max(0,selected_days*len(vehicles)-len(available)),
        total_minutes=str(total.quantize(Decimal('.01'))) if known else None,average_minutes=str((total/sum(counts.values())).quantize(Decimal('.01'))) if counts else None,source_days=len(available),exclusions=dict(Counter(excluded)+Counter(bad_waits)),
        method='Exclusive vehicle timelines. Driver-reported waits take priority over overlapping stationary observations. Otherwise charging-status overlap, ignition-off, ignition-on or unspecified stationary state defines the category. Split at category/source changes and IST midnight; adjacent pieces with identical sources are merged. Counts are activity spans, not guaranteed physical waiting sessions. Recording gaps and estimated turnarounds are excluded. No traffic/customer purpose is inferred from GPS.')
