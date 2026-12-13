"""Informational energy planning. Model forecasts never grant operational authority."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, ROUND_CEILING, ROUND_FLOOR
import math

D=Decimal

def number(value):
    try:
        out=D(str(value))
        return out if out.is_finite() else None
    except Exception:
        return None

def stamp(value):
    if not value:return None
    try:
        out=datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return out.replace(tzinfo=timezone.utc) if out.tzinfo is None else out.astimezone(timezone.utc)
    except ValueError:return None

def money(value):return str(value.quantize(D('.01'),rounding=ROUND_HALF_UP))

def calculate_plan(context, evidence, route_km, reserve_pct, now):
    route=number(route_km);reserve=number(reserve_pct)
    if route is None or reserve is None or not 0<=route<=500 or not 0<=reserve<=50:raise ValueError('Choose a valid route and reserve')
    route=route.quantize(D('.01'),rounding=ROUND_CEILING);reserve=reserve.quantize(D('.01'),rounding=ROUND_CEILING)
    result=dict(status='unavailable',source=None,mode=None,as_of=None,planning_soc=None,range_km=None,arrival_soc=None,decision_authorized=False,charge=dict(action='unavailable',command_sent=False,estimated_cost=None),fallback_used=True,reasons=[],context=context,route_km=money(route),reserve_pct=money(reserve),energy_margin_pct='15.00')
    capacity=number(context.get('capacity_kwh'));rate=number(context.get('wh_per_km'))
    if capacity is None or capacity<=0 or rate is None or rate<=0:
        result['reasons'].append('Battery capacity or consumption evidence needs verification');return result
    evidence=evidence if isinstance(evidence,dict) else {}
    forecasts=evidence.get('forecasts') or [];forecasts=forecasts if isinstance(forecasts,list) else [];f=forecasts[0] if forecasts and isinstance(forecasts[0],dict) else {};target=stamp(f.get('target_at'));issued=stamp(f.get('issued_at'));mode=f.get('mode') or evidence.get('mode');asof=target if mode=='archived_replay' and target and target<=now else now
    profile=evidence.get('profile') or {};profile=profile if isinstance(profile,dict) else {}
    eligible=bool(target and issued and (target-issued).total_seconds()==300 and issued<=now and ((mode=='archived_replay' and target<=now) or (mode=='live' and profile.get('live_verified') is True and 0<=(now-issued).total_seconds()<=300)))
    selected=None;source=None
    if f and not eligible:result['reasons'].append('SOC forecast is too old, future-dated or incompatible with this planning time')
    if eligible:
        for kind,identity in [('lead','soc_ensemble'),('shadow','soc_guarded')]:
            policy=f.get(kind) or {};policy=policy if isinstance(policy,dict) else {};value=number(policy.get('predicted_soc'))
            if policy.get('status')=='ok' and value is not None and 0<=value<=100:
                low=number(policy.get('interval_low'));selected=min(value,low) if low is not None and 0<=low<=100 else value;source=identity;asof=target
                result.update(forecast_id=f.get('forecast_id'),model_version=policy.get('model_version'),model_checksum=policy.get('checksum'),predicted_soc=money(value),interval_low=money(low) if low is not None else None)
                if selected<value:result['reasons'].append('Uses the lower empirical SOC interval; this is not a guaranteed safety bound')
                if kind=='shadow':result['reasons'].append('Primary SOC forecast unavailable; compatible guarded comparison used')
                break
    if selected is None:
        readings=[]
        measured=evidence.get('measurements') or []
        for row in measured if isinstance(measured,list) else []:
            if not isinstance(row,dict):continue
            event=stamp(row.get('event_time'));available=stamp(row.get('available_at'));value=number(row.get('soc'))
            if event and available and event<=available<=min(asof,now) and 0<=(asof-event).total_seconds()<=600 and value is not None and 0<=value<=100:readings.append((event,value))
        if readings:
            event,selected=max(readings);source='measured_bms';asof=event;result['reasons'].append('Model unavailable; using the latest BMS reading available at the planning time')
        else:
            value=number(context.get('baseline_soc'));baseline_at=stamp(context.get('baseline_at'))
            if value is not None and 0<=value<=100 and baseline_at and baseline_at<=now:
                selected=value;source=context.get('baseline_source') or 'seeded_inventory';asof=baseline_at;mode='estimated_scenario';result['reasons'].append('Model and timely BMS evidence unavailable; using the dated estimated battery inventory')
    if selected is None:
        result['reasons'].append('No trustworthy SOC or declared battery estimate is available');return result
    selected=selected.quantize(D('.01'),rounding=ROUND_FLOOR);rate=rate.quantize(D('.01'),rounding=ROUND_CEILING)
    planning_rate=rate*D('1.15');usable=max(D(0),selected-reserve)/100*capacity;required=route*planning_rate/1000;target_soc=reserve+required/capacity*100;target_ceiling=target_soc.quantize(D('.01'),rounding=ROUND_CEILING);need=max(D(0),min(D(95),target_ceiling)-selected)/100*capacity;wall=(need/D('.9')).quantize(D('.01'),rounding=ROUND_CEILING);arrival=max(D(0),selected-required/capacity*100)
    action='split_trip' if target_ceiling>95 else 'charge_before_trip' if selected<target_ceiling else 'enough_for_trip'
    result.update(status='available',source=source,mode=mode or 'measured',as_of=asof.isoformat(),planning_soc=money(selected),range_km=str((usable*1000/planning_rate).quantize(D('.01'),rounding=ROUND_FLOOR)),arrival_soc=money(arrival),fallback_used=source!='soc_ensemble',capacity_kwh=money(capacity),consumption_wh_per_km=money(rate),planning_wh_per_km=money(planning_rate),required_battery_kwh=money(required),charge=dict(action=action,target_soc=money(min(D(95),max(selected,target_ceiling))),wall_kwh=money(wall),battery_kwh=money(need),charging_efficiency='0.90',estimated_cost='0.00' if not need else None,command_sent=False))
    if action=='split_trip':result['reasons'].append('The route exceeds the selected battery and reserve budget; plan an intermediate charge or a shorter leg')
    result['formula']='Range = capacity × max(0, planning SOC − reserve) / 100 × 1000 / (consumption Wh/km × 1.15). Charging wall energy = battery energy needed / 0.90. Planning SOC and range round down; route distance, reserve, consumption and charging quantity round up to two decimals.'
    return result


def asset_plan(db, scope, asset_id, route_km=10, reserve_pct=15, end=None, now=None, compare_km=None):
    from app.services.finance_access import assert_finance_asset
    from app.config import get_settings
    from app.models.finance import FinanceRideEarnings
    from zoneinfo import ZoneInfo
    import httpx
    asset=assert_finance_asset(db,scope,asset_id);now=now or datetime.now(timezone.utc);settings=get_settings();evidence={};reason=None
    canonical_activity=(asset.mapping or {}).get('dealer_profile',{}).get('work_alignment',{}).get('version')=='dataset-activity-v2'
    if not canonical_activity and getattr(settings,'soc5_enabled',False) and getattr(settings,'soc5_service_url',None) and getattr(settings,'soc5_internal_key',None):
        try:
            with httpx.Client(timeout=httpx.Timeout(3,connect=1)) as client:
                response=client.get(settings.soc5_service_url.rstrip('/')+'/v1/vehicle',params=dict(tenant=scope.partner_id,vehicle=asset_id,comparison='true'),headers={'Authorization':'Bearer '+settings.soc5_internal_key})
                if response.status_code==200:
                    evidence=response.json()
                    if not isinstance(evidence,dict):evidence={};reason='Battery forecast evidence was incomplete; dated fallback evaluated'
                else:reason='Battery forecast unavailable; dated fallback evaluated'
        except (httpx.HTTPError,ValueError):reason='Battery forecast unavailable; dated fallback evaluated'
    else:reason='SOC forecasting is not configured; dated fallback evaluated'
    if evidence.get('status')=='unsupported':reason='This vehicle has no supported SOC model; using dated planning assumptions'
    forecasts=evidence.get('forecasts') or [];f=forecasts[0] if isinstance(forecasts,list) and forecasts and isinstance(forecasts[0],dict) else {};target=stamp(f.get('target_at'))
    if target and end and target.astimezone(ZoneInfo('Asia/Kolkata')).date().isoformat()>str(end):evidence={};target=None;reason='SOC forecast falls outside the selected period'
    cutoff=target if f.get('mode')=='archived_replay' and target and target<=now else now;first=(cutoff-timedelta(days=15)).date();last=cutoff.astimezone(ZoneInfo('Asia/Kolkata')).date()
    from app.services.finance_receipt_reads import summary_receipts
    rows=summary_receipts(db,db.query(FinanceRideEarnings).filter(FinanceRideEarnings.partner_id==scope.partner_id,FinanceRideEarnings.asset_id==asset_id,FinanceRideEarnings.source=='dealer-demo-v1',FinanceRideEarnings.created_at<=now.replace(tzinfo=None))).order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()).limit(10001).all()
    if len(rows)>10000:raise ValueError('Narrow the planning period')
    heads={}
    for row in rows:heads.setdefault(row.ride_id,row)
    days=[]
    for row in heads.values():
        raw=row.raw_payload or {};detail=raw.get('breakdown') or {};day=detail.get('date')
        if row.status=='completed' and row.evidence_level=='demo_scenario' and day and (not end or day<=str(end)):days.append(detail)
    days.sort(key=lambda d:d['date']);previous=[d for d in days if str(first)<=d['date']<str(last)];qualified=[d for d in previous if number(d.get('totals',{}).get('km')) is not None and number(d.get('battery_ledger',{}).get('net_consumed_kwh')) is not None];km=sum((number(d['totals']['km']) for d in qualified),D(0));energy=sum((number(d['battery_ledger']['net_consumed_kwh']) for d in qualified),D(0));latest=days[-1] if days else {};ledger=latest.get('battery_ledger') or {};profile=(asset.mapping or {}).get('dealer_profile') or {};capacity=number(ledger.get('usable_kwh') or (profile.get('scenario') or {}).get('usable_kwh'));stock=number(ledger.get('closing_kwh'))
    context=dict(capacity_kwh=str(capacity) if capacity else None,wh_per_km=str(energy*1000/km) if km>0 and energy>0 else None,consumption_source='Estimated work ledger; battery capacity and consumption are declared planning assumptions',consumption_start=previous[0]['date'] if previous else None,consumption_end=previous[-1]['date'] if previous else None,baseline_soc=str(stock/capacity*100) if stock is not None and capacity else None,baseline_at=latest.get('date','')+'T18:29:00+00:00' if latest else None,baseline_source='seeded_inventory')
    if canonical_activity:
        from app.services.activity_ledger_views import inventory_context
        context=inventory_context(days,profile);evidence={};reason='Uses the selected activity revision and dated estimated battery inventory; provider and model observations remain separate.'
    result=calculate_plan(context,evidence,route_km,reserve_pct,now)
    result['comparison_routes']=[{k:v for k,v in calculate_plan(context,evidence,km,reserve_pct,now).items() if k in {'route_km','arrival_soc','source','status'}} for km in (compare_km or [])]
    if reason:result['reasons'].append(reason)
    result.update(asset_id=asset_id,partner_id=scope.partner_id,vehicle_label=profile.get('customer') or asset.external_asset_id)
    # Apply the unchanged published tariff only to a matching illustrated station; no bill or payment is invented.
    if result['status']=='available' and number(result['charge']['wall_kwh'])>0:
        charges=[c for day in days for c in day.get('charging',[]) if c.get('costing')]
        if charges:
            cost=charges[-1]['costing'];ref=cost.get('reference_estimate') or {};unit=number(ref.get('unit_price'))
            if unit is not None and unit>=0:
                amount=number(result['charge']['wall_kwh'])*unit;result['charge'].update(estimated_cost=money(amount),unit_price=money(unit),price_source=ref.get('source_url'),price_checked_on=ref.get('source_checked_on'),price_basis='Retained rate is a planning assumption; geographic eligibility and a station visit are unconfirmed' if canonical_activity else 'Illustrative budget using the latest applicable seeded charging tariff; check the actual station and time before purchase',station=(cost.get('location') or {}).get('station_name'))
    return result


def route_plan_from_basis(base, route_km, reserve_pct, now, soc_start=None):
    """Reuse the selected SOC evidence with another road distance, without re-querying or re-margining it."""
    context=dict(base.get('context') or {})
    context.update(baseline_soc=base.get('planning_soc'),baseline_at=base.get('as_of'),baseline_source=base.get('source'))
    if soc_start is not None:
        context.update(baseline_soc=soc_start,baseline_at=now.isoformat(),baseline_source='user_entered')
    result=calculate_plan(context,{},route_km,reserve_pct,now)
    if soc_start is None and result['status']=='available':
        result.update({key:base[key] for key in ('source','mode','fallback_used','forecast_id','model_version','model_checksum','predicted_soc','interval_low') if key in base})
        result['reasons']=list(base.get('reasons') or [])
    elif soc_start is not None:
        result['reasons']=['Uses the user-entered starting SOC, not a verified fresh BMS reading.']
    return result
