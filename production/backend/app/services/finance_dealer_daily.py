"""Receipt-level demonstration economics; Decimal totals with cash/profit separation."""
from decimal import Decimal, ROUND_CEILING
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models.finance import FinanceRideEarnings, FinanceAsset, FinancePartner
from app.services.finance_demo import DEALER_DEMO_PARTNER

D=Decimal

def cash(value):
    return str(value.quantize(D('.01'))) if value is not None else None


def demo_workday(account,day,km):
    """Declared receipts only; each cost is allocated once in operating net."""
    weights=[D('.16'),D('.22'),D('.19'),D('.25'),D('.18')]
    trips=[];allocated=D(0)
    for i,weight in enumerate(weights):
        distance=(km*weight).quantize(D('.01')) if i<4 else km-allocated
        allocated+=distance;gross=distance*22;fees=distance*3;payout=gross-fees
        energy=distance*3;other=distance*2
        trips.append(dict(reference=f'DEMO-{account}-{day}-T{i+1}',time=f'{8+i*2:02}:00',route=['Depot to market','Market deliveries','Station pickup','Industrial route','Return deliveries'][i],km=str(distance),gross=cash(gross),fees=cash(fees),payout=cash(payout),consumed_energy_kwh=str(distance*D('.075')),energy_cost=cash(energy),other_cost=cash(other),operating_net=cash(payout-energy-other),payment_status='Received',source='Declared demo trip receipt'))
    purchased=km*D('.075')+1;first=(purchased*D('.6')).quantize(D('.001'));second=purchased-first
    charging=[dict(reference=f'DEMO-{account}-{day}-C{i+1}',after_trip=2 if i==0 else 4,time='11:15' if i==0 else '15:15',duration_minutes=25 if i==0 else 20,kwh=str(energy),tariff='40.00',cost=cash(energy*40),source='Declared demo charging receipt') for i,energy in enumerate([first,second])]
    other_total=km*2
    expenses=[dict(reference=f'DEMO-{account}-{day}-E1',category='Parking',cost='30.00'),dict(reference=f'DEMO-{account}-{day}-E2',category='Tolls',cost='20.00'),dict(reference=f'DEMO-{account}-{day}-E3',category='Other work expenses',cost=cash(other_total-50))]
    payout=km*19;consumption=km*3;charging_cash=sum((D(r['cost']) for r in charging),D(0))
    return dict(version='dealer-receipts-v2',provenance='declared_scenario',date=str(day),trips=trips,charging=charging,expenses=expenses,totals=dict(trip_count=len(trips),km=str(km),gross=cash(km*22),fees=cash(km*3),payout=cash(payout),consumed_energy_cost=cash(consumption),charging_cash=cash(charging_cash),other_cost=cash(other_total),operating_net=cash(payout-consumption-other_total),work_cash_surplus=cash(payout-charging_cash-other_total)),allocation='Trip energy and other work costs are allocated by distance. Charging purchases are deducted only in the cash view; consumed energy is deducted only in operating net.')


def daily_details(db,scope,asset_id,local_date,cutoff=None):
    from app.services.finance_dealer import overview
    cutoff=cutoff or datetime.now(timezone.utc)
    asset=db.get(FinanceAsset,asset_id)
    if not asset or asset.partner_id!=scope.partner_id:raise HTTPException(404,'Account not found')
    if scope.partner_id!=DEALER_DEMO_PARTNER:raise HTTPException(404,'Open the recorded earnings ledger for this account')
    partner=db.get(FinancePartner,scope.partner_id);tz=ZoneInfo(partner.timezone)
    begin=datetime.combine(local_date,time.min,tz).astimezone(timezone.utc).replace(tzinfo=None)
    end=datetime.combine(local_date+timedelta(days=1),time.min,tz).astimezone(timezone.utc).replace(tzinfo=None)
    rows=db.query(FinanceRideEarnings).filter(FinanceRideEarnings.partner_id==scope.partner_id,FinanceRideEarnings.asset_id==asset_id,FinanceRideEarnings.source=='dealer-demo-v1',FinanceRideEarnings.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None)).order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()).limit(3001).all()
    if len(rows)>3000:raise HTTPException(422,'Choose a smaller earnings history')
    seen=set();selected=[]
    for row in rows:
        if row.ride_id in seen:continue
        seen.add(row.ride_id)
        if row.status=='completed' and row.currency=='INR' and begin<=row.completed_at<end and row.completed_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None):selected.append(row)
    if len(selected)!=1 or not selected[0].raw_payload.get('breakdown'):raise HTTPException(404,'Trip and expense receipts are not available for this day')
    data=selected[0].raw_payload['breakdown'];account=overview(db,scope,asset_id=asset_id,cutoff=cutoff)['accounts'][0]
    totals=data['totals'];net=D(totals['operating_net']);km=D(totals['km']);rate=net/km if km>0 else None
    balance=D(account['balance']) if account['balance'] is not None else None
    remaining=max(0,(date.fromisoformat(account['due_date'])-cutoff.astimezone(tz).date()).days) if account['due_date'] else 0
    declared_goal=D(asset.mapping['dealer_profile']['scenario'].get('daily_goal','1500'))
    emi_target=balance/max(1,remaining) if balance is not None else None
    goal=max(declared_goal,emi_target) if emi_target is not None else None
    gap=max(D(0),goal-net) if goal is not None else None
    extra=gap/rate if gap is not None and rate is not None and rate>0 else None
    trips=int((gap/(net/len(data['trips']))).quantize(D('1'),rounding=ROUND_CEILING)) if gap is not None and net>0 and data['trips'] else None
    capacity=D(asset.mapping['dealer_profile']['scenario'].get('daily_capacity_km','130'))
    feasible=extra is not None and km+extra<=capacity
    outlook='unknown' if gap is None else 'goal_met' if gap==0 else 'more_work' if feasible else 'review_plan'
    return dict(**data,asset_id=asset_id,customer=account['customer'],account_ref=account['account_ref'],currency='INR',as_of=cutoff.isoformat(),earnings_source=selected[0].source_reference,goal=dict(declared_goal=cash(declared_goal),emi_daily_target=cash(emi_target),target=cash(goal),remaining_emi=cash(balance),due_date=account['due_date'],remaining_days=remaining,gap=cash(gap),extra_km=float(extra.quantize(D('.1'))) if extra is not None else None,extra_trips=trips,daily_capacity_km=float(capacity),state=outlook,emi_cash_status='Not confirmed: settled closing cash and allocation are not recorded',basis='Current EMI balance divided by remaining days, compared with the declared daily contribution goal; the larger amount is the target. Completed-day earnings are not proof of funds still available.'))


def daily_csv(data):
    import csv,io
    from app.services.oem_reports import csv_cell
    out=io.StringIO();writer=csv.writer(out)
    writer.writerow(['date','account','section','reference','metric','quantity','unit','amount','currency','source','as_of'])
    def row(section,reference,metric,quantity='',unit='',amount='',source='Declared demo receipt'):
        writer.writerow([csv_cell(v) for v in [data['date'],data['account_ref'],section,reference,metric,quantity,unit,amount,data['currency'],source,data['as_of']]])
    for trip in data['trips']:
        row('trip',trip['reference'],'Work distance',trip['km'],'km')
        for field in ['gross','fees','payout','energy_cost','other_cost','operating_net']:row('trip',trip['reference'],field.replace('_',' '),amount=trip[field])
    for charge in data['charging']:row('charging',charge['reference'],f"After trip {charge['after_trip']}",charge['kwh'],'kWh',charge['cost'],charge['source'])
    for expense in data['expenses']:row('expense',expense['reference'],expense['category'],amount=expense['cost'])
    for field,value in data['totals'].items():
        if field not in ['trip_count','km']:row('day total','',field.replace('_',' '),amount=value)
    for field in ['target','remaining_emi','gap']:row('current goal','',field.replace('_',' '),amount=data['goal'][field],source=data['goal']['basis'])
    row('calculation','','Cash / operating basis',source=data['allocation'])
    return out.getvalue()
