"""Shared read projections over immutable activity/financial workdays."""
from datetime import date,timedelta,datetime,timezone
from decimal import Decimal as D
from statistics import mean

def num(value):return D(str(value)) if value is not None else D(0)
def cash(value):return str(value.quantize(D('.01')))

FINANCIAL_EXPORT_FIELDS=('account_ref','activity_revision','financial_reporting_at','work_start','work_end','work_days','work_distance_km','work_gross','work_fees','work_payout','work_consumed_energy_cost','work_other_cost','work_operating_contribution','work_charging_purchases','work_cash_surplus','work_evidence','repayment_evidence')

def account_financial_export(account,reporting_at):
    """Aggregate the existing daily rows without replacing provider-history columns."""
    days=account.get('days') or [];alignment=account.get('alignment') or {}
    result=dict(account_ref=account.get('account_ref'),activity_revision=alignment.get('activity_revision'),financial_reporting_at=reporting_at,work_evidence='estimated',repayment_evidence='assumed')
    result.update(work_start=min((d['date'] for d in days if d.get('date')),default=None),work_end=max((d['date'] for d in days if d.get('date')),default=None),work_days=len(days))
    for name,field in [('work_gross','gross'),('work_fees','fees'),('work_payout','payout'),('work_consumed_energy_cost','consumed_energy_cost'),('work_other_cost','other_cost'),('work_operating_contribution','operating_net'),('work_charging_purchases','charging_cash'),('work_cash_surplus','work_cash_surplus')]:
        values=[(d.get('summary') or {}).get(field) for d in days]
        result[name]=cash(sum((num(v) for v in values),D(0))) if values and all(v is not None for v in values) else None
    distances=[d.get('km') for d in days]
    result['work_distance_km']=cash(sum((num(v) for v in distances),D(0))) if distances and all(v is not None for v in distances) else None
    return result

def inventory_context(days,profile):
    days=sorted(days,key=lambda d:d['date']);latest=days[-1] if days else {};ledger=latest.get('battery_ledger') or {}
    first=str(date.fromisoformat(latest['date'])-timedelta(days=14)) if latest else ''
    recent=[d for d in days if d['date']>=first];km=sum((num((d.get('totals') or {}).get('km')) for d in recent),D(0));energy=sum((num((d.get('battery_ledger') or {}).get('net_consumed_kwh')) for d in recent),D(0))
    capacity=num(ledger.get('usable_kwh') or profile.get('scenario',{}).get('usable_kwh'));stock=ledger.get('closing_kwh');basis='Calculated from the selected activity revision; capacity and energy coefficients remain assumptions'
    if not (km>0 and energy>0):
        recent=days;km=sum((num((d.get('totals') or {}).get('km')) for d in recent),D(0));energy=sum((num((d.get('battery_ledger') or {}).get('net_consumed_kwh')) for d in recent),D(0));basis='Own-history consumption estimate; recent days have no positive moving-work coverage'
    rate=energy*1000/km if km>0 and energy>0 else num(profile.get('work_alignment',{}).get('rates',{}).get('baseline_wh_per_km'))
    if not (km>0 and energy>0):basis='Assumed retained consumption benchmark; positive own-history consumption needs verification'
    return dict(capacity_kwh=str(capacity) if capacity else None,wh_per_km=str(rate) if rate>0 else None,consumption_source=basis,consumption_start=recent[0]['date'] if recent and km>0 else None,consumption_end=latest.get('date'),baseline_soc=str(num(stock)/capacity*100) if stock is not None and capacity else None,baseline_at=latest.get('date','')+'T18:29:00+00:00' if latest else None,baseline_source='seeded_inventory',activity_revision=latest.get('activity_revision'),provider_evidence_through=(latest.get('source_period') or {}).get('end'))


def work_energy_outlook(days,profile,as_of):
    """The same dated stock/consumption budget used by Fleet and driver planning."""
    from app.services.soc_energy_planning import calculate_plan
    normalized=[{**d,'totals':d.get('summary') or {'km':d.get('km')}} for d in days]
    context=inventory_context(normalized,profile);plan=calculate_plan(context,{},0,15,as_of)
    recent=sorted(days,key=lambda d:d['date'])[-7:];trips=sum(num((d.get('summary') or {}).get('trip_count')) for d in recent);distance=sum(num(d.get('km')) for d in recent)
    typical=distance/trips if trips>0 else D(10);speeds=[num(d['planning_speed_kmh']) for d in recent if d.get('planning_speed_kmh')];pace=sum(speeds)/len(speeds) if speeds else D(22)
    routes=[]
    for name,factor in [('Short work leg',D('.5')),('Typical work leg',D(1)),('Long work leg',D('1.5'))]:
        km=max(D('.5'),typical*factor).quantize(D('.01'));result=calculate_plan(context,{},km,15,as_of)
        routes.append(dict(name=name,km=float(km),wh_per_km=float(num(context['wh_per_km'])) if context['wh_per_km'] else None,range_km=float(result['range_km']) if result['range_km'] is not None else None,arrival_soc=float(result['arrival_soc']) if result['arrival_soc'] is not None else None,minutes=float((km/max(D(1),pace)*60).quantize(D('.01'))),evidence_status='estimated',method='Selected work-ledger distance pattern and dated inventory; geographic meaning is unconfirmed'))
    return dict(soc=float(context['baseline_soc']) if context['baseline_soc'] is not None else None,usable_kwh=float(context['capacity_kwh']) if context['capacity_kwh'] is not None else None,reserve=15,routes=routes,energy_plan=plan)

def day_projection(day):
    trips=day.get('trips',[]);minutes=sum((num(t.get('moving_minutes')) for t in trips),D(0));km=num(day.get('totals',{}).get('km'));energy=num(day.get('battery_ledger',{}).get('net_consumed_kwh'))
    return dict(travel_minutes=float(minutes),average_speed_kmh=float(km/minutes*60) if minutes else 0,modelled_power_kw=float(energy/minutes*60) if minutes else 0,turnaround_minutes=float(sum((num(t.get('turnaround_minutes',3)) for t in trips),D(0))),evidence_status='calculated')

def impact_projection(vehicles,report_date,pace=18,db=None):
    from app.services.activity_metrics import dataset_metrics,legacy_values,COMPATIBILITY,application_intervals
    if not 1<=D(str(pace))<=60:raise ValueError('Choose a comparison pace between 1 and 60 km/h')
    app=application_intervals(db,[v['vehicle_id'] for v in vehicles],report_date,report_date) if db is not None else dict(charging=[],waiting=[])
    from app.services.recommendation_evidence import recommendation_counts,empty
    recommendations=recommendation_counts(db,[v['vehicle_id'] for v in vehicles],report_date,report_date)
    reports=[]
    for vehicle in vehicles:
        selected={**vehicle,'days':[d for d in vehicle['days'] if d['date']==str(report_date)]}
        day=next(iter(selected['days']),None)
        known_day=day is not None
        day=day or dict(trips=[],activity={},calculated={})
        evidence=dataset_metrics([selected],report_date,report_date,app={k:[r for r in rows if r['vehicle_id']==vehicle['vehicle_id']] for k,rows in app.items()})
        values=legacy_values(evidence)
        values.update(operating_contribution_inr=float(num(day['operating_net'])) if day.get('operating_net') is not None else None,charging_purchases_inr=float(num(day['charging_cash'])) if day.get('charging_cash') is not None else None,
            estimated_work_allocations=len(day['trips']) if known_day else None,delivered_orders=None,distance_km=float(num(day['aligned_km'])) if day.get('aligned_km') is not None else None,
            travel_minutes=float(num(day['calculated'].get('travel_minutes'))) if known_day else None,acknowledged_nudges=None,
            telemetry_rows=day.get('activity',{}).get('coordinate_count'))
        reports.append(dict(driver_id=vehicle['vehicle_id'],driver_code=vehicle['source_vehicle'],driver_name=vehicle['source_vehicle']+' · '+vehicle['oem'].title(),
            headline=f"{len(day['trips'])} estimated work allocations; stationary purpose unknown" if known_day else 'No work-ledger entry for this date; activity and cash amounts unavailable',confidence='low',metrics=values,metric_evidence=evidence,recommendation_evidence={**{k:v for k,v in recommendations.items() if k not in ('vehicles','drivers')},'summary':recommendations['vehicles'].get(vehicle['vehicle_id'],empty(db is not None))},source_minutes=day.get('activity',{}).get('minutes',{})))
    evidence=dataset_metrics(vehicles,report_date,report_date,app=app)
    summary=legacy_values(evidence)
    partial_totals={}
    for key in ('operating_contribution_inr','charging_purchases_inr','estimated_work_allocations','distance_km','travel_minutes','telemetry_rows'):
        values=[row['metrics'][key] for row in reports]
        summary[key]=round(sum(values),2) if values and all(v is not None for v in values) else None
        known=[v for v in values if v is not None]
        partial_totals[key]=dict(known_subtotal=round(float(sum((num(v) for v in known),D(0))),2) if known else None,available_vehicles=len(known),selected_vehicles=len(vehicles),missing_vehicles=len(values)-len(known),classification='estimated')
    summary.update(confidence='low',delivered_orders=None,acknowledged_nudges=None,active_vehicles=sum(bool(r['metrics']['estimated_work_allocations']) for r in reports))
    return dict(generated_at=datetime.now(timezone.utc).isoformat(),period=dict(date=str(report_date),start=str(report_date),end=str(report_date),timezone='Asia/Kolkata'),
        headline='Daily activity evidence and work planning',comparison_basis='Durations are distinct from benefits. No counterfactual or recorded intervention outcome establishes savings or avoided incidents.',
        summary=summary,partial_totals=partial_totals,metric_evidence=evidence,recommendation_evidence={k:v for k,v in recommendations.items() if k not in ('vehicles','drivers')},driver_reports=reports,compatibility=COMPATIBILITY,
        tool_evidence=[dict(tool='Shared daily work ledger',records=len(reports),source='declared_scenario')],demo_only=True,decision_authorized=False,provenance='declared_scenario')


def chart_projection(vehicles,start,end,days=7,db=None):
    from app.services.waiting_time import waiting_summary
    from app.services.activity_metrics import dataset_metrics,COMPATIBILITY
    from app.services.charging_activity import charging_projection
    from app.services.closing_battery import dataset_records,projection as closing_projection
    first=max(str(start),str(date.fromisoformat(str(end))-timedelta(days=days-1)))
    work=[d for v in vehicles for d in v['days'] if first<=d['date']<=str(end)];dates=sorted({d['date'] for d in work});series=[];activity=[];energy_bins={};speed_bins={}
    for key in dates:
        rows=[d for d in work if d['date']==key];minutes=sum(num(d['calculated']['travel_minutes']) for d in rows);km=sum(num(d['aligned_km']) for d in rows);consumption=sum(num(d['battery_ledger']['net_consumed_kwh']) for d in rows)
        soc=[float(num(d['battery_ledger']['closing_kwh'])/num(d['battery_ledger']['usable_kwh'])*100) for d in rows if num(d['battery_ledger']['usable_kwh'])>0]
        series.append(dict(time=key,avg_soc=round(mean(soc),2) if soc else None,avg_speed=round(float(km/minutes*60),2) if minutes else 0,energy_kw=round(float(consumption/minutes*60),2) if minutes else 0))
        activity.append(dict(time=key,trips=sum(len(d['trips']) for d in rows),charging_sessions=sum(len(d['charges']) for d in rows),charging_cash=round(float(sum(num(d['charging_cash']) for d in rows)),2)))
    for day in work:
        for trip in day['trips']:
            minutes=num(trip.get('moving_minutes'))
            if minutes<=0:continue
            energy=max(D(0),num(trip.get('starting_battery_kwh'))-num(trip.get('ending_battery_kwh')));speed=float(num(trip['km'])/minutes*60);power=float(energy/minutes*60);band=min(29,int(speed//5));speed_bins.setdefault(band,[]).append((speed,power))
            e=min(19,int(energy/D('.1')));energy_bins[e]=energy_bins.get(e,0)+1
    speed_energy=[dict(speed=round(mean(v[0] for v in values),2),energy_kw=round(mean(v[1] for v in values),2),samples=len(values),band=f'{b*5}–{(b+1)*5} km/h') for b,values in sorted(speed_bins.items())]
    distribution=[dict(band='≥1.9' if b==19 else f'{b/10:.1f}–{(b+1)/10:.1f}',trips=n) for b,n in sorted(energy_bins.items())]
    summary=dict(telemetry_rows=len(work),prediction_rows=len(series),avg_soc=round(mean(s['avg_soc'] for s in series if s['avg_soc'] is not None),2) if any(s['avg_soc'] is not None for s in series) else None,avg_speed=round(mean(s['avg_speed'] for s in series),2) if series else 0,low_soc_events=sum(num(v.get('presentation',{}).get('estimated_soc'))<25 for v in vehicles),**{k:round(float(sum(num(d[k]) for d in work)),2) for k in ['payout','operating_net','charging_cash']})
    waiting=waiting_summary(work)
    from app.services.waiting_categories import categorized_waiting,chart_view
    waiting['activity']=chart_view(categorized_waiting(vehicles,first,end,db))
    # Deployed charts still consume name/value rows; keep their shape and correct the waiting basis.
    wait_counts=[dict(name=b['band'],value=b['count'],minutes=b['minutes'],evidence_status='inferred') for b in waiting['bins']] if waiting['count'] is not None else []
    if waiting['unknown_duration_count']:wait_counts.append(dict(name='Duration unknown',value=waiting['unknown_duration_count'],minutes=None,evidence_status='inferred'))
    if waiting['activity']['count'] is not None:
        wait_counts=[dict(name=row['label'],value=row['count'],minutes=row['minutes'],evidence_status=row['evidence_type']) for row in waiting['activity']['categories'] if row['count']]
    return dict(closing_battery=closing_projection(dataset_records(vehicles,first,end),first,end,len(vehicles)),metric_evidence=dataset_metrics(vehicles,first,end,db),compatibility=COMPATIBILITY,summary=summary,telemetry_series=series,range_accuracy=[dict(time=s['time'],actual_soc=s['avg_soc'],predicted_soc=None,true_next_soc=series[i+1]['avg_soc'] if i+1<len(series) else None) for i,s in enumerate(series)],daily_activity=activity,speed_energy=speed_energy,energy_distribution=distribution,waiting_time=waiting,wait_type_counts=wait_counts,assumed_turnaround_counts=[dict(name='Assumed turnaround',value=waiting['assumed_turnaround_count'])],charging_activity=charging_projection(vehicles,first,end),charging_decisions=[dict(name=d['time'],value=d['charging_sessions'],count=d['charging_sessions'],cost=d['charging_cash'],evidence_type='estimated') for d in activity],period=dict(start=first,end=str(end)),source='Calculated from the shared activity ledger; waiting intervals are inferred, while battery, fares and paid work are estimated. Recorded charging-status periods are separate.',demo_only=True,decision_authorized=False,provenance='declared_scenario')
