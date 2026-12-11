from datetime import date
from decimal import Decimal
from app.services.finance_dealer_charts import cash_scenario


def days():
    return [dict(date='2026-12-09',km='50',summary=dict(payout='1000',charging_cash='100',other_cost='50',consumed_energy_cost='80'))]


def test_cash_uses_purchase_cost_once_and_receipts_only_after_settlement():
    result=cash_scenario(days(),[dict(due_date='2026-12-10',outstanding='1500',currency='INR')],date(2026,12,10),dict(declared_on='2026-12-10',currency='INR',opening_cash='500',settlement_delay_days=2,prior_obligations=[]),horizon=3)
    first,second,third=result['rows']
    assert first['receipts']=='0.00' and first['emi_due']=='1500.00'
    assert first['closing']=='-1150.00'
    assert second['receipts']=='1000.00' and second['closing']=='-300.00'
    assert third['receipts']=='1000.00' and third['closing']=='550.00'
    assert result['minimum_balance']=='-1150.00' and result['state']=='shortfall'
    assert result['basis']=='declared_demo_scenario'


def test_overdue_and_prior_obligations_are_deducted_once_without_currency_conversion():
    payments=[dict(due_date='2026-12-08',outstanding='100',currency='INR'),dict(due_date='2026-12-12',outstanding='0',currency='USD')]
    assumptions=dict(declared_on='2026-12-10',currency='INR',opening_cash='1000',settlement_delay_days=0,prior_obligations=[dict(date='2026-12-11',amount='75',currency='INR',label='Supplies')])
    result=cash_scenario(days(),payments,date(2026,12,10),assumptions,horizon=3)
    assert [r['emi_due'] for r in result['rows']]==['100.00','0.00','0.00']
    assert [r['prior_obligations'] for r in result['rows']]==['0.00','75.00','0.00']
    assert result['rows'][-1]['closing']=='3375.00'


def test_unknown_emi_propagates_unknown_cash_instead_of_zero_and_future_work_is_ignored():
    rows=days()+[dict(date='2026-12-20',km='99',summary=dict(payout='99999',charging_cash='0',other_cost='0'))]
    result=cash_scenario(rows,[dict(due_date='2026-12-11',outstanding=None,currency='INR')],date(2026,12,10),dict(declared_on='2026-12-10',currency='INR',opening_cash='0',settlement_delay_days=0,prior_obligations=[]),horizon=3)
    assert result['state']=='needs_review' and result['rows'][0]['closing']=='850.00'
    assert result['rows'][1]['emi_due'] is None and result['rows'][2]['closing'] is None
    assert result['daily_payout']=='1000.00'


def test_cash_csv_keeps_every_component_and_scenario_provenance():
    import csv,io
    from app.services.finance_dealer_charts import cash_csv
    result=cash_scenario(days(),[dict(due_date='2026-12-10',outstanding='0',currency='INR')],date(2026,12,10),dict(declared_on='2026-12-10',currency='INR',opening_cash='500',settlement_delay_days=0),horizon=2)
    exported=list(csv.DictReader(io.StringIO(cash_csv(result))))
    assert len(exported)==2
    assert exported[0]['charging_purchases']=='100.00'
    assert exported[0]['basis']=='declared_demo_scenario' and exported[-1]['closing']=='2200.00'
