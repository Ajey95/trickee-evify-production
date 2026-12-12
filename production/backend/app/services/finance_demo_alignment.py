"""Append dataset-anchored demo work revisions; never rewrite provider or lender facts."""
import copy,math
from datetime import date,datetime,time,timedelta,timezone
from decimal import Decimal as D,ROUND_HALF_UP,ROUND_CEILING
from statistics import median
from uuid import uuid5,NAMESPACE_URL
from zoneinfo import ZoneInfo
from sqlalchemy import func,type_coerce,JSON
from app.config import get_settings
from app.models.finance import FinancePartner,FinanceAsset,FinanceDailyMetric,FinanceRideEarnings,FinanceIngestBatch
from app.services.finance_demo import DEALER_DEMO_PARTNER as PARTNER
from app.services.finance_ingest import digest
from app.services.oem_analytics import portfolio_history,at
from app.services.finance_access import FinanceScope
from app.services.finance_emi import latest
from app.services.charging_costing import EnergyInputs,energy_breakdown,CostInputs,cost_snapshot,planning_cost_snapshot,SOURCE_URL
from app.services.driving_score import driving_score
from app.services.vehicle_activity import VERSION as ACTIVITY_VERSION,GEOGRAPHY,estimate_trip_plan

VERSION='dataset-demo-work-v1'
Q=D('.000001')
RATES=dict(gross_per_km='22',fees_per_km='3',other_per_km='2',baseline_wh_per_km='45',charging_efficiency='.9')
PLACES=[('Fort Kochi',9.9658,76.2421),('Ernakulam market',9.9833,76.2823),('Kaloor',9.9973,76.3005),('Kakkanad',10.0159,76.3419),('Edappally',10.0253,76.3076),('Ernakulam South',9.9686,76.2906)]

def money(x):return str(D(str(x)).quantize(D('.01'),rounding=ROUND_HALF_UP))
def qty(x):return str(D(str(x)).quantize(Q,rounding=ROUND_HALF_UP))
def identity(s,version=VERSION):return str(uuid5(NAMESPACE_URL,version+':'+s))


def alignment_at(db,partner_id,asset_id,current,cutoff):
    if not current or at(current['recorded_at'])<=cutoff:return current
    batches=db.query(FinanceIngestBatch).filter(FinanceIngestBatch.partner_id==partner_id,FinanceIngestBatch.source.in_([VERSION,ACTIVITY_VERSION]),FinanceIngestBatch.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None)).order_by(FinanceIngestBatch.created_at.desc()).all()
    for batch in batches:
        for account in batch.summary.get('accounts',[]):
            if account['asset_id']==asset_id:return {k:v for k,v in account.items() if k not in {'asset_id','account'}}
    return None

def distance_for_day(day,record,typical,estimate_basis,*,typical_coverage=0):
    value=record.get('distance_km') if record else None
    available=value is not None
    observed=D(money(value)) if available else D(0)
    estimate=D(0)
    if not available:estimate=D(money(typical))
    elif observed>0 and typical_coverage and D(str(record.get('covered_seconds') or 0))<D(str(typical_coverage))/2:
        estimate=max(D(0),D(money(typical))-observed)
    return dict(version=VERSION,date=str(day),observed_available=available,observed_km=money(observed),estimated_km=money(estimate),total_km=money(observed+estimate),
        basis='dataset_intervals' if available and not estimate else 'dataset_plus_estimate' if available else 'estimated_gap',
        estimate_basis=estimate_basis if estimate else 'No distance added to qualified observed intervals',covered_seconds=record.get('covered_seconds') if record else None,
        dataset_as_of=record.get('as_of') if record else None,method='Qualified observed km + explicitly estimated missing km. Low-coverage positive days may be filled to the same-vehicle typical day; qualified zero stays zero. Trips, fares and locations are estimated, not provider-reported paid journeys.')

def aligned_workday(profile,day,alignment,state=None,*,plan=None,activity=None):
    planned=plan is not None
    km=D(alignment['total_km']);scenario=profile.get('scenario') or {};account=profile['account_ref'];index=int(account.split('-')[-1])-1001
    capacity=D(scenario.get('usable_kwh','8.4'));stock=D(state['kwh']) if state else capacity*D('.6');stock_value=D(state['value']) if state else D(money(stock/D('.9')*13))
    opening=stock;opening_value=stock_value;reserve=capacity*D('.15');clock=datetime.combine(day,time(4 if planned and km>240 else 6),ZoneInfo('Asia/Kolkata'))
    ev=scenario.get('insurance') or {};old_trips=int(ev.get('eligible_trips',10));score=driving_score(ev.get('braking_events',3),ev.get('acceleration_events',3),old_trips*720,old_trips,qualified=True,provenance='declared_scenario')
    style={'Smooth':'smooth','Normal':'mixed','Harsh':'aggressive'}.get(score['style'],'mixed')
    count=len(plan) if planned else int((km/D(12)).to_integral_value(rounding=ROUND_CEILING)) if km else 0
    if planned and sum((D(p['km']) for p in plan),D(0))!=km:raise ValueError('Paid-work allocation must reconcile with canonical daily distance')
    trips=[];charging=[];used_km=D(0);consumed_value=D(0);net_energy=D(0)
    for i in range(count):
        distance=D(plan[i]['km']) if planned else D(money(km/count)) if i<count-1 else km-used_km;used_km+=distance
        minutes=D(plan[i]['moving_minutes']) if planned else (distance/D(22)*60).quantize(D('.01'))
        inputs=EnergyInputs(distance_km=distance,baseline_wh_per_km=45,driving_style=style,traffic='mixed',load_fraction='0.5',duration_minutes=minutes,regen_fraction=str(D('.08')+D('.02')*(index%4)))
        energy=energy_breakdown(inputs);use=D(energy['net_battery_kwh'])
        if use+reserve>stock:
            target=min(capacity,max(capacity*D('.85'),use+reserve));wall=((target-stock)/D('.9')).quantize(Q,rounding=ROUND_CEILING);delivered=(wall*D('.9')).quantize(Q)
            charger='DC' if km>120 or charging else 'AC';duration=max(1,int((wall/(D(10) if charger=='DC' else D('3.3'))*60).to_integral_value(rounding=ROUND_CEILING)))
            if planned:
                location={**plan[i]['origin'],'name':'Assumed charging stop','station_name':'Charging allowance','evidence_status':'assumed','method':'Inventory refill allowance near an assumed work location; no station visit is established.'}
                snapshot=planning_cost_snapshot(wall_kwh=wall,delivered_kwh=delivered,started_at=clock,duration_minutes=duration,charger_type=charger,location=location)
            else:
                loc=PLACES[(i+2)%len(PLACES)];energy_inputs=EnergyInputs(distance_km=0,duration_minutes=0,measured_net_kwh=delivered)
                command=CostInputs(source_kind='location_estimate',evidence_kind='manual_entry',latitude=loc[1],longitude=loc[2],station_name=loc[0]+' illustrated charging hub',operator='ANERT',charger_type=charger,started_at=clock,duration_minutes=duration,meter_kwh=wall,energy=energy_inputs)
                snapshot=cost_snapshot(command);snapshot.update(provenance='declared_scenario',quantity_basis='modelled_wall_energy')
                snapshot['energy'].update(basis='declared_engineering_estimate',assumption_note='Estimated refill of the continuous demonstration battery stock, not measured battery energy.')
            charge=dict(reference=f'EST-{account}-{day}-C{len(charging)+1}',after_trip=i,time=clock.strftime('%H:%M'),duration_minutes=duration,kwh=qty(wall),tariff=snapshot['reference_estimate']['unit_price'],cost=snapshot['amount'],source='Assumed inventory refill; retained planning tariff, geographic eligibility unconfirmed' if planned else 'Published tariff applied to estimated energy and illustrated location',costing=snapshot,location=snapshot['location'],battery_delivered_kwh=qty(delivered),charging_loss_kwh=qty(wall-delivered),starting_battery_kwh=qty(stock),ending_battery_kwh=qty(stock+delivered),evidence_status='assumed')
            charging.append(charge);stock+=delivered;stock_value+=D(charge['cost']);clock+=timedelta(minutes=duration)
            if stock>capacity:raise ValueError('Estimated charge exceeds declared battery capacity')
        if use>stock:raise ValueError('Estimated trip exceeds available battery stock')
        cost=D(money(stock_value*use/stock));gross=D(money(distance*22));fees=D(money(distance*3));payout=gross-fees;other=D(money(distance*2))
        origin=PLACES[i%len(PLACES)];destination=PLACES[(i+1)%len(PLACES)]
        trip=dict(reference=f'EST-{account}-{day}-T{i+1}',time=clock.strftime('%H:%M'),route=origin[0]+' to '+destination[0],origin=dict(name=origin[0],latitude=origin[1],longitude=origin[2]),destination=dict(name=destination[0],latitude=destination[1],longitude=destination[2]),maps_url=f'https://www.google.com/maps/dir/?api=1&origin={origin[1]},{origin[2]}&destination={destination[1]},{destination[2]}',distance_basis='Estimated trip partition of the aligned daily total; endpoints illustrate a multi-stop route, not a measured road path',km=money(distance),gross=money(gross),fees=money(fees),payout=money(payout),energy=energy,consumed_energy_kwh=energy['wall_equivalent_kwh'],other_cost=money(other),payment_status='Estimated fare; no payment confirmation',source='Estimated demo trip anchored to daily vehicle activity',starting_battery_kwh=qty(stock),ending_battery_kwh=qty(stock-use),unit_cost_per_battery_kwh=qty(stock_value/stock),energy_cost=money(cost),operating_net=money(payout-cost-other),moving_minutes=str(minutes))
        if planned:
            trip.update({k:plan[i].get(k) for k in ('origin','destination','movement_id','departure_window','arrival_window','recorded_path','evidence_status','method','source_period','assumptions','turnaround_minutes')})
            trip.update(route=f'Work leg {i+1}',maps_url=None,distance_basis=plan[i]['method'],source='Estimated paid-work assumption derived from qualified movement and daily distance',payment_status='Assumed fare; payment not confirmed',started_at=clock.isoformat(),ended_at=(clock+timedelta(minutes=float(minutes))).isoformat(),timing_basis='Estimated inventory-ledger sequence; inferred source departure/arrival windows are retained separately.',activity_version=ACTIVITY_VERSION)
        trips.append(trip);stock-=use;stock_value-=cost;consumed_value+=cost;net_energy+=use;clock+=timedelta(minutes=float(minutes)+(plan[i].get('turnaround_minutes',3) if planned else 3))
    if clock.date()!=day:raise ValueError('Estimated work schedule exceeds the local calendar day')
    def total(field):return sum((D(t[field]) for t in trips),D(0))
    cash_charged=sum((D(c['cost']) for c in charging),D(0));other=total('other_cost');allocated=D(0);expenses=[]
    for i,(category,weight) in enumerate([('Parking',D('.2')),('Tolls',D('.1')),('Maintenance and tyres allowance',D('.7'))]):
        amount=D(money(other*weight)) if i<2 else other-allocated;allocated+=amount;expenses.append(dict(reference=f'EST-{account}-{day}-E{i+1}',category=category,cost=money(amount),source='Estimated allowance under existing INR2/km work-cost assumption'))
    wall=sum((D(c['kwh']) for c in charging),D(0))
    return dict(version=ACTIVITY_VERSION if planned else VERSION,provenance='declared_scenario',date=str(day),alignment=alignment,location_basis=GEOGRAPHY if planned else 'Illustrated Kochi operations so the existing cited ANERT tariffs apply; masked dataset GPS does not establish these locations. Vehicle purchase-price city is unchanged.',activity=activity if planned else None,trips=trips,charging=charging,expenses=expenses,
        battery_ledger=dict(usable_kwh=str(capacity),opening_kwh=qty(opening),opening_energy_value=money(opening_value),opening_unit_price='13',opening_price_source='Initial stock uses the existing published non-solar AC reference; later opening inventory is carried from the previous day',source_url=SOURCE_URL,net_consumed_kwh=qty(net_energy),wall_purchased_kwh=qty(wall),charging_efficiency='.9',closing_kwh=qty(stock),closing_energy_value=money(stock_value),consumed_energy_value=money(consumed_value),method='Continuous battery and cost inventory: opening stock + estimated delivered charging - net trip consumption = closing stock; closing quantity/value becomes the next day opening. Regen is subtracted once in trip energy.'),
        totals=dict(trip_count=count,km=money(km),gross=money(total('gross')),fees=money(total('fees')),payout=money(total('payout')),consumed_energy_cost=money(consumed_value),charging_cash=money(cash_charged),other_cost=money(other),operating_net=money(total('payout')-consumed_value-other),work_cash_surplus=money(total('payout')-cash_charged-other)),
        rates=RATES,allocation='Dataset distance and explicit gap estimates feed the same trip ledger. Estimated gross less fees gives payout; consumed battery cost and work allowances give operating earnings. Cash deducts charging purchases once; EMI and insurance purchase costs are not deducted again.')


def stage(db,admin,*,reporting_at=None,activity_source=None):
    version=ACTIVITY_VERSION if activity_source else VERSION
    def revision_id(value):return identity(value,version)
    if get_settings().environment.lower() not in {'demo','development','test'} or db.get_bind().dialect.name!='sqlite':raise ValueError('An isolated local demo SQLite database is required')
    partner=db.get(FinancePartner,PARTNER);head=latest(db,PARTNER)
    if not partner or partner.name!='Trickee Finance Demo' or not head or head.summary.get('provenance')!='declared_scenario':raise ValueError('Only the existing synthetic dealer demo may be aligned')
    if admin.role!='trickee_admin' or not admin.is_active:raise ValueError('An existing active administrator is required')
    now=reporting_at or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('An explicit reporting timezone is required')
    today=now.astimezone(ZoneInfo(partner.timezone)).date();end=today-timedelta(days=1)
    assets=db.query(FinanceAsset).filter_by(partner_id=PARTNER,data_tag='finance').order_by(FinanceAsset.external_asset_id).all()
    if not assets or any(a.source!='dealer-demo-history' or a.mapping.get('dealer_profile',{}).get('provenance')!='declared_scenario' for a in assets):raise ValueError('All targeted assets must be declared dealer examples')
    if {a.id for a in assets}!={r['asset_id'] for r in head.summary['records']}:raise ValueError('Preserve complete statement coverage')
    if activity_source and {a.external_asset_id for a in assets}!=set(activity_source['vehicles']):raise ValueError('Activity revision must include every dataset-linked account, with no extra vehicle')
    # Real user-entered charging records require explicit reconciliation, never automatic replacement.
    from app.models import FinanceChargingCost
    if db.query(FinanceChargingCost.id).filter_by(partner_id=PARTNER).first():raise ValueError('Reconcile existing driver charging reports before regenerating demo estimates')
    starts=[date.fromisoformat(a.mapping.get('oem_history',{}).get('start_date',str(today-timedelta(days=60)))) for a in assets]
    known=[at(a.mapping['oem_history']['as_of']) for a in assets if a.mapping.get('oem_history',{}).get('as_of')]
    history_cutoff=min(now,max(known)) if known else now
    history=portfolio_history(db,FinanceScope(admin.id,PARTNER,True),min(starts),min(end,max(date.fromisoformat(a.mapping.get('oem_history',{}).get('end_date',str(end))) for a in assets)),as_of=history_cutoff)
    histories={h['id']:h for h in history['assets']}
    previous=db.query(FinanceRideEarnings).filter_by(partner_id=PARTNER,source='dealer-demo-v1').order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()).all();latest_work={}
    for r in previous:latest_work.setdefault((r.asset_id,r.ride_id),r)
    if any(r.evidence_level!='demo_scenario' and r.raw_payload.get('provenance')!='declared_scenario' for r in latest_work.values()):raise ValueError('Do not replace non-demo earnings')
    source_digest=digest(dict(version=version,date=str(today),history=history['scope_fingerprint'],rates=RATES,**({'activity_source':activity_source['source_fingerprint'],'reporting_at':now.isoformat()} if activity_source else {}),profiles=[(a.id,{k:v for k,v in a.mapping['dealer_profile'].items() if k!='work_alignment'}) for a in assets]))
    manifest_id=revision_id(source_digest)
    if db.get(FinanceIngestBatch,manifest_id):return dict(status='already_present',version=version,manifest=manifest_id,accounts=len(assets))
    peers={}
    for a in assets:
        cls=a.mapping.get('oem_profile',{}).get('vehicle_class') or ('Cargo' if 'Xtra' in a.mapping['dealer_profile'].get('loan_estimate',{}).get('assumed_model','') else 'Passenger')
        peers[a.id]=cls
    result=[];added=0
    for a in assets:
        h=histories[a.id];days={d['date']:d for d in h['daily']};positive=[D(str(d['distance_km'])) for d in h['daily'] if d['distance_km'] is not None and d['distance_km']>0]
        peer=[D(str(d['distance_km'])) for b in assets if peers[b.id]==peers[a.id] and b.id!=a.id for d in histories[b.id]['daily'] if d['distance_km'] is not None and d['distance_km']>0]
        profile=copy.deepcopy(a.mapping['dealer_profile']);source_version=a.mapping.get('oem_history',{}).get('projection_version');raw={}
        activity_vehicle=activity_source['vehicles'][a.external_asset_id] if activity_source else None
        if activity_vehicle:
            peers_with_points=[v for v in activity_source['vehicles'].values() if v['vehicle']!=a.external_asset_id and v['points']]
            same_oem=[v for v in peers_with_points if v['oem']==activity_vehicle['oem']];location_peers=same_oem or peers_with_points
            anchors=[p for v in location_peers for p in v['points'][::max(1,len(v['points'])//20)]]
            assumed_location=dict(lat=median(p['lat'] for p in anchors),lng=median(p['lng'] for p in anchors)) if anchors else None
            peer_speeds=[v['pattern']['speed_kmh'] for v in location_peers if v['pattern'].get('speed_kmh')]
            pace=activity_vehicle['pattern'].get('speed_kmh') or (median(peer_speeds) if peer_speeds else 20)
            work_pattern=dict(speed_kmh=pace,trip_km=min(24,max(6,float(pace)*(activity_vehicle['pattern'].get('movement_minutes') or 30)/60)),location=assumed_location,basis='Own eligible speed/movement pattern; missing patterns use same-OEM or cohort peers. Paid journey count, fares and locations remain assumptions.')
        if source_version:
            slim=type_coerce(func.json_remove(FinanceDailyMetric.payload,'$.series','$.speed_bins','$.moving_hours'),JSON)
            records=db.query(FinanceDailyMetric.local_date,slim.label('payload'),FinanceDailyMetric.input_hash).filter(FinanceDailyMetric.asset_id==a.id,FinanceDailyMetric.partner_id==PARTNER,FinanceDailyMetric.version.like(source_version+'%')).all()
            for row in records:
                if at(row.payload['as_of'])<=at(history['as_of']) and (str(row.local_date) not in raw or at(raw[str(row.local_date)]['as_of'])<at(row.payload['as_of'])):raw[str(row.local_date)]={**row.payload,'source_hash':row.input_hash}
        speed_estimates=[]
        for r in raw.values():
            speed=r.get('fields',{}).get('speed',{});cad=r.get('cadence',{}).get('speed',{})
            if speed.get('mean') and speed['mean']>0 and cad.get('first') and cad.get('last'):
                hours=min(D(8),D(str((at(cad['last'])-at(cad['first'])).total_seconds()/3600)))
                if hours>0:speed_estimates.append(D(str(speed['mean']))*hours)
        coverage=[D(str(d.get('covered_seconds') or 0)) for d in h['daily'] if d['distance_km'] is not None and d['distance_km']>0]
        typical=median(positive) if positive else median(speed_estimates) if speed_estimates else median(peer) if peer else D(80)
        basis='Same-vehicle qualified-day median' if positive else 'Sampled speed mean times observed signal span, capped at8hours; representative-sampling estimate, not integrated measured distance' if speed_estimates else 'Same-class peer daily median; an assumed activity pattern' if peer else 'Declared80km operating-day assumption; no qualified source anchor'
        by_day={}
        for (aid,_),row in latest_work.items():
            if aid!=a.id:continue
            day_key=row.completed_at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date()
            if row.status!='completed' or day_key in by_day:raise ValueError('Resolve duplicate or non-completed demo workdays before alignment')
            by_day[day_key]=row
        old_dates=[r.completed_at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date() for (aid,_),r in latest_work.items() if aid==a.id]
        start=min([min(starts)]+old_dates);state=None;totals=dict(observed=D(0),estimated=D(0),km=D(0),payout=D(0),net=D(0));work=[]
        for offset in range((end-start).days+1):
            day=start+timedelta(days=offset);record=days.get(str(day));week=[D(str(d['distance_km'])) for d in h['daily'] if d['distance_km'] is not None and d['distance_km']>0 and date.fromisoformat(d['date']).weekday()==day.weekday()]
            target=median(week) if len(week)>=3 else typical;day_basis='Same-vehicle weekday median' if len(week)>=3 else basis
            source=raw.get(str(day));observed_speed=(source or {}).get('fields',{}).get('speed',{});cad=(source or {}).get('cadence',{}).get('speed',{})
            if (not record or record['distance_km'] is None) and observed_speed.get('mean') and observed_speed['mean']>0 and cad.get('first') and cad.get('last'):
                hours=min(D(8),D(str((at(cad['last'])-at(cad['first'])).total_seconds()/3600)))
                if hours>0:target=D(str(observed_speed['mean']))*hours;day_basis='Sampled speed mean times signal span (at most8hours); estimated distance, not odometer measurement'
            activity_day=(activity_vehicle['days'].get(str(day)) or dict(date=str(day),minutes=dict(driving=0,waiting=0,parked=0,stationary=0,unobserved=1440),states=[],movements=[],coordinate_samples=[],coordinate_count=0,evidence_status='unknown',source_period=activity_vehicle['source_period'],geographic_note=GEOGRAPHY)) if activity_vehicle else None
            if activity_day and (not record or record['distance_km'] is None) and activity_day.get('speed_distance_estimate_km') is not None:
                target=D(str(activity_day['speed_distance_estimate_km']));day_basis='Reported-speed integration across eligible intervals up to 10 minutes; estimated travel distance, not qualified odometer or GPS road distance'
                if activity_day.get('speed_coverage_minutes',0)<120 and target>0:target=max(target,typical);day_basis+='; own/peer daily allowance fills sparse coverage'
            alignment=distance_for_day(day,record,target,day_basis,typical_coverage=median(coverage) if coverage else 0)
            alignment.update(dataset_version=h['dataset'],dataset_as_of=history['as_of'],source_hash=(source or {}).get('source_hash'),source_window=[history['window_start'],history['window_end']])
            if activity_vehicle:
                alignment.update(version=version,activity_source_hash=activity_vehicle['file_hash'],provider_period=activity_vehicle['source_period'],reporting_date=str(today),method='Qualified odometer contribution is preserved; missing distance is estimated from eligible speed intervals or own/peer patterns. Coordinates are never moved to reconcile distance.')
                pattern={**work_pattern,'speed_kmh':max(float(work_pattern['speed_kmh']),float(alignment['total_km'])/10)}
                plan=estimate_trip_plan(activity_vehicle,day,alignment['total_km'],pattern)
                detail=aligned_workday(profile,day,alignment,state,plan=plan,activity=activity_day)
                detail.update(activity_revision=manifest_id,reporting_at=now.isoformat(),source_quality=activity_vehicle['quality'],source_period=activity_vehicle['source_period'],evidence_status='estimated',distance_discrepancy=dict(qualified_odometer_km=alignment['observed_km'] if alignment['observed_available'] else None,allocated_paid_work_km=alignment['total_km'],gps_road_km=None,reason='Geographic meaning is unconfirmed. Paid-work allocations reconcile to the daily ledger, not to a forced coordinate path.'))
            else:detail=aligned_workday(profile,day,alignment,state)
            state=dict(kwh=detail['battery_ledger']['closing_kwh'],value=detail['battery_ledger']['closing_energy_value']);t=detail['totals'];work.append(detail)
            for k,f in [('observed','observed_km'),('estimated','estimated_km')]:totals[k]+=D(alignment[f])
            for k,f in [('km','km'),('payout','payout'),('net','operating_net')]:totals[k]+=D(t[f])
            old=by_day.get(day);ride=old.ride_id if old else f"{profile['account_ref']}:{day}";revision=(old.revision+1) if old else 1
            payload=dict(work_km=t['km'],work_cost=money(D(t['consumed_energy_cost'])+D(t['other_cost'])),energy_kwh=qty(sum((D(x['energy']['wall_equivalent_kwh']) for x in detail['trips']),D(0))),breakdown=detail,provenance='declared_scenario',alignment_version=version,alignment=alignment)
            db.add(FinanceRideEarnings(id=revision_id(a.id+':'+ride+':'+source_digest),partner_id=PARTNER,asset_id=a.id,source='dealer-demo-v1',ride_id=ride,revision=revision,payload_hash=digest(payload),completed_at=datetime.combine(day,time(23,59),ZoneInfo(partner.timezone)).astimezone(timezone.utc).replace(tzinfo=None),created_at=now.astimezone(timezone.utc).replace(tzinfo=None),currency='INR',gross=D(t['gross']),fees=D(t['fees']),payout=D(t['payout']),evidence_level='demo_scenario',source_reference='Estimated paid work from qualified source activity and explicit assumptions' if activity_source else 'Dataset-anchored distance with explicit demo gap, trip and fare estimates',raw_payload=payload));added+=1
        recent=[w for w in work if today-timedelta(days=28)<=date.fromisoformat(w['date'])<today];moving=sum((D(t['moving_minutes'])*60 for w in recent for t in w['trips']),D(0));trips=sum(len(w['trips']) for w in recent);old_ev=(profile.get('scenario') or {}).get('insurance') or {};old_seconds=D(old_ev.get('eligible_trips',10))*720
        exposure=dict(start=str(today-timedelta(days=28)),end=str(end),eligible_trips=trips,moving_seconds=str(moving),distinct_days=sum(bool(w['trips']) for w in recent),braking_events=int((D(old_ev.get('braking_events',3))*moving/max(D(1),old_seconds)).quantize(D(1),rounding=ROUND_HALF_UP)),acceleration_events=int((D(old_ev.get('acceleration_events',3))*moving/max(D(1),old_seconds)).quantize(D(1),rounding=ROUND_HALF_UP)),basis=f'Aligned estimated trip exposure from {today-timedelta(days=28)} to {end}; abrupt-event rates preserve existing declared driving assumptions, not measured driver behaviour')
        cash_plan=copy.deepcopy((profile.get('scenario') or {}).get('cash_scenario') or dict(opening_cash='900',settlement_delay_days=1,prior_obligations=[]));cash_plan.update(declared_on=str(today),currency='INR')
        profile['work_alignment']=dict(version=version,manifest=manifest_id,reporting_date=str(today),recorded_at=now.isoformat(),start=str(start),end=str(end),dataset_as_of=history['as_of'],dataset_window=[history['window_start'],history['window_end']],totals={k:money(v) for k,v in totals.items()},exposure=exposure,cash_scenario=cash_plan,rates=RATES,estimation_basis=basis,source_fingerprint=history['scope_fingerprint'],**({'activity_source_fingerprint':activity_source['source_fingerprint'],'source_quality':activity_vehicle['quality'],'source_period':activity_vehicle['source_period'],'geographic_note':GEOGRAPHY} if activity_source else {}))
        mapping=copy.deepcopy(a.mapping);mapping['dealer_profile']=profile;a.mapping=mapping;result.append(dict(asset_id=a.id,account=profile['account_ref'],**profile['work_alignment']))
    db.add(FinanceIngestBatch(id=manifest_id,partner_id=PARTNER,source=version,mapping_version=version,payload_hash=source_digest,imported_by=admin.id,created_at=now.astimezone(timezone.utc).replace(tzinfo=None),summary=dict(version=version,reporting_date=str(today),reporting_at=now.isoformat(),accounts=result,source_fingerprint=history['scope_fingerprint'],repayment_revision=head.id,**({'activity_files':activity_source['files'],'activity_source_fingerprint':activity_source['source_fingerprint'],'geographic_note':GEOGRAPHY} if activity_source else {}),notes='Existing vehicle price references, loan and insurance policy terms retained. Earnings, trips, battery stock and charging expenses reconcile with dataset distance plus explicit estimates. Previous revisions remain immutable.')))
    db.commit()
    return dict(status='seeded',version=version,manifest=manifest_id,accounts=len(assets),earnings_revisions=added,reporting_date=str(today),repayment_revision=head.id)


def aligned_cost_reports(db,partner_id,*,asset_id=None,start=None,end=None,cutoff=None):
    """Render costs from the same latest work revisions, not the obsolete v3 receipt seed."""
    if partner_id!=PARTNER:return set(),[]
    from fastapi import HTTPException
    cutoff=cutoff or datetime.now(timezone.utc)
    query=db.query(FinanceRideEarnings.id,FinanceRideEarnings.asset_id,FinanceRideEarnings.ride_id,FinanceRideEarnings.completed_at).filter(FinanceRideEarnings.partner_id==PARTNER,FinanceRideEarnings.source=='dealer-demo-v1',FinanceRideEarnings.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None))
    if asset_id:query=query.filter(FinanceRideEarnings.asset_id==asset_id)
    heads=query.order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()).limit(10001).all()
    if len(heads)>10000:raise HTTPException(422,'Choose a smaller demo cost scope')
    seen=set();ids=[]
    for row in heads:
        key=(row.asset_id,row.ride_id)
        if key in seen:continue
        seen.add(key);day=str(row.completed_at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo('Asia/Kolkata')).date())
        if (not start or str(start)<=day) and (not end or day<=str(end)):ids.append(row.id)
    from app.services.finance_receipt_reads import summary_receipts
    rows=summary_receipts(db,db.query(FinanceRideEarnings).filter(FinanceRideEarnings.id.in_(ids))).yield_per(512) if ids else []
    covered=set();items=[]
    for row in rows:
        if row.raw_payload.get('alignment_version') not in {VERSION,ACTIVITY_VERSION} or row.status!='completed':continue
        detail=row.raw_payload['breakdown'];covered.add((row.asset_id,detail['date']))
        for charge in detail['charging']:
            from app.services.charging_costing import complete_cost_snapshot
            snap=complete_cost_snapshot(charge['costing']);ref=snap['reference_estimate'];items.append(dict(session_id=identity(charge['reference']),asset_id=row.asset_id,local_date=detail['date'],revision=row.revision,status='estimated',amount=float(charge['cost']),currency='INR',energy_kwh=float(charge['kwh']),energy_source='engineering_model',unit_price_per_kwh=float(ref['unit_price']),session_fee=0,charging_efficiency=.9,source='planning_assumption' if detail['version']==ACTIVITY_VERSION else 'reviewed_tariff',source_url=ref['source_url'],source_checked_on=ref['source_checked_on'],location=snap['location'],costing=snap,bill=None,can_edit=False,can_estimate=False,demo=True,driver_reference='Estimated work plan' if detail['version']==ACTIVITY_VERSION else 'Estimated aligned demo',asset_label=row.ride_id.split(':')[0],started_at=snap['inputs']['started_at'],ended_at=None,owner_key='declared-demo-driver'))
    return covered,items
