"""Fleet-scoped, whitelisted activity over shared records; no telemetry writes."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models import Vehicle
from app.models.finance import FinanceAsset, FinancePartner, FinanceRideEarnings
from app.services.finance_access import FinanceScope
from app.services.oem_analytics import portfolio_history

FIELDS = ('estimated_km', 'aligned_km', 'payout', 'operating_net', 'charging_cash', 'work_cash_surplus')


def money(value):
    return str(Decimal(str(value)).quantize(Decimal('.01'))) if value is not None else None


def totals(days):
    return {field: money(sum(Decimal(str(d[field])) for d in days)) if days and all(d.get(field) is not None for d in days) else None for field in FIELDS}


def stop_details(activity):
    from app.services.soc_energy_planning import stamp
    if '_stop_samples' in activity:
        stops=[dict(s) for s in (activity.get('_stop_samples') or [])]
    else:
        stops=[]
        for block in activity.get('states',[]):
            if block['state'] not in ('waiting','parked','stationary'):continue
            point=next((p for p in activity.get('coordinate_samples',[]) if block['start']<=p['observed_at']<=block['end']),{})
            stops.append(dict(lat=point.get('lat'),lng=point.get('lng'),observed_at=point.get('observed_at'),state=block['state'],start=block['start'],end=block['end'],evidence_status='inferred'))
            if len(stops)==24:break
    for stop in stops:
        start,end=stamp(stop.get('start')),stamp(stop.get('end'))
        stop['duration_minutes']=round((end-start).total_seconds()/60,2) if start and end and end>=start else None
    return stops


def review_priority(plan, source_flags):
    """Dated planning priority, not a diagnosis or current safety clearance."""
    from app.services.soc_energy_planning import number, stamp
    soc = number(plan.get('planning_soc'))
    reserve = number(plan.get('reserve_pct'))
    result = dict(level='unknown', basis='Battery planning evidence needs verification.',
                  evidence_status='estimated' if plan.get('source') == 'seeded_inventory' else 'calculated',
                  soc_evidence_status='estimated' if plan.get('source') == 'seeded_inventory' else 'provider_recorded' if plan.get('source') == 'measured_bms' else 'calculated',
                  as_of=plan.get('as_of'), source=plan.get('source'), planning_soc=plan.get('planning_soc'),
                  critical_below_pct=plan.get('reserve_pct'), high_below_pct='25.00', decision_authorized=False)
    if plan.get('status') != 'available' or soc is None or not 0 <= soc <= 100 or reserve is None or not 0 <= reserve <= 25 or stamp(plan.get('as_of')) is None:
        return result
    if soc < reserve:
        result.update(level='critical', basis=f'Planning SOC is below the {reserve}% reserve. Review charging before assigning work.')
    elif soc < 25:
        result.update(level='high', basis='Planning SOC is below 25%. Review the next charging requirement.')
    elif source_flags:
        result.update(level='medium', basis='Source-data flags need review; these do not establish a battery fault.')
    else:
        result.update(level='low', basis='No elevated review threshold was met in the dated planning inputs; current condition is not established.')
    return result


def dataset_view(db, user, start, end, *, vehicle_id=None, include_activity=False, fleet_id=None, include_charging=False, include_history=False,include_movements=False,include_wait_signals=False,wait_signal_start=None,include_alerts=False,include_signals=False):
    if user.role not in {'fleet_operator', 'trickee_admin'} or (user.role == 'fleet_operator' and not user.fleet_id):
        raise HTTPException(403, 'Fleet access required')
    if end < start or (end-start).days > 365:
        raise HTTPException(422, 'Select 1–366 calendar days')
    query = db.query(FinanceAsset, Vehicle).join(Vehicle, FinanceAsset.operational_vehicle_id == Vehicle.id).join(FinancePartner, FinanceAsset.partner_id == FinancePartner.id).filter(Vehicle.deleted_at.is_(None), FinancePartner.is_active.is_(True), FinanceAsset.source == 'dealer-demo-history')
    if user.role == 'fleet_operator':
        if fleet_id and fleet_id != user.fleet_id:
            raise HTTPException(403, 'Fleet is outside your workspace')
        query = query.filter(Vehicle.fleet_id == user.fleet_id)
    elif fleet_id:
        query = query.filter(Vehicle.fleet_id == fleet_id)
    if vehicle_id:query=query.filter(Vehicle.id==vehicle_id)
    linked = query.order_by(FinanceAsset.external_asset_id).limit(501).all()
    if vehicle_id and not linked:raise HTTPException(404,'Vehicle is outside the selected fleet')
    if len(linked) > 500:
        raise HTTPException(422, 'Narrow the fleet scope')
    # Prefer aligned demo records when the same vehicle has a provider-only link too.
    chosen = {}
    for asset, vehicle in linked:
        if vehicle.id not in chosen or asset.source == 'dealer-demo-history':
            chosen[vehicle.id] = (asset, vehicle)
    groups = defaultdict(list)
    for asset, vehicle in chosen.values():
        groups[asset.partner_id].append((asset, vehicle))
    output = []; alerts = []; alert_search = []
    for partner_id, pairs in groups.items():
        ids = [a.id for a, _ in pairs]
        partner = db.get(FinancePartner, partner_id)
        history = portfolio_history(db, FinanceScope(user.id, partner_id), start, end, allowed_asset_ids=ids)
        histories = {a['id']: a for a in history['assets']}
        known = db.query(FinanceRideEarnings.id, FinanceRideEarnings.asset_id, FinanceRideEarnings.source, FinanceRideEarnings.ride_id).filter(FinanceRideEarnings.partner_id == partner_id, FinanceRideEarnings.asset_id.in_(ids)).order_by(FinanceRideEarnings.revision.desc(), FinanceRideEarnings.created_at.desc(), FinanceRideEarnings.id.desc()).limit(30001).all()
        if len(known) > 30000:
            raise HTTPException(422, 'Narrow the activity scope')
        seen = set(); heads = []
        for row in known:
            key = (row.asset_id, row.source, row.ride_id)
            if key not in seen:
                seen.add(key); heads.append(row.id)
        days = defaultdict(list);planning_days=defaultdict(list)
        presentations = {}
        locations = {}
        from app.services.finance_receipt_cache import receipt_rows
        period_start=datetime.combine(start,datetime.min.time(),tzinfo=ZoneInfo(partner.timezone)).astimezone(timezone.utc).replace(tzinfo=None)
        period_end=datetime.combine(end+timedelta(days=1),datetime.min.time(),tzinfo=ZoneInfo(partner.timezone)).astimezone(timezone.utc).replace(tzinfo=None)
        selected=db.query(FinanceRideEarnings).filter(FinanceRideEarnings.id.in_(heads),FinanceRideEarnings.completed_at<period_end)
        if include_activity and heads:
            from itertools import chain
            # Earlier days contribute battery planning totals, not their full route traces.
            receipts=chain(receipt_rows(db,selected.filter(FinanceRideEarnings.completed_at<period_start),fleet=True,window_start=period_start),receipt_rows(db,selected.filter(FinanceRideEarnings.completed_at>=period_start),fleet=True,include_activity=True,window_start=period_start))
        else:receipts=receipt_rows(db,selected,fleet=True,window_start=period_start,include_history=include_history) if heads else []
        for row in receipts:
            day = row.completed_at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date()
            # This contract only exposes aligned illustrative work, never borrower transactions.
            raw = row.raw_payload or {}; alignment = raw.get('alignment'); breakdown = raw.get('breakdown') or {}
            if alignment and row.status=='completed' and row.currency=='INR' and row.evidence_level=='demo_scenario' and day<=end:planning_days[row.asset_id].append({**{k:breakdown.get(k) for k in ('totals','battery_ledger','source_period','activity_revision')},'date':str(day)})
            if not start <= day <= end or row.status != 'completed' or row.currency != 'INR' or not alignment or row.evidence_level != 'demo_scenario':
                continue
            ledger = breakdown.get('battery_ledger') or {}
            trips = breakdown.get('trips') or []
            capacity = Decimal(str(ledger.get('usable_kwh') or 0))
            presentation = dict(date=str(day), estimated_soc=float(Decimal(str(ledger['closing_kwh'])) / capacity * 100) if capacity and ledger.get('closing_kwh') is not None else None,
                charging_stops=len(breakdown.get('charging') or []), location=trips[-1].get('destination') if trips else None)
            activity=breakdown.get('activity') or {}
            samples=activity.get('coordinate_samples') or ([activity['_last_fix']] if activity.get('_last_fix') else [])
            if samples:
                last_fix=samples[-1];presentation['location']=dict(name='Reported position',latitude=last_fix['lat'],longitude=last_fix['lng'],observed_at=last_fix['observed_at'],evidence_status='provider_recorded',geographic_meaning='unconfirmed',clock_basis=last_fix.get('clock_basis'))
            if presentation['location'] and (row.asset_id not in locations or str(day) > locations[row.asset_id]['date']):
                locations[row.asset_id] = dict(date=str(day), location=presentation['location'])
            if row.asset_id not in presentations or presentation['date'] > presentations[row.asset_id]['date']:
                presentations[row.asset_id] = presentation
            summary = breakdown.get('totals') or {}
            days[row.asset_id].append(dict(date=str(day), battery_ledger={k:ledger.get(k) for k in ('usable_kwh','opening_kwh','closing_kwh','net_consumed_kwh','wall_purchased_kwh','consumed_energy_value')}, observed_km=alignment.get('observed_km') if alignment.get('observed_available') else None, estimated_km=alignment.get('estimated_km'), aligned_km=alignment.get('total_km'), payout=money(row.payout), **{k:summary.get(k) for k in ('operating_net','charging_cash','work_cash_surplus','trip_count')}, trips=[{k:t.get(k) for k in ('reference','time','route','km','payout','energy_cost','operating_net','origin','destination','moving_minutes','starting_battery_kwh','ending_battery_kwh','energy','other_cost','gross','fees')} for t in breakdown.get('trips',[])], charges=[{k:c.get(k) for k in ('reference','time','kwh','cost','source','duration_minutes','location','starting_battery_kwh','ending_battery_kwh','battery_delivered_kwh')} for c in breakdown.get('charging',[])], expenses=[dict(category=e.get('category'),amount=e.get('cost')) for e in breakdown.get('expenses',[])]))
            from app.services.activity_ledger_views import day_projection
            from app.services.waiting_time import waiting_day
            projected=days[row.asset_id][-1];activity=breakdown.get('activity') or {}
            projected.update(driver_reference=getattr(row,'driver_reference',None) if getattr(row,'driver_verified',False) else None,driver_verified=bool(getattr(row,'driver_verified',False)),activity_revision=breakdown.get('activity_revision'),activity_version=breakdown.get('version'),reporting_at=breakdown.get('reporting_at'),source_period=breakdown.get('source_period'),calculated=day_projection(breakdown),activity=activity if include_activity else {k:activity.get(k) for k in ('minutes','coordinate_count','source_period','geographic_note')},movement_count=activity.get('_movement_count',len(activity.get('movements',[]))), stop_samples=stop_details(activity))
            projected['waiting_time']=waiting_day(activity)
            if include_history:
                projected['history_intervals']=activity.get('_history_intervals',activity.get('states'))
            for projected_trip,trip in zip(projected['trips'],breakdown.get('trips',[])):
                if not include_activity and breakdown.get('version')=='dataset-activity-v2':
                    projected_trip['energy']={'inputs':{'regen_fraction':(trip.get('energy') or {}).get('inputs',{}).get('regen_fraction')}}
                    for endpoint in ('origin','destination'):
                        projected_trip[endpoint]={k:v for k,v in (trip.get(endpoint) or {}).items() if k in ('name','latitude','longitude','evidence_status','observed_at')}
                projected_trip.update({k:trip.get(k) for k in ('activity_version','evidence_status','movement_id','departure_window','arrival_window','source_period','started_at','ended_at','turnaround_minutes','distance_basis','payment_status')})
                if not include_activity and breakdown.get('version')=='dataset-activity-v2':
                    for key in ('departure_window','arrival_window','source_period'):projected_trip.pop(key,None)
                if include_activity:projected_trip['recorded_path']=trip.get('recorded_path',[])
        for asset, vehicle in pairs:
            h = histories[asset.id]; work = sorted(days[asset.id], key=lambda d:d['date'])
            scenario = asset.mapping.get('dealer_profile',{}).get('scenario',{})
            insurance = asset.mapping.get('dealer_profile',{}).get('work_alignment',{}).get('exposure') or scenario.get('insurance') or {}
            from app.services.driving_score import driving_score
            trips = insurance.get('eligible_trips', 0)
            score = driving_score(insurance.get('braking_events',0), insurance.get('acceleration_events',0), insurance.get('moving_seconds',trips*720), trips, qualified=bool(trips), provenance='declared_scenario')
            from app.services.scorecard_factor import factor
            pace_factor=factor(asset,work,start,end)
            from app.services.activity_metrics import recorded_stationary
            closing_source=recorded_stationary(asset,start,end,include_closing=True,include_alerts=include_alerts,include_signals=include_signals) or {}
            for item in work:item['closing_soc_evidence']=(closing_source.get('closing_observations') or {}).get(item['date'])
            from app.services.vehicle_archetypes import resolve as resolve_archetype
            archetype=resolve_archetype(asset.mapping.get('dealer_profile') or {},asset.external_asset_id,score)
            presentation = dict(presentations.get(asset.id) or {}, personal_factor_evidence=pace_factor,driving_score=score,style=archetype['display_name'],archetype=archetype,maintenance=scenario.get('maintenance'), provenance='declared_scenario')
            model_reference = asset.mapping.get('dealer_profile', {}).get('loan_estimate') or {}
            if model_reference.get('assumed_model'):
                presentation['vehicle_name_reference'] = dict(name=model_reference['assumed_model'], evidence_status='assumed', source_url=model_reference.get('source_url'), source_checked_on=model_reference.get('source_checked_on'))
            if asset.id in locations:
                presentation.update(location=locations[asset.id]['location'], location_date=locations[asset.id]['date'])
                presentation['location_observed_at']=presentation['location'].get('observed_at') if presentation['location'].get('evidence_status')=='provider_recorded' else None
            from app.services.activity_ledger_views import inventory_context
            from app.services.soc_energy_planning import calculate_plan
            context=inventory_context(planning_days[asset.id],asset.mapping.get('dealer_profile',{}))
            presentation['energy_plan']=calculate_plan(context,{},0,15,datetime.now(timezone.utc))
            presentation['review_priority']=review_priority(presentation['energy_plan'], h['issues'])
            output.append(dict(vehicle_id=vehicle.id, vehicle_code=vehicle.vehicle_code, source_vehicle=asset.external_asset_id, oem=h['profile'].get('oem') or 'unmapped', observed_km=money(h['distance_km']), distance_status=h['distance_status'], distance_reason=h['distance_reason'], source_as_of=asset.mapping.get('oem_history',{}).get('as_of'), fields=h['fields'], issues=sorted({i.get('rule','unknown') for i in h['issues']}), history_days=h['daily'], days=work, totals=totals(work), presentation=presentation))
            active=asset.mapping.get('dealer_profile',{}).get('work_alignment') or {}
            output[-1].update(activity_revision=active.get('manifest'),activity_version=active.get('version'),reporting_at=active.get('recorded_at'),source_quality=active.get('source_quality'),provider_period=active.get('source_period'),geographic_note=active.get('geographic_note'))
            if include_signals:
                from app.services.euler_comparison import for_vehicle
                comparison = for_vehicle(asset, start, end)
                if comparison is not None:
                    output[-1]['euler_comparison'] = comparison
                from app.services.provider_signal_quality import projection
                output[-1]['source_signals']=closing_source.get('signal_quality') or projection(None,start,end)
            if include_alerts:
                from app.services.fleet_alerts import project
                alerts.extend(project(output[-1],closing_source,start,end))
                alert_search.append({**output[-1],'presentation':{**presentation,'location':closing_source.get('alert_location') or presentation.get('location')}})
            if include_history:
                from app.services.activity_metrics import recorded_stationary
                stationary=recorded_stationary(asset,start,end,include_movements=include_movements,include_ignition=include_wait_signals,ignition_start=wait_signal_start)
                if stationary is not None:output[-1]['stationary_evidence']=stationary.get('days');output[-1]['stationary_source']=stationary
                if include_movements:output[-1]['movement_evidence']=(stationary or {}).get('movements')
                if include_wait_signals:output[-1]['ignition_evidence']=(stationary or {}).get('ignition_spans',[])
            if include_charging:
                from app.services.charging_activity import recorded_for_asset
                output[-1]['recorded_charging'] = recorded_for_asset(asset, start, end)
    all_days = [d for v in output for d in v['days']]
    valid = [Decimal(v['observed_km']) for v in output if v['observed_km'] is not None]
    periods=[v.get('provider_period') or {} for v in output]
    if include_alerts and alerts:
        from app.services.fleet_charging_stations import nearest_station_context
        charger_context=nearest_station_context(alert_search,start,end)
        alerts=[{**row,'nearest_charger_context':charger_context.get(row['vehicle_id'])} for row in alerts]
    from app.services.fleet_alerts import ordered
    from app.services.provider_signal_quality import summary
    return dict(start=str(start), end=str(end), currency='INR', vehicles=output, **(dict(signal_quality_summary=summary(output)) if include_signals else {}), **(dict(alerts=ordered(alerts)) if include_alerts else {}), totals=dict(**totals(all_days), observed_km=money(sum(valid)) if valid else None), eligible_vehicles=len(valid), provider_period=dict(start=min((p['start'] for p in periods if p.get('start')),default=None),end=max((p['end'] for p in periods if p.get('end')),default=None)), evidence='Provider history is dated and partial. Movement is inferred; paid work, fares, charging and expenses are estimated. Geographic meaning remains unconfirmed.')

