"""An hourly view of the unchanged work ledger, separate from retained provider SOC."""
from collections import defaultdict
from datetime import datetime,timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from app.services.soc_energy_planning import number,stamp

D=Decimal
TZ=ZoneInfo('Asia/Kolkata')

def rounded(value):
    return float(value.quantize(D('.000001'))) if value is not None else None

def hourly_battery(day,provider_points):
    start=datetime.fromisoformat(day['date']).replace(tzinfo=TZ);finish=start+timedelta(days=1)
    ledger=day.get('battery_ledger') or {};capacity=number(ledger.get('usable_kwh'));opening=number(ledger.get('opening_kwh'));closing=number(ledger.get('closing_kwh'))
    issues=[];events=[]
    if capacity is None or capacity<=0 or opening is None or closing is None:issues.append('Opening stock, closing stock or usable capacity needs verification')
    for kind,rows in [('used',day.get('trips',[])),('added',day.get('charges',[]))]:
        for row in rows:
            begin=stamp(row.get('started_at'));end=stamp(row.get('ended_at'))
            if kind=='added':
                try:
                    begin=datetime.fromisoformat(day['date']+'T'+str(row['time'])).replace(tzinfo=TZ)
                    duration=number(row.get('duration_minutes'))
                    end=begin+timedelta(seconds=float(duration*60)) if duration is not None else None
                except (KeyError,ValueError,TypeError):begin=end=None
            before=number(row.get('starting_battery_kwh'));after=number(row.get('ending_battery_kwh'))
            if begin is None or end is None or not start<=begin<end<=finish or before is None or after is None:
                issues.append('A work or charging interval has missing or out-of-day timing/energy');continue
            amount=before-after if kind=='used' else after-before
            events.append((begin,end,amount,kind))
    def portion(event,left,right):
        begin,end,amount,_=event
        seconds=max(0,(min(end,right)-max(begin,left)).total_seconds())
        return amount*D(str(seconds))/D(str((end-begin).total_seconds()))
    def balance(at):
        return opening+sum((portion(e,start,at)*(1 if e[3]=='added' else -1) for e in events),D(0)) if opening is not None else None
    difference=balance(finish)-closing if opening is not None and closing is not None else None
    if difference is not None and abs(difference)>D('.00001'):issues.append('Timed activity does not reconcile with the daily closing inventory')
    if capacity is not None and opening is not None:
        checkpoints={start,finish}|{t for e in events for t in e[:2]}
        if any(balance(t)<D('-.00001') or balance(t)>capacity+D('.00001') for t in checkpoints):issues.append('Timed activity exceeds the usable battery inventory')
    # Provider traces are already screened by the shared OEM projection. Retain conflicts as gaps.
    grouped=defaultdict(list)
    for point in provider_points:
        instant=stamp(point.get('time'));value=number(point.get('value'))
        if instant and start<=instant<finish:grouped[instant].append(value if value is not None and 0<=value<=100 else None)
    recorded=[];conflicts=0
    for instant,values in sorted(grouped.items()):
        if len(set(values))!=1:conflicts+=1;continue
        if values[0] is not None:recorded.append(dict(time=int(instant.timestamp()*1000),observed_at=instant.isoformat(),recorded_soc=rounded(values[0]),evidence_status='provider_recorded'))
    hours=[]
    for index in range(25):
        at=start+timedelta(hours=index);left=at-timedelta(hours=1)
        used=sum((portion(e,left,at) for e in events if e[3]=='used'),D(0)) if index else None
        added=sum((portion(e,left,at) for e in events if e[3]=='added'),D(0)) if index else None
        valid=not issues
        hours.append(dict(time=int(at.timestamp()*1000),at=at.isoformat(),hour='24:00' if index==24 else f'{index:02d}:00',estimated_soc=rounded(balance(at)/capacity*100) if valid else None,change_pp=rounded((added-used)/capacity*100) if valid and index else None,used_kwh=rounded(used) if valid else None,added_kwh=rounded(added) if valid else None,recorded_samples=sum(left.timestamp()*1000<=p['time']<at.timestamp()*1000 for p in recorded) if index else 0))
    return dict(date=day['date'],timezone='Asia/Kolkata',status='needs_verification' if issues else 'estimated',hours=hours,recorded=recorded,conflicting_sample_times=conflicts,closing_difference_kwh=rounded(difference),issues=list(dict.fromkeys(issues)),method='Estimated battery change is allocated uniformly within each existing timed work/charging interval. Net trip energy already includes regen; battery energy added already excludes charging losses. Neither is deducted twice. No activity is added between intervals. Provider dots retain the original timestamps of the stored screened trace; the trace is reduced and does not contain every raw reading. No interpolation is applied to provider gaps.')

def vehicle_provider_soc(db,user,vehicle_id,report_date):
    from fastapi import HTTPException
    from app.models import Vehicle
    from app.models.finance import FinanceAsset,FinancePartner
    from app.services.finance_access import FinanceScope
    from app.services.oem_analytics import portfolio_history
    query=db.query(FinanceAsset).join(Vehicle,FinanceAsset.operational_vehicle_id==Vehicle.id).join(FinancePartner,FinanceAsset.partner_id==FinancePartner.id).filter(Vehicle.id==vehicle_id,Vehicle.deleted_at.is_(None),FinancePartner.is_active.is_(True),FinanceAsset.source=='dealer-demo-history',FinanceAsset.data_tag=='finance')
    if user.role=='fleet_operator':query=query.filter(Vehicle.fleet_id==user.fleet_id)
    if user.role not in {'fleet_operator','trickee_admin'}:raise HTTPException(403,'Fleet access required')
    assets=query.limit(2).all()
    if len(assets)!=1:raise HTTPException(404,'Vehicle battery history is outside this fleet or needs verification')
    asset=assets[0]
    history=portfolio_history(db,FinanceScope(user.id,asset.partner_id),report_date,report_date,asset_id=asset.id,allowed_asset_ids=[asset.id],include_series=True,point_limit=96)
    return history['assets'][0].get('series',{}).get('soc',[]) if history['assets'] else []
