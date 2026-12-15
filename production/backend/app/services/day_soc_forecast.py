"""Rolling 24-hour read-only forecast over the shared activity/energy planner."""
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal as D
from statistics import median
from pydantic import BaseModel,ConfigDict,Field
from fastapi import HTTPException
from typing import Literal
from copy import deepcopy

from app.services import fleet_week_data
from app.services.activity_metrics import recorded_stationary
from app.services.fleet_week_plan import TZ,DayTerms,WeekTerms,build_week,activity_samples
from app.services.soc_energy_planning import number,stamp
from app.services.soc_history import reading_reason
from app.services.activity_metrics import finite


class DayForecastInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    vehicle_id:str=Field(min_length=1,max_length=64)
    history_start:date
    history_end:date
    opening_soc:D|None=Field(default=None,ge=0,le=100,decimal_places=2)
    charger_kw:D=Field(default=D('2.2'),ge=D('.2'),le=150,decimal_places=2)
    reserve_pct:D=Field(default=D('15'),ge=5,le=50,decimal_places=2)
    charging_enabled:bool=True
    charge_during_breaks:bool=True
    style:Literal['history','smooth','mixed','harsh']='history'
    compare_archetypes:bool=False


def forecast_from_context(context,terms,now,opening_basis=None):
    from app.services.vehicle_archetypes import resolve,STYLE_FACTORS,LABELS
    context=deepcopy(context)
    behaviour=context.get('behaviour') or resolve({},context['vehicle'].get('code',''))
    selected=behaviour['style'] if terms.style=='history' else terms.style
    ratio=STYLE_FACTORS[selected]/STYLE_FACTORS[behaviour['style']]
    if terms.style!='history':
        context['inventory']['wh_per_km']=str(number(context['inventory']['wh_per_km'])*ratio)
        context['source']['style_override']=dict(style=selected,relative_energy_factor=str(ratio),evidence='user_entered')
    issued=now.astimezone(TZ).replace(second=0,microsecond=0);finish=issued+timedelta(hours=24)
    schedule=[]
    for index in range(3):
        day=issued.date()+timedelta(days=index)
        own=[number(r['km']) for r in context['history'] if date.fromisoformat(r['date']).weekday()==day.weekday()]
        pool=own if len(own)>=3 else [number(r['km']) for r in context['history']]
        usable=[km for km in pool if km is not None and km>=0]
        schedule.append(DayTerms(date=day,working=bool(usable and median(usable)>0)))
    inputs=WeekTerms(vehicle_id=terms.vehicle_id,start_date=issued.date(),history_start=terms.history_start,history_end=terms.history_end,
        opening_soc=terms.opening_soc,charger_kw=terms.charger_kw,reserve_pct=terms.reserve_pct,charging_enabled=terms.charging_enabled,days=schedule)
    start_minute=issued.hour*60+issued.minute
    plan=build_week(context,inputs,issued,start_minute=start_minute,day_count=2,history_variation=False,charging_breaks=terms.charge_during_breaks)
    capacity=number(plan['assumptions']['capacity_kwh']);series={};activities=[]
    for day in plan['days']:
        midnight=datetime.fromisoformat(day['date']).replace(tzinfo=TZ)
        left=max(0,int((issued-midnight).total_seconds()/60));right=min(1440,int((finish-midnight).total_seconds()/60))
        if right<left:continue
        marks={left,right}|{m for m in range(left,right+1) if m%15==0}|{m for e in day['activities'] for m in (e['start_minute'],e['end_minute']) if left<=m<=right}
        for p in activity_samples(day['activities'],number(day['opening_kwh']),capacity,midnight.date(),marks):
            series[p['time']]={**p,'soc':float(p['soc'])}
        for event in day['activities']:
            a=max(left,event['start_minute']);b=min(right,event['end_minute'])
            if b<=a:continue
            portion=D(b-a)/D(event['end_minute']-event['start_minute'])
            activities.append(dict(kind=event['kind'],start=(midnight+timedelta(minutes=a)).isoformat(),end=(midnight+timedelta(minutes=b)).isoformat(),
                used_kwh=str(number(event['used_kwh'])*portion),added_kwh=str(number(event['added_kwh'])*portion),wall_kwh=str(number(event['wall_kwh'])*portion),distance_km=str(number(event['distance_km'])*portion),evidence_status='estimated',note=event['note']))
    points=[series[k] for k in sorted(series)]
    break_policy=dict(enabled=terms.charging_enabled and terms.charge_during_breaks,meal_max_minutes=30,later_gap_max_minutes=20,target_soc=80,
        basis='Planned charging during work breaks, conditional on charger access; timings are planning assumptions, not observed future activity.')
    result=dict(version='day-soc-forecast-v3',issued_at=issued.isoformat(),target_at=finish.isoformat(),timezone='Asia/Kolkata',
        vehicle=context['vehicle'],points=points,activities=activities,reserve_pct=float(terms.reserve_pct),
        opening_basis=opening_basis or dict(type='planning_input' if terms.opening_soc is not None else 'dated_inventory',observed_at=context['inventory'].get('baseline_at')),
        source=context['source'],assumptions=plan['assumptions'],behaviour={**behaviour,'selected_style':selected,'selected_label':LABELS[selected],'relative_energy_factor':str(ratio)},charging_breaks=break_policy,minimum_soc=min(p['soc'] for p in points),closing_soc=points[-1]['soc'],
        reasons=list(dict.fromkeys(reason for day in plan['days'] for reason in day['reasons'])),
        method='Forward activity and battery forecast using the shared own-history work planner, bounded driving, powered-on waiting, parked standby, need-based charging and taper above 80%. Optional charging breaks use up to 30 meal-break minutes and up to 20 minutes of one later existing gap, with an 80% target; no charge is forced on a zero-work day or full battery. These are planning assumptions conditional on charger access, not recorded future visits. Source history is dated; no current observation, dispatch or payment is manufactured. Net energy already includes regen and charging losses are applied once. This is not a 24-hour ML accuracy claim.',decision_authorized=False)
    from app.services.forecast_activity import summarize,comparisons
    summarize(result,context['inventory'],terms.reserve_pct,issued)
    if terms.compare_archetypes:result['comparisons']=comparisons(result,capacity,selected,terms.reserve_pct)
    return result


def forecast(db,user,terms,now=None):
    now=now or datetime.now(timezone.utc)
    inputs=WeekTerms(vehicle_id=terms.vehicle_id,start_date=now.astimezone(TZ).date(),history_start=terms.history_start,history_end=terms.history_end)
    context=fleet_week_data.context(db,user,inputs)
    asset,_=fleet_week_data.linked(db,user,terms.vehicle_id)[0]
    source=recorded_stationary(asset,terms.history_start,terms.history_end,include_closing=True,include_distance=True) or {}
    from app.services.journey_forecast import prepare
    context=prepare(context,(asset.mapping or {}).get('dealer_profile') or {},asset.external_asset_id,source)
    if source.get('work_history'):
        context['history']=source['work_history']
        context['source']={**context['source'],'forecast_distance_basis':'Provider distance history',
            'partial_history_days':sum(bool(r.get('partial_coverage')) for r in context['history']),
            'work_days':len(context['history']),'distance_bases':list(dict.fromkeys(r.get('basis') for r in context['history']))}
    else:context['source']={**context['source'],'forecast_distance_basis':context['source'].get('forecast_distance_basis') or 'Existing work-ledger profile; provider distance coverage needs verification'}
    basis=dict(type='user_entered',observed_at=None)
    if terms.opening_soc is None:
        closes=[r for r in (source.get('closing_observations') or {}).values() if reading_reason(stamp(r.get('at')),finite(r.get('value')),r) is None]
        latest=max(closes,key=lambda r:stamp(r['at']),default=None)
        if latest:
            context['inventory']={**context['inventory'],'baseline_soc':str(latest['value']),'baseline_at':latest['at']}
            basis=dict(type='provider_recorded',observed_at=latest['at'])
        else:basis=dict(type='dated_inventory',observed_at=context['inventory'].get('baseline_at'))
    at=stamp(basis.get('observed_at'));basis['age_seconds']=max(0,int((now-at).total_seconds())) if at else None
    basis['needs_current_reading']=basis['type']!='user_entered' and (basis['age_seconds'] is None or basis['age_seconds']>900)
    try:return forecast_from_context(context,terms,now,basis)
    except ValueError as error:raise HTTPException(422,str(error)) from error
