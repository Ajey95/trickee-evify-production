from datetime import datetime,timedelta,timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from app.models import User
from app.models.finance import FinancePartner,FinanceAsset,FinanceIngestBatch,FinanceRideEarnings
from app.services.finance_access import FinanceScope
from app.services.finance_dealer import scenario,overview
from app.services.finance_demo import DEALER_DEMO_PARTNER
from app.config import get_settings
from scripts.seed_finance_dealer import stage


def test_scenario_arithmetic_preserves_unknown_costs_and_negative_carbon():
    profile=dict(usable_kwh='8',soc='70',reserve='20',fuel_kg_per_km='.1',grid_kg_per_kwh='1',routes=[dict(name='A',km=10,wh_per_km=100,minutes=20)])
    days=[dict(date='2026-12-01',km='100',payout='1800',cost='400',energy_kwh='20')]
    result=scenario(profile,days,Decimal(2800),2)
    assert result['net']=='1400.00' and result['required_km']==200 and result['capacity_km']==200
    assert result['routes'][0]['range_km']==40 and result['routes'][0]['arrival_soc']==57.5
    assert result['carbon']['avoided_kg']==-10
    forecast=scenario(profile,days,Decimal(2800),2,planning_date=datetime(2026,12,10).date())
    assert [r['label'] for r in forecast['charts']['projection']]==['2026-12-10','2026-12-11','2026-12-12']
    assert scenario(profile,[],Decimal(2800),2) is None
    days[0]['energy_kwh']=None
    missing=scenario(profile,days,Decimal(2800),2)
    assert missing['carbon']['avoided_kg'] is None and missing['carbon']['grid_kg'] is None
    assert missing['charts']['daily'][0]['avoided_kg'] is None
    days[0]['cost']=None
    assert scenario(profile,days,Decimal(2800),2)['required_km'] is None
    assert scenario(profile,days,Decimal(2800),2)['funding']=='unknown'


def test_received_account_count_uses_the_same_payment_window_once_per_account(db_session,monkeypatch):
    from app.services import finance_dealer
    db=db_session
    partner=FinancePartner(id=DEALER_DEMO_PARTNER,name='Count qualification')
    admin=User(email='count@example.test',full_name='Admin',role='trickee_admin')
    db.add_all([partner,admin]);db.flush()
    dates={'paid-a':'2026-12-09','paid-b':'2026-12-10','zero':'2026-12-08','old':'2026-11-30','future':'2026-12-11','unconfirmed':'2026-12-09'}
    for key,oem in [('a','piaggio'),('b','montra')]:
        db.add(FinanceAsset(id=key,partner_id=partner.id,source='test',external_asset_id=key,mapping={'oem_profile':{'oem':oem},'dealer_profile':{'payment_dates':dates}}))
    db.commit()
    common=dict(currency='INR',scheduled_amount='100.00',due_date='2026-12-01',confirmed_paid='100.00',outstanding='0.00',kind='no_balance',verification='reconciled',source_as_of='2026-12-10T00:00:00Z',account_ref='A',owner='',follow_up_date=None,source_ref='Assumed history',steps=[],suggestion=None,days_past_due=0,receipt_ref='Assumed')
    records=[dict(common,asset_id='a',instalment_ref=key,**changes) for key,changes in [('paid-a',{}),('paid-b',{}),('zero',{'confirmed_paid':'0.00'}),('old',{}),('future',{}),('unconfirmed',{'verification':'pending'})]]
    records.append(dict(common,asset_id='b',instalment_ref='paid-a'))
    monkeypatch.setattr(finance_dealer,'attention',lambda *a,**k:dict(records=records,revision=None,source_as_of=common['source_as_of']))
    scope=FinanceScope(admin.id,partner.id);cutoff=datetime(2026,12,10,12,tzinfo=timezone.utc)
    result=overview(db,scope,cutoff=cutoff)
    assert result['summary']['collected']=='300.00'
    assert result['summary_counts']['collected']==2
    selected=overview(db,scope,oem='montra',cutoff=cutoff)
    assert selected['summary']['collected']=='100.00' and selected['summary_counts']['collected']==1
    records.clear()
    unknown=overview(db,scope,cutoff=cutoff)
    assert unknown['summary']['collected'] is None and unknown['summary_counts']['collected'] is None


def test_seed_is_idempotent_and_company_totals_reconcile(db_session,monkeypatch):
    settings=get_settings();monkeypatch.setattr(settings,'finance_enabled',True);monkeypatch.setattr(settings,'environment','demo')
    db=db_session;admin=User(email='admin@seed.test',full_name='Admin',role='trickee_admin')
    source=FinancePartner(id='showcase-isolated',name='Source')
    db.add_all([admin,source]);db.flush()
    for i,oem in enumerate(('bajaj','euler')):
        db.add(FinanceAsset(partner_id=source.id,source='provider-oem-history',external_asset_id=f'V{i}',mapping={'oem_profile':{'oem':oem,'variant':'Original'},'oem_history':{'projection_version':'test'}}))
    db.commit();today=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Kolkata')).date()
    assert stage(db,today,admin)['vehicles']==2
    before=(db.query(FinanceRideEarnings).count(),db.query(FinanceIngestBatch).count(),db.query(FinanceAsset).count())
    assert stage(db,today,admin)['status']=='already_present'
    assert before==(db.query(FinanceRideEarnings).count(),db.query(FinanceIngestBatch).count(),db.query(FinanceAsset).count())
    data=overview(db,FinanceScope(admin.id,DEALER_DEMO_PARTNER),cutoff=datetime.now(timezone.utc)+timedelta(seconds=1))
    assert data['demo'] and data['total_accounts']==2 and data['has_statement']
    assert Decimal(data['summary']['overdue'])==sum(Decimal(a['balance']) for a in data['accounts'] if a['status']=='overdue')
    first=data['accounts'][0]
    assert Decimal(first['scheduled'])-Decimal(first['paid'])==Decimal(first['instalment_balance'])
    assert Decimal(first['balance'])>Decimal(first['instalment_balance'])
    assert Decimal(first['work']['net_per_km'])>0 and first['demo'] and first['customer']
    assert all(a.mapping['oem_profile']['variant']=='Original' for a in db.query(FinanceAsset).filter_by(partner_id=source.id))
    source_data=overview(db,FinanceScope(admin.id,source.id))
    assert source_data['summary']['collected'] is None and all(a['work'] is None and a['customer'] is None for a in source_data['accounts'])
    selected=overview(db,FinanceScope(admin.id,DEALER_DEMO_PARTNER),oem=first['oem'])
    assert len(selected['accounts'])==1 and selected['accounts'][0]['asset_id']==first['asset_id']


def test_earnings_use_known_revisions_local_month_and_do_not_resurrect_cancelled_rows(db_session):
    db=db_session;company=FinancePartner(id=DEALER_DEMO_PARTNER,name='Demo',timezone='Asia/Kolkata')
    admin=User(email='snap@seed.test',full_name='Admin',role='trickee_admin')
    db.add_all([company,admin]);db.flush()
    asset=FinanceAsset(partner_id=company.id,source='demo',external_asset_id='A',mapping={})
    db.add(asset);db.flush()
    cutoff=datetime(2026,12,10,12,tzinfo=timezone.utc)
    def earning(ride,revision,created,currency='INR',status='completed'):
        return FinanceRideEarnings(partner_id=company.id,asset_id=asset.id,source='dealer-demo-v1',ride_id=ride,revision=revision,payload_hash=f'{ride}-{revision}',completed_at=datetime(2026,11,30,20),created_at=created,currency=currency,payout=100,source_reference='demo',status=status,raw_payload={'work_km':'10','work_cost':'20','energy_kwh':'1'})
    earlier=datetime(2026,12,1);later=datetime(2026,12,5);future=datetime(2026,12,11)
    db.add_all([earning('cancel',1,earlier),earning('cancel',2,later,status='cancelled'),earning('currency',1,earlier),earning('currency',2,later,currency='USD'),earning('future',1,future),earning('valid',1,earlier)])
    moved=earning('moved',1,earlier);moved.completed_at=datetime(2026,12,2)
    correction=earning('moved',2,later);correction.completed_at=datetime(2026,10,1)
    db.add_all([moved,correction])
    db.commit();scope=FinanceScope(admin.id,company.id)
    current=overview(db,scope,cutoff=cutoff)['accounts'][0]
    assert len(current['days'])==1 and current['days'][0]['date']=='2026-12-01'
    previous=overview(db,scope,cutoff=datetime(2026,12,3,tzinfo=timezone.utc))['accounts'][0]
    assert len(previous['days'])==4 and any(row['date']=='2026-12-02' for row in previous['days'])
    assert current['work'] is None


def test_mixed_unknown_obligations_do_not_become_known_balance(db_session,monkeypatch):
    from app.services import finance_dealer
    db=db_session;admin=User(email='unknown@seed.test',full_name='Admin',role='trickee_admin')
    partner=FinancePartner(id='known-mix',name='Mixed');db.add_all([admin,partner]);db.flush()
    asset=FinanceAsset(partner_id=partner.id,source='test',external_asset_id='A',mapping={});db.add(asset);db.commit()
    common=dict(asset_id=asset.id,currency='INR',scheduled_amount='100.00',due_date='2026-12-05',confirmed_paid='0.00',source_as_of='2026-12-10T00:00:00Z',account_ref='A',owner='',follow_up_date=None,source_ref='Test',steps=[],suggestion=None,days_past_due=5,instalment_ref='one',verification='reconciled',receipt_ref='')
    records=[dict(common,kind='overdue',outstanding='100.00'),dict(common,kind='verification',outstanding=None,instalment_ref='two')]
    monkeypatch.setattr(finance_dealer,'attention',lambda *a,**k:dict(records=records,revision='r1',source_as_of=common['source_as_of']))
    result=overview(db,FinanceScope(admin.id,partner.id),cutoff=datetime(2026,12,10,tzinfo=timezone.utc))
    assert result['accounts'][0]['balance'] is None
    assert result['accounts'][0]['instalment_balance']=='100.00'
    assert result['counts']['overdue']==1 and result['counts']['verification']==0
    assert result['summary_counts']['verification']==1


def test_trip_receipts_and_cash_reconcile_without_double_charging():
    from app.services.finance_dealer_daily import demo_workday
    from datetime import date
    data=demo_workday('A',date(2026,12,9),Decimal('97'))
    totals=data['totals']
    assert len(data['trips'])==5 and sum(Decimal(t['km']) for t in data['trips'])==Decimal('97')
    assert sum(Decimal(t['gross']) for t in data['trips'])==Decimal(totals['gross'])
    assert sum(Decimal(t['fees']) for t in data['trips'])==Decimal(totals['fees'])
    assert sum(Decimal(t['operating_net']) for t in data['trips'])==Decimal(totals['operating_net'])
    assert sum(Decimal(t['cost']) for t in data['expenses'])==Decimal(totals['other_cost'])
    assert sum(Decimal(t['cost']) for t in data['charging'])==Decimal(totals['charging_cash'])
    ledger=data['battery_ledger']
    assert Decimal(totals['payout'])-Decimal(totals['consumed_energy_cost'])-Decimal(totals['other_cost'])==Decimal(totals['operating_net'])
    assert Decimal(ledger['opening_energy_value'])+Decimal(totals['charging_cash'])-Decimal(totals['consumed_energy_cost'])==Decimal(ledger['closing_energy_value'])
    assert abs(Decimal(ledger['opening_kwh'])+Decimal(ledger['wall_purchased_kwh'])*Decimal('.9')-Decimal(ledger['net_consumed_kwh'])-Decimal(ledger['closing_kwh']))<Decimal('.000002')
    assert data['charging'][0]['costing']['source_kind']=='driver_reported' and data['charging'][1]['costing']['source_kind']=='location_estimate'
    assert all(t['origin'] and t['destination'] and t['maps_url'] for t in data['trips'])


def test_daily_goal_is_explainable_and_respects_scope(db_session,monkeypatch):
    from app.services.finance_dealer_daily import daily_details,daily_csv
    from fastapi import HTTPException
    import pytest
    settings=get_settings();monkeypatch.setattr(settings,'finance_enabled',True);monkeypatch.setattr(settings,'environment','demo')
    db=db_session;admin=User(email='daily@seed.test',full_name='Admin',role='trickee_admin');source=FinancePartner(id='showcase-isolated',name='Source')
    db.add_all([admin,source]);db.flush();db.add(FinanceAsset(partner_id=source.id,source='provider-oem-history',external_asset_id='V1',mapping={'oem_profile':{'oem':'bajaj'},'oem_history':{'projection_version':'test'}}));db.commit()
    today=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Kolkata')).date();stage(db,today,admin)
    asset=db.query(FinanceAsset).filter_by(partner_id=DEALER_DEMO_PARTNER).one();scope=FinanceScope(admin.id,DEALER_DEMO_PARTNER)
    data=daily_details(db,scope,asset.id,today-timedelta(days=1),datetime.now(timezone.utc)+timedelta(seconds=1))
    assert data['totals']['trip_count']==5
    assert Decimal(data['totals']['operating_net'])==Decimal(data['totals']['gross'])-Decimal(data['totals']['fees'])-Decimal(data['totals']['consumed_energy_cost'])-Decimal(data['totals']['other_cost'])
    assert data['cost_scope']['included'][0]['amount']==data['totals']['fees']
    assert 'EMI principal and interest repayments' in data['cost_scope']['excluded']
    assert 'not deducted from work earnings' in daily_csv(data)
    assert Decimal(data['goal']['gap'])==max(Decimal(0),Decimal(data['goal']['target'])-Decimal(data['totals']['operating_net']))
    assert data['goal']['state']=='review_plan' and 'Not confirmed' in data['goal']['emi_cash_status']
    assert data['account_ref'] in daily_csv(data) and 'charging' in daily_csv(data)
    with pytest.raises(HTTPException) as exc:daily_details(db,FinanceScope(admin.id,source.id),asset.id,today)
    assert exc.value.status_code==404
