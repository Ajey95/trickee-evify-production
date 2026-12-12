from datetime import timedelta
from decimal import Decimal as D

from app.services.finance_forecast import emi_outlook,money
from test_finance_forecast import TODAY,account,bill,terms,workdays


def values(result):return {r['key']:r['value'] for r in result['cash_explanation']['rows']}


def test_thirteen_rows_reconcile_with_shared_forecast_without_deducting_consumed_energy():
    days=workdays()
    for day in days:day['summary']['consumed_energy_cost']='99999'
    result=emi_outlook(account(bill('settled','2026-12-08','500','500'),bill('old','2026-12-09','100'),bill('next','2026-12-14')),days,TODAY,terms(),detailed=True)
    v=values(result);assert len(v)==13
    assert [v[k] for k in ['daily_payout','charging_purchases','other_work_expenses','daily_cash_contribution']]==['1000.00','100.00','100.00','800.00']
    assert v['emi_allocation']=='400.00' and v['eligible_workdays']==1 and v['workday_contribution']=='400.00'
    assert v['earmarked_funds']=='100.00' and v['earlier_obligations']=='100.00'
    assert v['available_funds']==result['funds_base']=='350.00'
    assert v['remaining_target']==result['target_amount']=='1000.00' and v['shortfall_surplus']=='-650.00'
    assert [p['ref'] for p in result['cash_explanation']['prior_payments']]==['old']
    assert result['cash_explanation']['late_charges']['value'] is None


def test_varying_weekday_medians_and_rounding_reconcile_to_exact_date_allocations():
    days=workdays(28)
    for i,day in enumerate(days):
        day['summary'].update(payout=str(D('800')+D('17.17')*i),charging_cash=str(D('50')+D('10.13')*(i%4)),other_cost='10.01')
    a=account(bill('prior','2026-12-09','250','50'),bill('next',str(TODAY+timedelta(days=12)),'2000','200'))
    plan=terms(allocation_pct='33.33',settlement_delay_days=2)
    result=emi_outlook(a,days,TODAY,plan,detailed=True);e=result['cash_explanation'];v=values(result)
    assert len({d['allocated'] for d in e['workdays']})>1
    assert sum((D(d['allocated']) for d in e['workdays']),D(0))==D(result['projected_allocation'])
    assert money(sum((D(d['net']) for d in e['workdays']),D(0))/len(e['workdays']))==v['daily_cash_contribution']
    assert v['remaining_target']=='1800.00' and v['earlier_obligations']=='200.00'
    assert D(v['available_funds'])==D(v['earmarked_funds'])+D(v['workday_contribution'])-D(v['earlier_obligations'])-D(v['other_commitments'])
    assert D(v['shortfall_surplus'])==D(result['funds_base'])-D(result['target_amount'])
    assert all(d['settlement_date']<result['due_date'] for d in e['workdays'])
    assert any(d['basis']=='Weekday median' for d in e['workdays'])
    compact=emi_outlook(a,days,TODAY,plan)
    for key in ['funds_base','gap','projected_allocation','target_amount','earlier_instalments']:assert result[key]==compact[key]


def test_missing_inputs_remain_unavailable_but_known_zero_is_preserved():
    a=account(bill('next','2026-12-14'))
    missing=emi_outlook(a,[],TODAY,terms(reserved_funds=None),detailed=True);v=values(missing)
    assert v['daily_payout'] is v['available_funds'] is v['earmarked_funds'] is v['workday_contribution'] is None
    assert v['earlier_obligations']=='0.00' and v['remaining_target']=='1000.00'
    days=workdays()
    for day in days:day['summary'].update(payout='0',charging_cash='0',other_cost='0',km='0',trip_count=0)
    known=values(emi_outlook(a,days,TODAY,terms(),detailed=True))
    assert known['daily_cash_contribution']=='0.00' and known['workday_contribution']=='0.00'


def test_provenance_is_taken_from_request_fields_and_payment_source():
    a=account(bill('next','2026-12-14'));a.update(demo=True,vehicle_ref='SOURCE-VEHICLE',account_ref='ACCOUNT')
    r=emi_outlook(a,workdays(),TODAY,terms(),detailed=True,entered_fields={'reserved_funds','allocation_pct'})
    rows={r['key']:r for r in r['cash_explanation']['rows']}
    assert rows['earmarked_funds']['provenance']=='User-entered'
    assert rows['emi_allocation']['percentage_provenance']=='User-entered'
    assert rows['other_commitments']['provenance']=='Estimated'
    assert r['cash_explanation']['payment_provenance']=='Estimated'
    assert r['cash_explanation']['vehicle']=='SOURCE-VEHICLE'


def test_no_target_or_missing_work_history_does_not_manufacture_a_funding_total():
    result=emi_outlook(account(),workdays(),TODAY,terms(),detailed=True)
    assert values(result)['remaining_target'] is None and values(result)['available_funds'] is None
    partial=workdays()
    for day in partial:day['alignment']={'version':'recorded-distance-v3','complete_day':False}
    result=emi_outlook(account(bill('old','2026-12-09','100'),bill('next','2026-12-14')),partial,TODAY,terms(),detailed=True)
    assert result['state']=='needs_data' and values(result)['daily_payout'] is None
    assert values(result)['earlier_obligations']=='100.00'


def test_target_change_moves_only_earlier_unpaid_reservations_and_surplus_is_signed():
    from copy import deepcopy
    a=account(bill('old','2026-12-09','100'),bill('december','2026-12-14','1000'),bill('january','2027-01-05','1500'))
    before=deepcopy(a['payments'])
    january=emi_outlook(a,workdays(),TODAY,terms(),detailed=True)
    december=emi_outlook(a,workdays(),TODAY,terms(target_ref='december'),detailed=True)
    assert january['target_ref']=='january' and values(january)['earlier_obligations']=='1100.00'
    assert december['target_ref']=='december' and values(december)['earlier_obligations']=='100.00'
    assert values(december)['remaining_target']=='1000.00' and a['payments']==before
    funded=emi_outlook(a,workdays(),TODAY,terms(target_ref='december',reserved_funds='5000'),detailed=True)
    assert funded['gap']=='0.00' and D(values(funded)['shortfall_surplus'])>0
    assert funded['cash_explanation']['rows'][-1]['position']=='surplus'
