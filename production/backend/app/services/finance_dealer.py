"""Dealer-facing projections over company-held records; no private driver data."""
from calendar import monthrange
from datetime import datetime,date,timedelta,timezone
from decimal import Decimal,ROUND_HALF_UP
from collections import defaultdict
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models.finance import FinanceAsset,FinancePartner,FinanceRideEarnings,FinanceIngestBatch
from app.services.finance_emi import attention
from app.services.finance_demo import DEALER_DEMO_PARTNER

ZERO=Decimal(0)
def decimal(value):
    return Decimal(str(value)) if value is not None else None
def money(value):
    return str(value.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) if value is not None else None


def scenario(profile,days,balance,remaining_days,planning_date=None):
    """Explicit demonstration assumptions, never an inferred borrower risk score."""
    if not profile or not days:return None
    distance=sum((decimal(r['km']) for r in days),ZERO)
    payout=sum((decimal(r['payout']) for r in days),ZERO)
    complete=bool(days) and all(r.get('cost') is not None for r in days)
    costs=sum((decimal(r['cost']) for r in days),ZERO) if complete else None
    net=payout-costs if costs is not None else None
    contribution=net/distance if net is not None and distance>0 else None
    required=balance/contribution if balance is not None and contribution is not None and contribution>0 else None
    recent=days[-7:]
    daily=sum((decimal(r['km']) for r in recent),ZERO)/len(recent) if recent else None
    capacity=daily*max(0,remaining_days) if daily is not None else None
    funding='unknown' if required is None or capacity is None else 'covered' if required<=capacity*Decimal('.8') else 'tight' if required<=capacity else 'shortfall'
    capacity_kwh=decimal(profile.get('usable_kwh'));soc=decimal(profile.get('soc'));reserve=decimal(profile.get('reserve'))
    routes=[]
    if capacity_kwh and soc is not None and reserve is not None:
        for route in profile.get('routes',[]):
            rate=decimal(route['wh_per_km']);km=decimal(route['km'])
            usable=capacity_kwh*max(ZERO,soc-reserve)*10
            routes.append(dict(name=route['name'],km=float(km),wh_per_km=float(rate),range_km=float((usable/rate).quantize(Decimal('.1'))) if rate>0 else None,arrival_soc=float((soc-km*rate/(capacity_kwh*10)).quantize(Decimal('.1'))),minutes=route['minutes']))
    energy_complete=all(r.get('energy_kwh') is not None for r in days)
    energy=sum((decimal(r['energy_kwh']) for r in days),ZERO) if energy_complete else None
    fuel=distance*decimal(profile['fuel_kg_per_km'])
    grid=energy*decimal(profile['grid_kg_per_kwh']) if energy is not None else None
    cumulative_payout=ZERO;cumulative_net=ZERO;cumulative_carbon=ZERO;daily_chart=[]
    for row in days:
        cumulative_payout+=decimal(row['payout'])
        if row.get('cost') is not None:cumulative_net+=decimal(row['payout'])-decimal(row['cost'])
        interval_carbon=decimal(row['km'])*decimal(profile['fuel_kg_per_km'])-decimal(row['energy_kwh'])*decimal(profile['grid_kg_per_kwh']) if row.get('energy_kwh') is not None else None
        cumulative_carbon=cumulative_carbon+interval_carbon if cumulative_carbon is not None and interval_carbon is not None else None
        daily_chart.append(dict(label=row['date'],payout=money(cumulative_payout),net=money(cumulative_net) if complete else None,km=float(decimal(row['km'])),avoided_kg=float(cumulative_carbon.quantize(Decimal('.01'))) if cumulative_carbon is not None else None))
    projection=[]
    if complete and daily is not None and contribution is not None:
        last_day=planning_date or date.fromisoformat(days[-1]['date'])
        projection=[dict(label=str(last_day),projected_net=money(cumulative_net))]
        for offset in range(1,min(31,max(0,remaining_days))+1):
            projection.append(dict(label=str(last_day+timedelta(days=offset)),projected_net=money(cumulative_net+daily*contribution*offset)))
    sensitivities=[]
    for label,factor in [('Downside',Decimal('.8')),('Base',Decimal(1)),('Upside',Decimal('1.2'))]:
        rate=contribution*factor if contribution is not None else None
        sensitivities.append(dict(label=label,contribution=money(rate),required_km=float((balance/rate).quantize(Decimal('.1'))) if balance is not None and rate is not None and rate>0 else None,capacity_km=float(capacity) if capacity is not None else None))
    return dict(distance_km=float(distance),payout=money(payout),costs=money(costs),net=money(net),net_per_km=money(contribution),required_km=float(required.quantize(Decimal('1'),rounding=ROUND_HALF_UP)) if required is not None else None,capacity_km=float(capacity) if capacity is not None else None,funding=funding,remaining_days=max(0,remaining_days),routes=routes,usable_kwh=float(capacity_kwh) if capacity_kwh else None,soc=float(soc) if soc is not None else None,reserve=float(reserve) if reserve is not None else None,
        charts=dict(daily=daily_chart,projection=projection,scenarios=sensitivities),weekly=[dict(label=f"Week {i//7+1}",km=sum(float(r['km']) for r in days[i:i+7]),net=sum(float(r['payout'])-float(r['cost']) for r in days[i:i+7]) if all(r.get('cost') is not None for r in days[i:i+7]) else None) for i in range(0,len(days),7)],
        carbon=dict(fuel_kg=float(fuel.quantize(Decimal('.01'))),grid_kg=float(grid.quantize(Decimal('.01'))) if grid is not None else None,avoided_kg=float((fuel-grid).quantize(Decimal('.01'))) if grid is not None else None,energy_kwh=float(energy) if energy is not None else None,fuel_factor=profile['fuel_kg_per_km'],grid_factor=profile['grid_kg_per_kwh'],status='Awaiting verification'),
        insurance=profile.get('insurance'),maintenance=profile.get('maintenance'),rewards=profile.get('rewards'),sharing=profile.get('sharing','not_shared'),method=dict(contribution='Recorded payout minus work costs, divided by recorded work kilometres',work='Remaining instalment balance divided by operating contribution per kilometre',range='Usable battery energy above reserve divided by the selected route consumption',carbon='Fuel comparator emissions minus electricity emissions',basis='Declared demonstration inputs'))


def overview(db,scope,*,asset_id=None,oem=None,currency='INR',cutoff=None,emi_terms=None,renewal_terms=None,forecast_detail=False,work_start=None,work_end=None):
    partner=db.get(FinancePartner,scope.partner_id)
    from app.services.activity_reporting import reporting_cutoff
    cutoff=reporting_cutoff(db,scope.partner_id,cutoff)
    today=cutoff.astimezone(ZoneInfo(partner.timezone)).date()
    month=today.replace(day=1);last=today.replace(day=monthrange(today.year,today.month)[1])
    work_first=work_start or month;work_last=min(work_end or today,today)
    if work_first>work_last or (work_last-work_first).days>365:raise HTTPException(422,'Choose a completed work period of at most366days')
    records=attention(db,scope.partner_id,cutoff=cutoff)
    assets=db.query(FinanceAsset).filter_by(partner_id=scope.partner_id,data_tag='finance').order_by(FinanceAsset.external_asset_id).limit(501).all()
    if len(assets)>500:raise HTTPException(422,'Choose a smaller portfolio')
    assets=[a for a in assets if (not asset_id or a.id==asset_id) and (not oem or a.mapping.get('oem_profile',{}).get('oem')==oem)]
    if asset_id and not assets:raise HTTPException(404,'Account not found')
    allowed={a.id for a in assets}
    rows=[r for r in records['records'] if r['asset_id'] in allowed and r['currency']==currency]
    # Select revisions as known at the snapshot, then apply business-date/status filters.
    # A later cancellation or currency correction must not resurrect an older payment.
    known=db.query(FinanceRideEarnings.id,FinanceRideEarnings.asset_id,FinanceRideEarnings.source,FinanceRideEarnings.ride_id,FinanceRideEarnings.completed_at).filter(FinanceRideEarnings.partner_id==scope.partner_id,FinanceRideEarnings.asset_id.in_(allowed),FinanceRideEarnings.source=='dealer-demo-v1',FinanceRideEarnings.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None)).order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()).limit(30001).all() if allowed and scope.partner_id==DEALER_DEMO_PARTNER else []
    if len(known)>30000:raise HTTPException(422,'Choose a smaller earnings portfolio')
    history_first=min(work_first-timedelta(days=14),month,today-timedelta(days=28))
    start=datetime.combine(history_first,datetime.min.time(),tzinfo=ZoneInfo(partner.timezone)).astimezone(timezone.utc).replace(tzinfo=None)
    latest=set();ids=[]
    for row in known:
        key=(row.asset_id,row.source,row.ride_id)
        if key in latest:continue
        latest.add(key)
        if start<=row.completed_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None):ids.append(row.id)
    # Read full receipts only after revision selection; moved/cancelled records cannot resurrect older facts.
    from app.services.finance_receipt_cache import receipt_rows
    earnings=receipt_rows(db,db.query(FinanceRideEarnings).filter(FinanceRideEarnings.id.in_(ids)).order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()),include_charging=False) if ids else []
    seen=set();days_by_asset=defaultdict(list);forecast_days=defaultdict(list)
    for e in earnings:
        key=(e.asset_id,e.source,e.ride_id)
        if key in seen:continue
        seen.add(key)
        local_day=e.completed_at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date()
        if e.currency!=currency or e.status!='completed' or not history_first<=local_day<=today or e.completed_at>cutoff.astimezone(timezone.utc).replace(tzinfo=None):continue
        if scope.partner_id==DEALER_DEMO_PARTNER and e.source=='dealer-demo-v1':
            workday=dict(date=local_day.isoformat(),km=e.raw_payload['work_km'],payout=str(e.payout),cost=e.raw_payload.get('work_cost'),energy_kwh=e.raw_payload.get('energy_kwh'),detail_available=bool(e.raw_payload.get('breakdown')),summary=e.raw_payload.get('breakdown',{}).get('totals'),alignment=e.raw_payload.get('alignment'))
            detail=e.raw_payload.get('breakdown') or {};sample=e.raw_payload.get('_planning_trip') or next(iter(detail.get('trips') or []),{})
            workday.update(battery_ledger=detail.get('battery_ledger'),activity_revision=detail.get('activity_revision'),source_period=detail.get('source_period'),planning_speed_kmh=str(decimal(sample['km'])/decimal(sample['moving_minutes'])*60) if sample.get('moving_minutes') and decimal(sample['moving_minutes'])>0 else None)
            forecast_days[e.asset_id].append(workday)
            if work_first<=local_day<=work_last:days_by_asset[e.asset_id].append(workday)
    statement=db.get(FinanceIngestBatch,records['revision']) if records['revision'] else None
    examples=statement.summary.get('demo_repayment_examples',{}) if statement else {}
    accounts=[];collected=ZERO;collected_accounts=set();expected=ZERO;overdue=ZERO;due_today=ZERO;due_soon=ZERO
    trend=defaultdict(lambda:dict(expected=ZERO,received=ZERO));ageing={'1–7 days':0,'8–30 days':0,'31+ days':0}
    for a in assets:
        bills=[r for r in rows if r['asset_id']==a.id]
        current=[r for r in bills if month<=date.fromisoformat(r['due_date'])<=last]
        active=[r for r in bills if r['kind'] in {'overdue','due_today','verification','due_soon'}]
        order={'overdue':0,'due_today':1,'verification':2,'due_soon':3}
        active.sort(key=lambda r:(order[r['kind']],r['due_date']))
        chosen=active[0] if active else (current[-1] if current else (bills[-1] if bills else None))
        balance=sum((decimal(r['outstanding']) for r in active if r['outstanding'] is not None),ZERO) if active and all(r['outstanding'] is not None for r in active) else None if active else decimal(chosen['outstanding']) if chosen and chosen['outstanding'] is not None else None
        for r in current:
            value=decimal(r['scheduled_amount']);expected+=value;trend[r['due_date']]['expected']+=value
        for r in bills:
            posted=(examples[a.id]['payment_dates'] if a.id in examples else a.mapping.get('dealer_profile',{}).get('payment_dates') or {}).get(r['instalment_ref']) if scope.partner_id==DEALER_DEMO_PARTNER else None
            if posted and month<=date.fromisoformat(posted)<=min(today,last) and r['verification']=='reconciled' and r['confirmed_paid'] is not None:
                paid=decimal(r['confirmed_paid']);collected+=paid;trend[posted]['received']+=paid
                if paid>ZERO:collected_accounts.add(a.id)
        for r in active:
            value=decimal(r['outstanding'])
            if value is not None:
                if r['kind']=='overdue':overdue+=value
                elif r['kind']=='due_today':due_today+=value
                elif r['kind']=='due_soon':due_soon+=value
        if chosen and chosen['kind']=='overdue':
            days=chosen['days_past_due'] or 0;ageing['1–7 days' if days<=7 else '8–30 days' if days<=30 else '31+ days']+=1
        demo=scope.partner_id==DEALER_DEMO_PARTNER and bool(records['revision']) and a.mapping.get('dealer_profile',{}).get('provenance')=='declared_scenario'
        profile=a.mapping.get('dealer_profile',{}) if demo else {}
        scenario_data=scenario(profile.get('scenario'),sorted(days_by_asset[a.id],key=lambda r:r['date']),balance,(date.fromisoformat(chosen['due_date'])-today).days if chosen else 0,planning_date=today) if demo else None
        accounts.append(dict(asset_id=a.id,has_history=bool(a.mapping.get('oem_history',{}).get('projection_version')),vehicle=a.label or a.external_asset_id,vehicle_ref=a.external_asset_id,oem=a.mapping.get('oem_profile',{}).get('oem','unmapped'),model=a.mapping.get('oem_profile',{}).get('variant'),customer=profile.get('customer'),account_ref=profile.get('account_ref') or (chosen['account_ref'] if chosen else None),owner=chosen['owner'] if chosen else None,status=chosen['kind'] if chosen else 'unknown',due_date=chosen['due_date'] if chosen else None,follow_up_date=chosen['follow_up_date'] if chosen else None,balance=money(balance),instalment_balance=chosen['outstanding'] if chosen else None,overdue_balance=money(sum((decimal(r['outstanding']) for r in bills if r['kind']=='overdue' and r['outstanding'] is not None),ZERO)) if bills else None,scheduled=chosen['scheduled_amount'] if chosen else None,paid=chosen['confirmed_paid'] if chosen else None,source_as_of=chosen['source_as_of'] if chosen else None,source_ref=chosen.get('source_ref') if chosen else None,steps=chosen['steps'] if chosen else [],suggestion=chosen['suggestion'] if chosen else None,days_past_due=chosen['days_past_due'] if chosen else None,currency=currency,payments=[{k:r.get(k) for k in ('instalment_ref','due_date','scheduled_amount','confirmed_paid','outstanding','verification','receipt_ref','kind','source_as_of','omitted_from_statement')} for r in bills],work=scenario_data,days=days_by_asset[a.id],demo=demo))
        if demo and a.id in examples:
            accounts[-1]['repayment_scenario']={k:v for k,v in examples[a.id].items() if k!='payment_dates'}
    from app.services.finance_dealer_charts import cash_scenario
    from app.services.finance_insurance_estimate import demo_insurance
    from app.services.finance_forecast import default_emi_terms,emi_outlook,renewal_outlook,RenewalForecastTerms
    by_id={a.id:a for a in assets}
    profiles={a.id:{**a.mapping.get('dealer_profile',{})} for a in assets}
    from app.services.finance_demo_alignment import alignment_at
    for asset_id,profile in profiles.items():
        aligned=alignment_at(db,scope.partner_id,asset_id,profile.get('work_alignment'),cutoff)
        if aligned:profile['work_alignment']=aligned
        else:profile.pop('work_alignment',None)
    for account in accounts:
        account['loan_estimate']=by_id[account['asset_id']].mapping.get('dealer_profile',{}).get('loan_estimate') if account['demo'] and currency=='INR' else None
        account['insurance_estimate']=demo_insurance(profiles[account['asset_id']],account['loan_estimate'],today=today) if account['demo'] else None
        account['driving_score']=(account['insurance_estimate'] or {}).get('driving_score')
        account['emi_outlook']=None
        aligned_days=[d for d in account['days'] if d.get('alignment')]
        if aligned_days:
            account['alignment']=dict(version=aligned_days[0]['alignment']['version'],observed_days=sum(bool(d['alignment']['observed_available']) for d in aligned_days),start=str(work_first),end=str(work_last),observed_km=money(sum((decimal(d['alignment']['observed_km']) for d in aligned_days),ZERO)),estimated_km=money(sum((decimal(d['alignment']['estimated_km']) for d in aligned_days),ZERO)),total_km=money(sum((decimal(d['km']) for d in aligned_days),ZERO)),dataset_as_of=aligned_days[0]['alignment'].get('dataset_as_of'),rates=profiles[account['asset_id']].get('work_alignment',{}).get('rates'))
            selected_alignment=profiles[account['asset_id']].get('work_alignment') or {}
            account['alignment'].update(activity_revision=selected_alignment.get('manifest'),reporting_at=selected_alignment.get('recorded_at'),source_period=selected_alignment.get('source_period'))
        if account['demo']:
            account['evidence']=dict(identity='synthetic_demo',repayments='synthetic_demo',earnings='synthetic_demo',driving_score='synthetic_demo',insurance='synthetic_demo',vehicle_history='provider_history' if by_id[account['asset_id']].mapping.get('oem_history') else 'not_supplied',driver_attribution='unverified',earnings_through=max((r['date'] for r in forecast_days[account['asset_id']]),default=None),history_as_of=by_id[account['asset_id']].mapping.get('oem_history',{}).get('as_of'))
        if account.get('alignment'):account['evidence']['earnings']='dataset_anchored_demo_estimates'
        if account.get('work') and (account.get('alignment') or {}).get('version')=='dataset-activity-v2':
            from app.services.activity_ledger_views import work_energy_outlook
            planning_days=[d for d in forecast_days[account['asset_id']] if d['date']<=str(work_last)]
            account['work'].update(work_energy_outlook(planning_days,profiles[account['asset_id']],cutoff))
        if account['demo'] and currency=='INR':
            profile=profiles[account['asset_id']]
            foreign=[r for r in records['records'] if r['asset_id']==account['asset_id'] and r['currency']!=currency]
            account['emi_outlook']=emi_outlook(account,forecast_days[account['asset_id']],today,emi_terms or default_emi_terms(account,profile,today),detailed=forecast_detail,foreign_obligations=foreign,entered_fields=emi_terms.model_fields_set if emi_terms else ())
            if account['insurance_estimate']:
                account['insurance_estimate']['renewal_outlook']=renewal_outlook(account['insurance_estimate'],forecast_days[account['asset_id']],today,renewal_terms or RenewalForecastTerms())
        if account['work'] and account['insurance_estimate']:
            account['work']['insurance']=account['insurance_estimate']
            account['work']['rewards']={**account['work']['rewards'],'status':account['insurance_estimate']['programme']['status'],'benefit':account['insurance_estimate']['programme']['benefit']}
        if account['demo'] and account['work']:
            assumptions=profiles[account['asset_id']].get('work_alignment',{}).get('cash_scenario') or profiles[account['asset_id']]['scenario'].get('cash_scenario')
            obligations=[r for r in records['records'] if r['asset_id']==account['asset_id']]
            account['work']['cash_scenario']=cash_scenario(forecast_days[account['asset_id']],obligations,today,assumptions,horizon=31,currency=currency)
    accounts.sort(key=lambda a:({'overdue':0,'due_today':1,'verification':2,'due_soon':3}.get(a['status'],4),a['due_date'] or '9999',a['vehicle_ref']))
    running_expected=ZERO;running_received=ZERO;daily=[]
    for offset in range((last-month).days+1):
        day=month+timedelta(days=offset);values=trend[day.isoformat()];running_expected+=values['expected'];running_received+=values['received']
        daily.append(dict(date=day.isoformat(),expected=money(running_expected),received=money(running_received) if day<=today and scope.partner_id==DEALER_DEMO_PARTNER else None))
    summary_counts={kind:len({r['asset_id'] for r in rows if r['kind']==kind}) for kind in ('overdue','due_today','verification','due_soon','no_balance')}
    summary_counts['collected']=len(collected_accounts) if rows and scope.partner_id==DEALER_DEMO_PARTNER else None
    counts={kind:sum(a['status']==kind for a in accounts) for kind in ('overdue','due_today','verification','due_soon','no_balance')}
    return dict(work_window=dict(start=str(work_first),end=str(work_last)),alignment_version=next((a['alignment']['version'] for a in accounts if a.get('alignment')),None),summary_counts=summary_counts,partner_id=scope.partner_id,demo=scope.partner_id==DEALER_DEMO_PARTNER,as_of=cutoff.isoformat(),month=month.isoformat(),currency=currency,has_statement=bool(rows),statement_revision=records['revision'],source_as_of=records['source_as_of'],accounts=accounts,counts=counts,total_accounts=len(accounts),summary=dict(overdue=money(overdue) if rows else None,due_today=money(due_today) if rows else None,due_soon=money(due_soon) if rows else None,collected=money(collected) if rows and scope.partner_id==DEALER_DEMO_PARTNER else None,expected=money(expected) if rows else None),daily=daily,ageing=[dict(label=k,count=v) for k,v in ageing.items()])
