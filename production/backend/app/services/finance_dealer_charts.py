"""Declared company cash scenarios; never a driver wallet or settled-bank claim."""
from datetime import date,timedelta
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP

D=Decimal


def cash(value):
    return str(value.quantize(D('.01'),rounding=ROUND_HALF_UP)) if value is not None else None


def cash_scenario(days,payments,planning_date,assumptions,*,horizon=14,currency='INR'):
    if not assumptions or not 1<=horizon<=31:return None
    if assumptions.get('declared_on')!=str(planning_date) or assumptions.get('currency')!=currency:return None
    recent=sorted((r for r in days if r['date']<str(planning_date)),key=lambda r:r['date'])[-7:]
    if not recent or any(not all((r.get('summary') or {}).get(k) is not None for k in ('payout','charging_cash','other_cost')) for r in recent):return None
    try:
        opening=D(str(assumptions['opening_cash']));delay=int(assumptions['settlement_delay_days'])
        daily={key:sum((D(str(r['summary'][key])) for r in recent),D(0))/len(recent) for key in ('payout','charging_cash','other_cost')}
        if not opening.is_finite() or opening<0 or not 0<=delay<=7 or any(not v.is_finite() or v<0 for v in daily.values()):return None
    except (KeyError,ValueError,TypeError,InvalidOperation):return None
    # Round the displayed daily assumptions before applying them to each day.
    daily={key:D(cash(value)) for key,value in daily.items()}
    receipts={};obligations={};emi={};unknown=set() if payments else {planning_date}
    def add(target,when,value):target[when]=target.get(when,D(0))+value
    for row in days:
        when=date.fromisoformat(row['date'])+timedelta(days=delay)
        if row['date']<str(planning_date) and when>=planning_date and (row.get('summary') or {}).get('payout') is not None:
            add(receipts,when,D(str(row['summary']['payout'])))
    for offset in range(horizon):
        add(receipts,planning_date+timedelta(days=offset+delay),daily['payout'])
    for payment in payments:
        when=max(planning_date,date.fromisoformat(payment['due_date']))
        if payment.get('outstanding') is None or (payment.get('currency',currency)!=currency and D(str(payment['outstanding']))>0):unknown.add(when)
        elif payment.get('currency',currency)!=currency:continue
        else:add(emi,when,max(D(0),D(str(payment['outstanding']))))
    details=[]
    for obligation in assumptions.get('prior_obligations',[]):
        if obligation.get('currency')!=currency:return None
        value=D(str(obligation['amount']))
        if not value.is_finite() or value<0:return None
        when=max(planning_date,date.fromisoformat(obligation['date']))
        add(obligations,when,value)
        details.append(dict(date=str(when),amount=cash(value),label=obligation['label']))
    balance=opening;rows=[]
    for offset in range(horizon):
        when=planning_date+timedelta(days=offset);before=balance
        due=None if when in unknown else emi.get(when,D(0))
        earned=receipts.get(when,D(0));prior=obligations.get(when,D(0))
        balance=None if balance is None or due is None else balance+earned-daily['charging_cash']-daily['other_cost']-prior-due
        rows.append(dict(date=str(when),opening=cash(before),receipts=cash(earned),charging_purchases=cash(daily['charging_cash']),other_work_cost=cash(daily['other_cost']),prior_obligations=cash(prior),emi_due=cash(due),closing=cash(balance)))
    minimum=min((D(r['closing']) for r in rows if r['closing'] is not None),default=None)
    incomplete=any(r['closing'] is None for r in rows)
    return dict(basis='declared_demo_scenario',currency=currency,state='needs_review' if incomplete else 'shortfall' if minimum is not None and minimum<0 else 'covered',opening_cash=cash(opening),settlement_delay_days=delay,daily_payout=cash(daily['payout']),daily_charging_purchases=cash(daily['charging_cash']),daily_other_cost=cash(daily['other_cost']),minimum_balance=cash(minimum),rows=rows,prior_obligations=details,method='Opening cash + receipts on their settlement dates − charging purchases − other work expenses − prior company obligations − remaining EMI due. Work repeats the recent seven recorded-day average each calendar day; no household budget, consumption-cost deduction or bank verification is included.',source_note='Declared demonstration opening cash and settlement assumptions; projected receipts and purchases are estimates. A negative balance is a funding gap, not available credit. Missing or foreign-currency EMI keeps closing cash unknown until the obligations can be reconciled. Opening cash is valid only on its declared date and currency.')


def cash_csv(scenario):
    import csv,io
    from app.services.oem_reports import csv_cell
    out=io.StringIO();writer=csv.writer(out)
    fields=['date','opening','receipts','charging_purchases','other_work_cost','prior_obligations','emi_due','closing']
    writer.writerow(fields+['currency','basis','settlement_delay_days','calculation'])
    for row in scenario['rows']:
        writer.writerow([csv_cell(value) for value in [*[row.get(key) if row.get(key) is not None else 'Needs review' for key in fields],scenario['currency'],scenario['basis'],scenario['settlement_delay_days'],scenario['method']]])
    return out.getvalue()
