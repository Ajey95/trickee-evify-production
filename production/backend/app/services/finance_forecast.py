"""Due-date funding scenarios and conditional renewal illustrations; no credit decisions."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Annotated

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.services.driving_score import rate_components
from app.services.finance_insurance_estimate import InsuranceTerms, quote

D=Decimal
VERSION='finance-outlook-v1'
Money=Annotated[D,Field(ge=0,le=10_000_000,max_digits=12,decimal_places=2)]
Weekdays=Annotated[list[Annotated[int,Field(ge=0,le=6,strict=True)]],Field(min_length=1,max_length=7)]


class EmiForecastTerms(BaseModel):
    model_config=ConfigDict(extra='forbid')
    target_ref: str|None=Field(default=None,max_length=80)
    reserved_funds: Money|None=None
    allocation_pct: D=Field(default=D(35),ge=0,le=100,decimal_places=2)
    settlement_delay_days: int=Field(default=1,ge=0,le=7,strict=True)
    work_weekdays: Weekdays=Field(default_factory=lambda:list(range(6)))
    days_off: list[date]=Field(default_factory=list,max_length=62)
    other_commitments: Money=D(0)
    daily_capacity_km: D=Field(default=D(130),gt=0,le=500,decimal_places=2)

    @field_validator('work_weekdays')
    @classmethod
    def unique_days(cls,days):return sorted(set(days))


class RenewalForecastTerms(BaseModel):
    model_config=ConfigDict(extra='forbid')
    policy: InsuranceTerms|None=None
    depreciation_pct: D=Field(default=D(10),ge=0,le=50,decimal_places=2)
    event_change_pct: D=Field(default=D(25),ge=0,le=80,decimal_places=2)
    work_weekdays: Weekdays=Field(default_factory=lambda:list(range(6)))
    days_off: list[date]=Field(default_factory=list,max_length=62)


def money(value):
    return str(value.quantize(D('.01'),rounding=ROUND_HALF_UP)) if value is not None else None


def quantile(values,fraction):
    values=sorted(values)
    position=D(len(values)-1)*fraction
    low=int(position);high=min(low+1,len(values)-1)
    return values[low]+(values[high]-values[low])*(position-low)


def work_baseline(days,today):
    samples=[];seen=set()
    for row in sorted(days,key=lambda r:r['date'],reverse=True):
        when=date.fromisoformat(row['date'])
        if when in seen or not today-timedelta(days=28)<=when<today:continue
        if (row.get('alignment') or {}).get('version')=='recorded-distance-v3' and not row['alignment'].get('complete_day'):continue
        seen.add(when);totals=row.get('summary') or {}
        try:
            payout,charging,other,km,trips=(D(str(totals[k])) for k in ('payout','charging_cash','other_cost','km','trip_count'))
            if any(not v.is_finite() or v<0 for v in (payout,charging,other,km,trips)) or trips<0 or trips!=trips.to_integral_value() or (trips==0 and (km>0 or payout>0)):continue
        except (KeyError,ValueError,ArithmeticError):continue
        samples.append(dict(date=when,net=payout-charging-other,payout=payout,charging=charging,other=other,km=km,trips=trips,alignment=row.get('alignment')))
    samples.sort(key=lambda r:r['date'])
    groups=defaultdict(list)
    for row in samples:groups[row['date'].weekday()].append(row['net'])
    complete=len(samples)>=7 and bool(samples) and (today-samples[-1]['date']).days<=7
    return samples,groups,complete


def default_emi_terms(account,profile,today):
    index=int((profile.get('account_ref') or 'TF-1001').split('-')[-1])-1001
    service=(profile.get('scenario') or {}).get('maintenance') or {}
    service_day=date.fromisoformat(service['next_date']) if service.get('next_date') else None
    return EmiForecastTerms(reserved_funds=str(500+(index%5)*500),allocation_pct=str(20+(index%4)*10),
        settlement_delay_days=index%3,days_off=[service_day] if service_day and service_day>=today else [],other_commitments='250')


def emi_outlook(account,days,today,terms,*,detailed=False,foreign_obligations=(),entered_fields=()):
    samples,groups,qualified=work_baseline(days,today)
    projected_workdays=[]
    def finish(result):
        if detailed:
            from app.services.finance_emi_explanation import explain_cash
            result['cash_explanation']=explain_cash(result,account,projected_workdays,entered_fields)
        return result
    options=[p for p in account['payments'] if today<=date.fromisoformat(p['due_date'])<=today+timedelta(days=62) and D(p['scheduled_amount'])>0 and (p['verification']!='reconciled' or p['confirmed_paid'] is None or D(p['confirmed_paid'])<D(p['scheduled_amount']))]
    options.sort(key=lambda p:(p['due_date'],p['instalment_ref']))
    next_month=today.replace(day=1)+timedelta(days=32);next_month=next_month.replace(day=1)
    target=next((p for p in options if p['instalment_ref']==terms.target_ref),None) if terms.target_ref else next((p for p in options if date.fromisoformat(p['due_date'])>=next_month),options[0] if options else None)
    if terms.target_ref and not target:raise HTTPException(422,'Select an upcoming instalment from this account')
    reasons=[]
    result=dict(version=VERSION,as_of=str(today),currency=account['currency'],provenance='declared_scenario',baseline_provenance='declared_scenario',baseline_source='Estimated workdays; provider observations remain separate',verified_repayment_capacity=False,state='needs_data',
                assumptions=terms.model_dump(mode='json'),options=[dict(ref=p['instalment_ref'],due_date=p['due_date'],scheduled=p['scheduled_amount']) for p in options],
                due_date=target['due_date'] if target else None,target_ref=target['instalment_ref'] if target else None,target_amount=None,
                funds_low=None,funds_base=None,funds_high=None,gap=None,extra_trips=None,extra_km=None,suggestion='',rows=[],
                observations=len(samples),lookback_start=str(today-timedelta(days=28)),last_observation=str(samples[-1]['date']) if samples else None,
                source_as_of=account.get('source_as_of'),source_ref=account.get('source_ref'),reasons=reasons,
                method='Observed net contribution = payout − charging purchases − other work expenses. Allocate the selected percentage when the payout settles, strictly before the EMI due date. EMI funding position = reserve + projected allocations − earlier instalments − other commitments. A negative position means earlier obligations are not yet covered.',
                limitations='Estimated earnings and trips with assumed reserves; these are not verified driver income. Indicative planning scenarios, not payment probability or verified bank funds. Low/base/high use observed 25th/50th/75th percentiles; they are not confidence intervals. Working capital and work availability are assumed. No household budget is inferred; no loan or purchase-time insurance is deducted twice.')
    if account.get('alignment'):
        result['baseline_source']='Dataset-anchored activity plus explicit gap estimates; trip boundaries, fares and work costs remain estimates'
        result['limitations']='Qualified vehicle distance anchors the activity. Missing distance, trip partitions, fares, operating conditions, driving events and locations remain explicit estimates. '+result['limitations']
    if not target:reasons.append('No upcoming repayment schedule is recorded');return finish(result)
    due=date.fromisoformat(target['due_date'])
    if any(date.fromisoformat(p['due_date'])<=due and (p.get('confirmed_paid') is None or p.get('verification')!='reconciled' or D(p['confirmed_paid'])<D(p['scheduled_amount'])) for p in foreign_obligations):
        reasons.append('Other-currency obligations require reconciliation and an agreed conversion; no exchange rate is assumed')
    result['assumptions']['target_ref']=target['instalment_ref']
    unpaid=lambda p:max(D(0),D(p['scheduled_amount'])-(D(p['confirmed_paid']) if p['verification']=='reconciled' and p['confirmed_paid'] is not None else D(0)))
    amount_due=unpaid(target);result['target_amount']=money(amount_due)
    prior=[p for p in account['payments'] if date.fromisoformat(p['due_date'])<due and unpaid(p)>0]
    unresolved=[p for p in prior+[target] if p.get('omitted_from_statement') or p['verification']!='reconciled' or p['confirmed_paid'] is None or (p['confirmed_paid'] is not None and D(p['confirmed_paid'])>D(p['scheduled_amount']))]
    if unresolved:reasons.append('Earlier or selected payments need reconciliation; their full unconfirmed balance is conservatively reserved in this illustration')
    if terms.reserved_funds is None:reasons.append('Funds already set aside for EMI have not been provided')
    if not qualified:reasons.append('At least 7 complete observation days and a work record within the last 7 days are required')
    if account.get('source_as_of') and (today-date.fromisoformat(account['source_as_of'][:10])).days>7:reasons.append('Repayment statement is more than 7 days old')
    earlier=sum((unpaid(p) for p in prior),D(0))
    result.update(earlier_instalments=money(earlier),prior_payments=[dict(ref=p['instalment_ref'],due_date=p['due_date'],reserved_amount=money(unpaid(p)),verification=p['verification']) for p in prior])
    if not samples:return finish(result)
    median=lambda key:quantile([r[key] for r in samples],D('.5'))
    average=lambda key:sum((r[key] for r in samples),D(0))/len(samples)
    daily_km=median('km');daily_trips=median('trips')
    if daily_trips<=0:reasons.append('The typical workday has no paid trips; no additional-trip target is inferred')
    if daily_km>terms.daily_capacity_km:reasons.append('The observed work distance exceeds the declared daily capacity; review the plan')
    balance=None if terms.reserved_funds is None else terms.reserved_funds-earlier-terms.other_commitments
    cumulative=[D(0),D(0),D(0)];events=defaultdict(lambda:[D(0),D(0),D(0)])
    off=set(terms.days_off);planned=settling=0
    for offset in range((due-today).days):
        workday=today+timedelta(days=offset)
        if workday.weekday() not in terms.work_weekdays or workday in off:continue
        planned+=1;settled=workday+timedelta(days=terms.settlement_delay_days)
        if settled>=due:continue
        settling+=1
        values=groups[workday.weekday()] if len(groups[workday.weekday()])>=3 else [r['net'] for r in samples]
        allocations=[D(money(quantile(values,q)*terms.allocation_pct/100)) for q in (D('.25'),D('.5'),D('.75'))]
        for i,allocation in enumerate(allocations):events[settled][i]+=allocation
        if detailed:
            pool=[r for r in samples if r['date'].weekday()==workday.weekday()] if len(groups[workday.weekday()])>=3 else samples
            ordered=sorted(pool,key=lambda r:(r['net'],r['date']));mid=(len(ordered)-1)//2
            central=ordered[mid:mid+1] if len(ordered)%2 else ordered[mid:mid+2]
            components={k:sum((r[k] for r in central),D(0))/len(central) for k in ('payout','charging','other','net')}
            projected_workdays.append(dict(date=str(workday),settlement_date=str(settled),eligible=True,**{k:str(v) for k,v in components.items()},
                allocated=money(allocations[1]),source_dates=[str(r['date']) for r in central],
                basis='Weekday median' if len(groups[workday.weekday()])>=3 else 'Pooled median',provenance='Estimated'))
    for offset in range((due-today).days+1):
        when=today+timedelta(days=offset)
        for i in range(3):cumulative[i]+=events[when][i]
        if detailed:result['rows'].append(dict(date=str(when),low=money(balance+cumulative[0]),base=money(balance+cumulative[1]),high=money(balance+cumulative[2]),target=money(amount_due),contribution=money(cumulative[1])) if balance is not None else dict(date=str(when),low=None,base=None,high=None,target=money(amount_due),contribution=money(cumulative[1])))
    funds=[balance+c if balance is not None else None for c in cumulative]
    gap=max(D(0),amount_due-funds[1]) if funds[1] is not None else None
    state='needs_data' if reasons else 'projected_gap' if funds[1]<amount_due else 'tight' if funds[0]<amount_due else 'on_track'
    trip_contribution=median('net')/daily_trips*terms.allocation_pct/100 if daily_trips>0 else D(0)
    extra=int((gap/trip_contribution).to_integral_value(rounding=ROUND_CEILING)) if gap is not None and trip_contribution>0 and not reasons else None
    extra_km=D(extra)*daily_km/daily_trips if extra is not None else None
    trip_km=daily_km/daily_trips if daily_trips>0 else D(0)
    extra_capacity=int((max(D(0),terms.daily_capacity_km-daily_km)/trip_km).to_integral_value(rounding=ROUND_FLOOR))*settling if trip_km>0 else 0
    feasible=extra is not None and extra<=extra_capacity and settling>0
    suggestion='Confirm work availability and vehicle clearance before using this plan.'
    if state=='projected_gap':suggestion=(f'About {extra} additional similar trips could close this modelled gap, within the declared distance limit, if work is available and the vehicle is cleared.' if feasible else 'The gap cannot be closed within the declared work capacity under this baseline; review the payment plan with the account owner.')
    elif state=='tight':suggestion='The base case reaches the target but the lower scenario does not; review the buffer and settlement timing.'
    elif state=='on_track':suggestion='The illustrated allocation reaches the EMI target even in the lower scenario; actual availability still needs confirmation.'
    result.update(state=state,funds_low=money(funds[0]),funds_base=money(funds[1]),funds_high=money(funds[2]),gap=money(gap),extra_trips=extra if feasible else None,extra_km=money(extra_km) if feasible else None,suggestion=suggestion,
                  planned_workdays=planned,settling_workdays=settling,
                  projected_allocation=money(cumulative[1]),daily_payout=money(average('payout')),daily_charging=money(average('charging')),daily_other=money(average('other')),daily_net=money(D(money(average('payout')))-D(money(average('charging')))-D(money(average('other')))),daily_trips=float(daily_trips),daily_km=float(daily_km),allocated_per_trip=money(trip_contribution),baseline=[dict(date=str(r['date']),payout=money(r['payout']),charging=money(r['charging']),other=money(r['other']),net=money(r['net']),km=float(r['km']),trips=int(r['trips']),alignment=r.get('alignment')) for r in samples] if detailed else [])
    return finish(result)


def renewal_outlook(insurance,days,today,terms):
    samples,_,qualified=work_baseline(days,today)
    current=insurance['driving_score']
    policy=terms.policy or InsuranceTerms.model_validate(insurance['terms'])
    future_policy=policy.model_copy(update={'insured_value':D(money(policy.insured_value*(1-terms.depreciation_pct/100)))})
    current_quote=quote(policy,current,qualifying_trips=insurance['qualifying_trips'],distinct_days=insurance['distinct_days'])
    result=dict(version=VERSION,provenance='declared_scenario',baseline_provenance='declared_scenario',baseline_source='Estimated trip activity with assumed driving-event rates',insurer_approved=False,state='needs_data',as_of=str(today),renewal_on=current_quote['renewal_on'],
                assumptions=terms.model_dump(mode='json'),current_score=current.get('value'),current_annual=current_quote['annual_premium'],scenarios=[],curve=[],
                method='Project 30 days of the declared work calendar using the observed median trips per workday and current moving minutes per trip. Hold event rates, lower them or raise them by the chosen percentage. Apply the same score formula and demonstration own-damage rule to the assumed renewal insured value.',
                limitations='Estimated trip exposure and assumed driving-event rates. Conditional renewal illustration, not a measured multi-week driving trend, accident forecast or insurer offer. Future work, events and programme eligibility are assumptions. No-claim discount, rates and other cover amounts stay at the entered values; insured-value depreciation is an editable assumption, not a statutory tariff.')
    if not qualified or current.get('value') is None or not current.get('moving_seconds') or current.get('eligible_trips',0)<=0:
        result['reason']='Qualified driving exposure and at least 7 complete recent workdays are required';return result
    trip_rate=quantile([r['trips'] for r in samples],D('.5'))
    minutes=D(str(current['moving_seconds']))/60/D(current['eligible_trips'])
    hours=D(str(current['moving_seconds']))/3600
    brake_rate=D(current['braking_events'])/hours;accel_rate=D(current['acceleration_events'])/hours
    off=set(terms.days_off)
    calendar=[today+timedelta(days=i) for i in range(30) if (today+timedelta(days=i)).weekday() in terms.work_weekdays and today+timedelta(days=i) not in off]
    if len(calendar)<3:
        result['reason']='At least 3 planned workdays are needed to illustrate the programme conditions';return result
    for day in (0,7,14,21,30):
        point=dict(date=str(today+timedelta(days=day)))
        for key,label,direction in [('steady','Current pattern',0),('improved','Smoother driving',-1),('worse','More abrupt events',1)]:
            future_days=[d for d in calendar if d<today+timedelta(days=day)]
            trips=int(trip_rate*len(future_days));moving=D(trips)*minutes*60
            factor=1+D(direction)*terms.event_change_pct/100*D(day)/30
            if day==0:projected=current
            else:
                b=float(D(money(brake_rate*moving/3600*factor)))
                a=float(D(money(accel_rate*moving/3600*factor)))
                # Score the assumed rates directly: rounding expected event counts must not flip a tier.
                calculated=rate_components(brake_rate*factor,accel_rate*factor) if moving>=3600 and trips else dict(value=None,style='Not scored',components=[])
                for component,events in zip(calculated['components'],(b,a)):component['events']=events
                projected={**current,**calculated,'moving_seconds':float(moving),'eligible_trips':trips,'braking_events':b,'acceleration_events':a,'provenance':'declared_forecast','state':'illustration','reason':'Assumed event rates and work exposure; not observed trips.'}
            point[key]=projected['value']
            if day==30:
                estimate=quote(future_policy,projected,qualifying_trips=trips,distinct_days=len(future_days))
                result['scenarios'].append(dict(key=key,label=label,score=projected['value'],style=projected['style'],trips=trips,moving_minutes=float(moving/60),braking_events=b,acceleration_events=a,days=len(future_days),discount_pct=estimate['score_discount_pct'],annual=estimate['annual_premium'],saving_vs_no_driving=estimate['annual_saving'],own_damage=estimate['own_damage_after_driving'],tax=estimate['tax'],reason=estimate['reason'],calculation=estimate))
        result['curve'].append(point)
    steady,improved,worse=result['scenarios']
    result.update(state='illustration',reason='Future eligibility is conditional on the assumed trips and verified exposure actually occurring.',
                  insured_value_now=str(policy.insured_value),insured_value_at_renewal=str(future_policy.insured_value),base_own_damage=money(future_policy.insured_value*future_policy.own_damage_rate/100),
                  improvement_saving=money(D(steady['annual'])-D(improved['annual'])),future_workdays=len(calendar),daily_trips=float(trip_rate),moving_minutes_per_trip=money(minutes),
                  renewal_on=quote(policy,current,qualifying_trips=insurance['qualifying_trips'],distinct_days=insurance['distinct_days'])['renewal_on'])
    return result
