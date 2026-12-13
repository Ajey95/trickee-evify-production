"""Closing battery groups and source rows; battery state does not establish driver fault."""
from datetime import date, datetime, timedelta, timezone
from math import isfinite
from sqlalchemy import Date, cast, func, or_, text
from app.models import Vehicle, Driver, Telemetry
from app.services.activity_metrics import TZ, bounds

BANDS={'low':('Low',0,25),'medium':('Medium',25,60),'high':('High',60,101)}
RULES='Low <25%; medium 25–<60%; high ≥60%, after rounding SOC to two decimals. Missing/invalid closing values are separate. These groups are not safety approvals or driver fault findings.'

def numeric(value):
    try:return float(value) if value is not None and not isinstance(value,bool) and isfinite(float(value)) else None
    except (TypeError,ValueError,OverflowError):return None

def band(soc):
    return 'unknown' if soc is None else 'low' if soc<25 else 'medium' if soc<60 else 'high'

def dates(start,end):
    day=date.fromisoformat(str(start));last=date.fromisoformat(str(end))
    while day<=last:
        yield str(day);day+=timedelta(days=1)

def dataset_records(vehicles,start,end):
    for vehicle in vehicles:
        days={}
        for item in vehicle['days']:
            key=item['date']
            if str(start)<=key<=str(end):days.setdefault(key,[]).append(item)
        for day in dates(start,end):
            items=days.get(day,[]);item=items[0] if items else {};ledger=item.get('battery_ledger') or {}
            capacity=numeric(ledger.get('usable_kwh'));stock=numeric(ledger.get('closing_kwh'))
            conflict=any((numeric((d.get('battery_ledger') or {}).get('closing_kwh')),numeric((d.get('battery_ledger') or {}).get('usable_kwh')))!=(stock,capacity) for d in items)
            valid=not conflict and capacity is not None and capacity>0 and stock is not None and 0<=stock<=capacity
            soc=round(stock/capacity*100,2) if valid else None
            opening=numeric(ledger.get('opening_kwh'))
            opening_conflict=any(numeric((d.get('battery_ledger') or {}).get('opening_kwh'))!=opening for d in items)
            opening=opening if not conflict and not opening_conflict and opening is not None and capacity is not None and 0<=opening<=capacity else None
            evidence=item.get('closing_soc_evidence') or {};observed=numeric(evidence.get('value'))
            recorded=observed is not None and 0<=observed<=100 and evidence.get('classification')=='provider_recorded'
            if recorded:soc=round(observed,2)
            yield dict(date=day,vehicle_id=vehicle['vehicle_id'],vehicle=vehicle['source_vehicle'],oem=vehicle.get('oem'),
                closing_soc=round(soc,2) if soc is not None else None,band=band(soc),closing_kwh=stock if valid else None,
                opening_kwh=opening,capacity_kwh=capacity,
                classification='provider_recorded' if recorded else 'estimated' if valid else 'unavailable',inventory_classification='estimated',
                as_of=evidence.get('at') if recorded else day+'T23:59:00+05:30' if items else None,
                source=f"Latest qualified provider SOC · {evidence.get('source_field')} · {evidence.get('source_clock')}" if recorded else 'Dated shared battery inventory; no qualified provider close available',
                reason=('Latest qualified observation, not necessarily day-end. Inventory remains a separate estimate; adapter unit interpretation: '+str(evidence.get('unit_confidence') or 'unconfirmed')) if recorded else 'Conflicting closing inventory rows' if conflict else 'Closing inventory or capacity missing/invalid' if not valid else 'Estimated quantity; no measured BMS close or driver responsibility established',
                driver_reference=item.get('driver_reference') if item.get('driver_verified') else None,
                activity_revision=item.get('activity_revision') or vehicle.get('activity_revision'))

def projection(records,start,end,selected):
    groups={day:dict(date=day,low=0,medium=0,high=0,unknown=0,recorded_vehicles=0,estimated_vehicles=0,closing_kwh=None,opening_kwh=None,known_inventory_vehicles=0,known_opening_vehicles=0,selected_vehicles=selected) for day in dates(start,end)}
    for row in records:
        entry=groups[row['date']];entry[row['band']]+=1
        if row['classification'] in ('recorded','provider_recorded'):entry['recorded_vehicles']+=1
        elif row['classification']=='estimated':entry['estimated_vehicles']+=1
        if row['closing_kwh'] is not None:
            entry['closing_kwh']=(entry['closing_kwh'] or 0)+row['closing_kwh'];entry['known_inventory_vehicles']+=1
        if row.get('opening_kwh') is not None:
            entry['opening_kwh']=(entry['opening_kwh'] or 0)+row['opening_kwh'];entry['known_opening_vehicles']+=1
    for entry in groups.values():
        for key in ('opening_kwh','closing_kwh'):
            if entry[key] is not None:entry[key]=round(entry[key],6)
    return dict(version='closing-battery-v1',rules=RULES,period=dict(start=str(start),end=str(end),timezone='Asia/Kolkata'),
        closing=groups.get(str(end)),daily=list(groups.values()),attribution_note='Open a date/category to inspect vehicles and source-supported driver links. Closing SOC alone does not establish who caused it.')

def driver_links(db,records):
    ids={r['vehicle_id'] for r in records}
    vehicles={v.id:v for v in db.query(Vehicle).filter(Vehicle.id.in_(ids))} if ids else {}
    refs={r.get('driver_reference') for r in records if r.get('driver_reference')}
    drivers=db.query(Driver).filter(Driver.fleet_id.in_({v.fleet_id for v in vehicles.values()}),Driver.deleted_at.is_(None),or_(Driver.id.in_(refs),Driver.driver_code.in_(refs))).all() if refs else []
    lookup={}
    for driver in drivers:
        for ref in {driver.id,driver.driver_code}:lookup.setdefault((driver.fleet_id,ref),[]).append(driver)
    for row in records:
        vehicle=vehicles.get(row['vehicle_id']);matches=lookup.get((vehicle.fleet_id,row.get('driver_reference')),[]) if vehicle else []
        driver=matches[0] if len(matches)==1 else None
        row.update(driver_id=driver.id if driver else None,driver_name=driver.full_name if driver else None,
            driver_status='Linked by the closing source record' if driver else 'No attributable driver record for this close')
    return records

def application_records(db,vehicle_ids,start,end,driver_ids=None):
    """One SQL grouped close per vehicle/IST day; inspect all same-time fixes for conflicts."""
    vehicles=db.query(Vehicle).filter(Vehicle.id.in_(vehicle_ids),Vehicle.deleted_at.is_(None)).all()
    a,b=bounds(start,end);now=datetime.now(timezone.utc).replace(tzinfo=None)
    day=cast(Telemetry.recorded_at+text("INTERVAL '5 hours 30 minutes'"),Date) if db.get_bind().dialect.name=='postgresql' else func.date(Telemetry.recorded_at,'+330 minutes')
    query=db.query(Telemetry.vehicle_id.label('vehicle_id'),day.label('day'),Telemetry.recorded_at.label('at'),func.min(Telemetry.soc).label('low'),func.max(Telemetry.soc).label('high'),func.min(Telemetry.driver_id).label('driver_low'),func.max(Telemetry.driver_id).label('driver_high'),func.count(Telemetry.driver_id).label('drivers'),func.count().label('samples')).filter(Telemetry.vehicle_id.in_(vehicle_ids),Telemetry.recorded_at>=a.astimezone(timezone.utc).replace(tzinfo=None),Telemetry.recorded_at<b.astimezone(timezone.utc).replace(tzinfo=None),Telemetry.recorded_at<=now)
    if driver_ids is not None:query=query.filter(or_(Telemetry.driver_id.is_(None),Telemetry.driver_id.in_(driver_ids)))
    grouped=query.group_by(Telemetry.vehicle_id,day,Telemetry.recorded_at).subquery()
    ranked=db.query(grouped,func.row_number().over(partition_by=[grouped.c.vehicle_id,grouped.c.day],order_by=grouped.c.at.desc()).label('rank')).subquery()
    closes={(r.vehicle_id,str(r.day)):r for r in db.query(ranked).filter(ranked.c.rank==1)}
    result=[]
    for vehicle in vehicles:
        for key in dates(start,end):
            close=closes.get((vehicle.id,key));value=numeric(close.low) if close and close.low==close.high else None
            value=round(value,2) if value is not None and 0<=value<=100 else None
            capacity=numeric(vehicle.battery_capacity_kwh)
            result.append(dict(date=key,vehicle_id=vehicle.id,vehicle=vehicle.vehicle_code,oem=vehicle.make,closing_soc=value,band=band(value),
                closing_kwh=capacity*value/100 if capacity is not None and capacity>0 and value is not None else None,opening_kwh=None,capacity_kwh=capacity,
                classification='recorded' if value is not None else 'unavailable',inventory_classification='estimated',as_of=close.at.replace(tzinfo=timezone.utc).isoformat() if close else None,
                source='Latest available stored telemetry for the IST day; day-end freshness not established',
                reason='No valid, non-conflicting SOC close for this date' if value is None else 'SOC observation; inventory uses stored capacity and is not measured battery energy',
                driver_reference=close.driver_low if close and close.driver_low==close.driver_high and close.drivers==close.samples else None,activity_revision=None))
    return result

def details(db,records,selected_band='all',offset=0,limit=100):
    rows=driver_links(db,[r for r in records if selected_band=='all' or r['band']==selected_band])
    rows.sort(key=lambda r:(r['closing_soc'] is None,r['closing_soc'] or 0,r['vehicle']))
    return dict(version='closing-battery-v1',rules=RULES,total=len(rows),rows=rows[offset:offset+limit],offset=offset,has_more=offset+limit<len(rows))
