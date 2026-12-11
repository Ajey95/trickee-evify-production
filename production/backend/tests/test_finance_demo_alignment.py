from datetime import date,datetime,timezone
from decimal import Decimal as D
import copy
import pytest
from app.services.finance_demo_alignment import distance_for_day,aligned_workday,stage
from app.models.finance import FinanceRideEarnings,FinanceIngestBatch
from app.services.finance_emi import latest
from test_demo_repayment_examples import examples,PARTNER,NOW


def test_measured_distance_gap_and_stationary_zero_are_never_replaced_by_random_work():
    today=date(2026,12,1)
    observed=distance_for_day(today,{'distance_km':83.25,'covered_seconds':20000},D('100'),'same vehicle weekday median',typical_coverage=20000)
    assert observed['observed_km']=='83.25' and observed['estimated_km']=='0.00' and observed['total_km']=='83.25'
    partial=distance_for_day(today,{'distance_km':20,'covered_seconds':1000},D('100'),'same vehicle weekday median',typical_coverage=20000)
    assert partial['observed_km']=='20.00' and partial['estimated_km']=='80.00' and partial['total_km']=='100.00'
    zero=distance_for_day(today,{'distance_km':0,'covered_seconds':1000},D('100'),'same vehicle weekday median',typical_coverage=20000)
    assert zero['total_km']=='0.00' and zero['estimated_km']=='0.00'
    missing=distance_for_day(today,None,D('100'),'same vehicle weekday median')
    assert missing['observed_km']=='0.00' and missing['observed_available'] is False and missing['estimated_km']=='100.00'


def test_trip_cost_and_battery_inventory_reconcile_for_long_short_and_stationary_days():
    profile={'account_ref':'TF-1008','scenario':{'usable_kwh':'8.4','insurance':{'eligible_trips':10,'braking_events':3,'acceleration_events':4}}}
    state=None
    for n,km in enumerate(['248.90','7.30','0.00','150.75']):
        source=distance_for_day(date(2026,12,n+1),{'distance_km':float(km),'covered_seconds':20000},D(km),'dataset')
        detail=aligned_workday(profile,date(2026,12,n+1),source,state)
        totals=detail['totals'];ledger=detail['battery_ledger']
        assert sum((D(t['km']) for t in detail['trips']),D(0))==D(km)
        for field in ['gross','fees','payout','other_cost','energy_cost','operating_net']:
            key='consumed_energy_cost' if field=='energy_cost' else field
            assert sum((D(t[field]) for t in detail['trips']),D(0))==D(totals[key])
        assert D(totals['gross'])-D(totals['fees'])==D(totals['payout'])
        assert sum((D(c['cost']) for c in detail['charging']),D(0))==D(totals['charging_cash'])
        assert all(D(e['cost'])>=0 for e in detail['expenses'])
        assert D(ledger['opening_kwh'])+sum((D(c['battery_delivered_kwh']) for c in detail['charging']),D(0))-D(ledger['net_consumed_kwh'])==D(ledger['closing_kwh'])
        assert abs(D(ledger['opening_energy_value'])+D(totals['charging_cash'])-D(totals['consumed_energy_cost'])-D(ledger['closing_energy_value']))<=D('.01')
        if state:assert ledger['opening_kwh']==state['kwh'] and ledger['opening_energy_value']==state['value']
        assert all(D(t['ending_battery_kwh'])>=0 for t in detail['trips'])
        assert all(D(c['ending_battery_kwh'])<=D('8.4') for c in detail['charging'])
        if D(km)==0:assert not detail['trips'] and not detail['charging'] and totals['payout']=='0.00'
        state={'kwh':ledger['closing_kwh'],'value':ledger['closing_energy_value']}


def test_alignment_appends_only_demo_earnings_keeps_loans_payments_and_repeat_idempotent(examples):
    db,admin,assets=examples;old_statement=copy.deepcopy(latest(db,PARTNER).summary);old={a.id:copy.deepcopy(a.mapping) for a in assets}
    for r in db.query(FinanceRideEarnings).all():r.evidence_level='demo_scenario';r.raw_payload={**r.raw_payload,'provenance':'declared_scenario'}
    db.commit();existing={r.id:copy.deepcopy(r.raw_payload) for r in db.query(FinanceRideEarnings).all()}
    result=stage(db,admin,reporting_at=NOW)
    assert result['status']=='seeded' and result['accounts']==8
    assert latest(db,PARTNER).summary==old_statement
    for a in assets:
        assert a.mapping['dealer_profile']['loan_estimate']==old[a.id]['dealer_profile']['loan_estimate']
        assert a.mapping['dealer_profile']['payment_dates']==old[a.id]['dealer_profile']['payment_dates']
        assert a.mapping['dealer_profile']['work_alignment']['version']==result['version']
    for id,payload in existing.items():assert db.get(FinanceRideEarnings,id).raw_payload==payload
    counts=(db.query(FinanceRideEarnings).count(),db.query(FinanceIngestBatch).count())
    repeat=stage(db,admin,reporting_at=NOW)
    assert repeat['status']=='already_present' and repeat['manifest']==result['manifest']
    assert counts==(db.query(FinanceRideEarnings).count(),db.query(FinanceIngestBatch).count())


def test_zero_work_days_remain_in_forecast_baseline_and_do_not_divide_by_zero():
    from app.services.finance_forecast import work_baseline,emi_outlook
    from test_finance_forecast import account,bill,terms,TODAY
    from datetime import timedelta
    days=[dict(date=str(TODAY-timedelta(days=i+1)),summary=dict(payout='0',charging_cash='0',other_cost='0',km='0',trip_count=0)) for i in range(10)]
    samples,groups,complete=work_baseline(days,TODAY)
    assert len(samples)==10 and complete
    result=emi_outlook(account(bill('next','2027-01-12')),days,TODAY,terms())
    assert result['extra_trips'] is None and result['state']=='needs_data'


def test_requested_work_window_uses_one_aligned_ledger_while_forecast_keeps_recent_days(examples):
    from app.services.finance_dealer import overview
    from app.services.finance_access import FinanceScope
    db,admin,assets=examples
    for r in db.query(FinanceRideEarnings).all():r.evidence_level='demo_scenario';r.raw_payload={**r.raw_payload,'provenance':'declared_scenario'}
    db.commit();stage(db,admin,reporting_at=NOW)
    data=overview(db,FinanceScope(admin.id,PARTNER,True),cutoff=NOW,work_start=date(2026,10,26),work_end=date(2026,12,6),forecast_detail=True)
    for a in data['accounts']:
        assert len(a['days'])==42 and a['alignment']['estimated_km']==a['alignment']['total_km']
        assert all(d['alignment']['version']==data['alignment_version'] for d in a['days'])
        assert a['emi_outlook']['observations']==28


def test_cost_reports_reuse_latest_aligned_work_and_honor_period_and_history(examples):
    from app.services.finance_demo_alignment import aligned_cost_reports
    from app.services.finance_dealer import overview
    from app.services.finance_access import FinanceScope
    from datetime import timedelta
    db,admin,assets=examples
    for row in db.query(FinanceRideEarnings).all():row.evidence_level='demo_scenario';row.raw_payload={**row.raw_payload,'provenance':'declared_scenario'}
    db.commit();stage(db,admin,reporting_at=NOW)
    data=overview(db,FinanceScope(admin.id,PARTNER,True),cutoff=NOW,work_start=date(2026,12,1),work_end=date(2026,12,6))
    covered,reports=aligned_cost_reports(db,PARTNER,start='2026-12-01',end='2026-12-06',cutoff=NOW)
    assert len(covered)==8*6 and reports
    assert all('2026-12-01'<=r['local_date']<='2026-12-06' and r['energy_source']=='engineering_model' and r['costing']['verification']=='estimated_not_a_bill' for r in reports)
    assert sum((D(str(r['amount'])) for r in reports),D(0))==sum((D(day['summary']['charging_cash']) for a in data['accounts'] for day in a['days']),D(0))
    historical=aligned_cost_reports(db,PARTNER,start='2026-12-01',end='2026-12-06',cutoff=NOW-timedelta(seconds=1))
    assert historical==(set(),[])
