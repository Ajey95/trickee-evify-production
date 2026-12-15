"""Scoped, bounded inputs and saved engineering-tool runs for weekly planning."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D
from hashlib import sha256
import json
from statistics import median
from uuid import uuid5, NAMESPACE_URL

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from app.models import Vehicle, ToolCallLog
from app.models.finance import FinanceAsset, FinancePartner, FinanceRideEarnings as Earnings
from app.services.activity_ledger_views import inventory_context
from app.services.finance_receipt_reads import summary_receipts
from app.services.fleet_week_plan import TZ, VERSION, build_week
from app.services.soc_energy_planning import number

FEATURE='fleet_week_plan_saved'


def linked(db,user,vehicle_id=None):
    if user.role not in {'fleet_operator','trickee_admin'} or (user.role=='fleet_operator' and not user.fleet_id):raise HTTPException(403,'Fleet planning access required')
    query=db.query(FinanceAsset,Vehicle).join(Vehicle,FinanceAsset.operational_vehicle_id==Vehicle.id).join(FinancePartner,FinanceAsset.partner_id==FinancePartner.id).filter(FinanceAsset.source=='dealer-demo-history',FinanceAsset.data_tag=='finance',Vehicle.deleted_at.is_(None),FinancePartner.is_active.is_(True))
    if user.role=='fleet_operator':query=query.filter(Vehicle.fleet_id==user.fleet_id)
    if vehicle_id:query=query.filter(Vehicle.id==vehicle_id)
    rows=query.order_by(FinanceAsset.external_asset_id).limit(501).all()
    if len(rows)>500:raise HTTPException(422,'Narrow the fleet selection')
    if vehicle_id and len(rows)!=1:raise HTTPException(404,'Vehicle is outside the current fleet or its account link needs verification')
    return rows


def receipts(db,assets,start,end,latest_only=False):
    if not assets:return []
    # Select the latest revision before excluding cancelled records. No full GPS arrays leave SQL.
    ranked=db.query(Earnings.id.label('id'),func.row_number().over(partition_by=[Earnings.partner_id,Earnings.asset_id,Earnings.source,Earnings.ride_id],order_by=[Earnings.revision.desc(),Earnings.created_at.desc(),Earnings.id.desc()]).label('version_rank')).filter(Earnings.asset_id.in_(assets)).subquery()
    begin=datetime.combine(start,datetime.min.time(),TZ).astimezone(timezone.utc).replace(tzinfo=None)
    finish=datetime.combine(end+timedelta(days=1),datetime.min.time(),TZ).astimezone(timezone.utc).replace(tzinfo=None)
    query=db.query(Earnings).join(ranked,Earnings.id==ranked.c.id).filter(ranked.c.version_rank==1,Earnings.source=='dealer-demo-v1',Earnings.status=='completed',Earnings.completed_at>=begin,Earnings.completed_at<finish)
    if latest_only:
        newest=query.with_entities(Earnings.id.label('id'),func.row_number().over(partition_by=Earnings.asset_id,order_by=[Earnings.completed_at.desc(),Earnings.created_at.desc(),Earnings.id.desc()]).label('day_rank')).subquery()
        query=db.query(Earnings).join(newest,Earnings.id==newest.c.id).filter(newest.c.day_rank==1)
    rows=summary_receipts(db,query,include_places=True).limit(1001).all()
    if len(rows)>1000:raise HTTPException(422,'Narrow the work-history window')
    return rows


def vehicle_info(asset,vehicle):
    profile=(asset.mapping or {}).get('dealer_profile') or {};reference=profile.get('loan_estimate') or {}
    model=reference.get('assumed_model') or vehicle.model or (vehicle.make or (asset.mapping or {}).get('oem_profile',{}).get('oem','Vehicle')).title()+' EV'
    code=asset.external_asset_id or vehicle.vehicle_code
    return dict(id=vehicle.id,code=code,model=model,label=f'{model} · {code}',model_evidence='Assumed' if reference.get('assumed_model') else 'Provider recorded' if vehicle.model else 'Needs verification',model_source=reference.get('source_url'),model_checked_on=reference.get('source_checked_on'),asset_id=asset.id)


def points(rows):
    choices={}
    for row in sorted(rows,key=lambda r:r.completed_at,reverse=True):
        raw=row.raw_payload or {};detail=raw.get('breakdown') or {};day=detail.get('date') or str(row.completed_at.date())
        for key,status in [('_recorded_fix','provider_recorded'),('_planning_origin','estimated'),('_planning_destination','estimated')]:
            p=raw.get(key) or {}
            lat=number(p.get('lat',p.get('latitude')));lng=number(p.get('lng',p.get('longitude')))
            if lat is None or lng is None or abs(lat)>90 or abs(lng)>180 or (lat==0 and lng==0):continue
            identity=(str(lat),str(lng))
            if identity in choices:continue
            actual=status=='provider_recorded'
            choices[identity]=dict(lat=float(lat),lng=float(lng),label=f'{"Dated coordinate" if actual else "Estimated work area"} · {day}',evidence_status=status,observed_at=p.get('observed_at'),geographic_meaning='unconfirmed')
            if len(choices)==12:return list(choices.values())
    return list(choices.values())


def catalog(db,user,start,end,now=None):
    now=now or datetime.now(timezone.utc)
    if end<start or (end-start).days>365:raise HTTPException(422,'Choose up to 366 days of history')
    pairs=linked(db,user);rows=receipts(db,[a.id for a,_ in pairs],start,end,True);by_asset={r.asset_id:r for r in rows};vehicles=[]
    fields=('observed_km','estimated_km','aligned_km','payout','operating_net','charging_cash','work_cash_surplus')
    for asset,vehicle in pairs:
        info=vehicle_info(asset,vehicle);row=by_asset.get(asset.id);raw=row.raw_payload if row else {};detail=raw.get('breakdown') or {};totals=detail.get('totals') or {};location=points([row]) if row else [];ledger=detail.get('battery_ledger') or {};day=detail.get('date');capacity=number(ledger.get('usable_kwh'));stock=number(ledger.get('closing_kwh'));alignment=raw.get('alignment') or {}
        values=dict(observed_km=alignment.get('observed_km') if alignment.get('observed_available') else None,estimated_km=alignment.get('estimated_km'),aligned_km=totals.get('km'),**{k:totals.get(k) for k in fields[3:]})
        last=dict(date=day,**values,trip_count=totals.get('trip_count'),trips=[],charges=[],expenses=[],battery_ledger=ledger) if day else None
        from app.services.vehicle_archetypes import resolve as resolve_archetype
        archetype=resolve_archetype((asset.mapping or {}).get('dealer_profile') or {},info['code'])
        presentation=dict(provenance='declared_scenario',vehicle_name_reference=dict(name=info['model'],evidence_status='assumed' if info['model_evidence']=='Assumed' else 'provider_recorded',source_url=info['model_source'],source_checked_on=info['model_checked_on']),estimated_soc=float(stock/capacity*100) if stock is not None and capacity else None,style=archetype['display_name'],archetype=archetype,location=dict(latitude=location[0]['lat'],longitude=location[0]['lng'],name=location[0]['label'],evidence_status=location[0]['evidence_status']) if location else None,location_date=day)
        vehicles.append(dict(vehicle_id=vehicle.id,vehicle_code=vehicle.vehicle_code,source_vehicle=info['code'],oem=(asset.mapping or {}).get('oem_profile',{}).get('oem',vehicle.make or 'unknown'),observed_km=values['observed_km'],distance_status='latest_day_projection',distance_reason='Latest-day planning context only; complete history remains in Finance and Fleet.',source_as_of=(asset.mapping or {}).get('oem_history',{}).get('as_of'),fields={},issues=[],history_days=[],days=[last] if last else [],totals=values,presentation=presentation,activity_revision=detail.get('activity_revision'),provider_period=detail.get('source_period'),activity_version=detail.get('version'),catalog=info))
    latest=max((d['date'] for v in vehicles for d in v['days']),default=str(end))
    aggregate={k:str(sum((number(v['totals'][k]) for v in vehicles),D(0))) if vehicles and all(number(v['totals'][k]) is not None for v in vehicles) else None for k in fields}
    return dict(projection='week_catalog',planning_today=str(now.astimezone(TZ).date()),history_window=dict(start=str(start),end=str(end)),start=latest,end=latest,currency='INR',vehicles=vehicles,totals=aggregate,eligible_vehicles=len(vehicles),evidence='Latest available day per vehicle only; full source history is loaded only for the selected vehicle.')


def context(db,user,terms):
    asset,vehicle=linked(db,user,terms.vehicle_id)[0];rows=receipts(db,[asset.id],terms.history_start,terms.history_end)
    profile=(asset.mapping or {}).get('dealer_profile') or {};details=[];history=[];paces=[];legs=[];cash=D(0);wall=D(0)
    for row in rows:
        raw=row.raw_payload or {};d=raw.get('breakdown') or {};day=d.get('date')
        if not day:continue
        details.append(d);km=number((d.get('totals') or {}).get('km'))
        partial=(raw.get('alignment') or {}).get('version')=='recorded-distance-v3' and not raw['alignment'].get('complete_day')
        # Covered positive distance can support an explicit future estimate; missing coverage cannot prove a zero day.
        if km is not None and (km>0 or km==0 and not partial):history.append(dict(date=day,km=str(km),partial_coverage=partial))
        sample=raw.get('_planning_trip') or {};distance=number(sample.get('km'));minutes=number(sample.get('moving_minutes'))
        if distance is not None and distance>0:
            legs.append(distance)
            if minutes is not None and minutes>0:paces.append(distance/minutes*60)
        purchased=number((d.get('battery_ledger') or {}).get('wall_purchased_kwh'));amount=number((d.get('totals') or {}).get('charging_cash'))
        if purchased is not None and purchased>0 and amount is not None and amount>=0:wall+=purchased;cash+=amount
    inventory=inventory_context(details,profile)
    digest=sha256(json.dumps([[r.id,r.payload_hash] for r in sorted(rows,key=lambda r:r.id)]+[inventory,profile.get('loan_estimate')],sort_keys=True,default=str).encode()).hexdigest()
    source=dict(history_start=str(terms.history_start),history_end=str(terms.history_end),evidence_through=(asset.mapping or {}).get('oem_history',{}).get('as_of'),inventory_as_of=inventory.get('baseline_at'),activity_revision=inventory.get('activity_revision'),digest=digest,work_days=len(history),partial_history_days=sum(r['partial_coverage'] for r in history),coverage_note='Positive covered distance is a partial-day observation, not proof of a full workday. Incomplete zero-distance days are excluded; dated battery inventory remains estimated.',geography='Coordinate meaning is unconfirmed; no road route or historical visit is inferred.')
    from app.services.vehicle_archetypes import resolve as resolve_archetype
    return dict(vehicle=vehicle_info(asset,vehicle),inventory=inventory,source=source,history=history,locations=points(rows),behaviour=resolve_archetype(profile,asset.external_asset_id),typical_leg_km=str(median(legs)) if legs else '6',speed_kmh=str(median(paces)) if paces else '22',tariff_per_kwh=str(cash/wall) if wall>0 else None,tariff_basis='Effective charging purchase rate from the same Finance work ledger; planning assumption, geographic eligibility unconfirmed')


def preview(db,user,terms,now=None):
    now=now or datetime.now(timezone.utc)
    try:
        inputs=context(db,user,terms);result=build_week(inputs,terms,now);result['locations']=inputs['locations'];result['archetype']=inputs.get('behaviour');return result
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc


def save(db,user,terms,now=None):
    if getattr(user,'access_mode','full')=='read_only':raise HTTPException(403,'This account has view-only access')
    result=preview(db,user,terms,now);identifier=str(uuid5(NAMESPACE_URL,f'fleet-week:{user.id}:{user.fleet_id}:{result["plan_id"]}'))
    row=db.get(ToolCallLog,identifier)
    if not row:
        # An immutable saved engineering-tool run, never a dispatch/order/payment record.
        row=ToolCallLog(id=identifier,user_id=user.id,vehicle_id=terms.vehicle_id,fleet_id=db.get(Vehicle,terms.vehicle_id).fleet_id,feature=FEATURE,tool_name=VERSION,input_summary=terms.model_dump(mode='json'),output_summary=result,success=True,fallback_used=False)
        db.add(row)
        try:db.commit()
        except IntegrityError:
            db.rollback();row=db.get(ToolCallLog,identifier)
            if row is None:raise
    return dict(id=row.id,saved_at=row.created_at.isoformat(),plan=row.output_summary)


def saved(db,user,identifier):
    row=db.get(ToolCallLog,identifier)
    if row is None or row.feature!=FEATURE or row.user_id!=user.id:raise HTTPException(404,'Saved plan is outside this workspace')
    linked(db,user,row.vehicle_id)
    if user.role=='fleet_operator' and row.fleet_id!=user.fleet_id:raise HTTPException(404,'Saved plan is outside this fleet')
    return dict(id=row.id,saved_at=row.created_at.isoformat(),plan=row.output_summary)


def saved_list(db,user,vehicle_id):
    linked(db,user,vehicle_id)
    rows=db.query(ToolCallLog.id,ToolCallLog.created_at,ToolCallLog.input_summary).filter(ToolCallLog.feature==FEATURE,ToolCallLog.user_id==user.id,ToolCallLog.vehicle_id==vehicle_id)
    if user.role=='fleet_operator':rows=rows.filter(ToolCallLog.fleet_id==user.fleet_id)
    return [dict(id=r.id,saved_at=r.created_at.isoformat(),start_date=(r.input_summary or {}).get('start_date')) for r in rows.order_by(ToolCallLog.created_at.desc(),ToolCallLog.id.desc()).limit(10)]
