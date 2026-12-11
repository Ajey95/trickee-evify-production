import copy,csv,io
from datetime import date
from app.models.finance import FinancePartner,FinanceAsset,FinanceDailyMetric
from app.services.finance_access import FinanceScope
from app.services.oem_analytics import portfolio_history,VERSION
from app.services.oem_reports import history_csv
from test_finance_forecast import account,bill,workdays,terms,TODAY
from app.services.finance_forecast import emi_outlook


def test_suspect_zero_is_unknown_across_cards_days_series_and_csv_but_true_zero_is_kept(db_session):
    db=db_session;p=FinancePartner(name='Evidence audit');db.add(p);db.flush()
    assets=[FinanceAsset(partner_id=p.id,source='history',external_asset_id=f'vehicle-{i}',mapping={'oem_profile':{'oem':'montra' if i==0 else 'bajaj'},'oem_history':{'projection_version':'oem-v1:quality'}}) for i in range(3)];db.add_all(assets);db.flush()
    originals={}
    for i,a in enumerate(assets):
        issue=dict(rule='odometer_stuck_during_movement',field='odometer_km',start='2026-11-01T00:00:00Z',end='2026-11-01T01:00:00Z',detected_at='2026-11-01T01:00:00Z',affected_metrics=['distance'])
        payload=dict(distance_km=0 if i<2 else 12,as_of='2026-11-02T00:00:00Z',calculation_version=VERSION,fields={'odometer_km':{'state':'suspect' if i==0 else 'observed','observed':4,'total':4}},issues=[issue] if i==0 else [],series={'eligible_distance_km':[{'time':'2026-11-01T00:00:00Z','value':0}]})
        r=FinanceDailyMetric(partner_id=p.id,asset_id=a.id,local_date=date(2026,11,1),version='oem-v1:quality',input_hash=str(i),payload=payload);db.add(r);db.flush();originals[r.id]=copy.deepcopy(payload)
    db.commit();result=portfolio_history(db,FinanceScope('admin',p.id,True),date(2026,11,1),date(2026,11,2),include_series=True)
    bad,zero,valid=result['assets'];assert bad['distance_km'] is None and bad['distance_status']=='needs_verification'
    assert bad['daily'][0]['distance_km'] is None and all(x['value'] is None for x in bad['series']['eligible_distance_km'])
    assert zero['distance_km']==0 and zero['distance_status']=='observed' and valid['distance_km']==12
    assert result['distance_km']==12 and result['eligible_assets']==2
    exported=list(csv.DictReader(io.StringIO(history_csv(result))));assert exported[0]['distance_km']=='' and exported[0]['distance_status']=='needs_verification' and exported[1]['distance_km']=='0'
    for id,payload in originals.items():assert db.get(FinanceDailyMetric,id).payload==payload


def test_synthetic_funding_outcome_explains_its_source_without_claiming_verified_capacity():
    result=emi_outlook(account(bill('next','2027-01-12')),workdays(),TODAY,terms(),detailed=True)
    assert result['provenance']=='declared_scenario' and result['baseline_provenance']=='declared_scenario'
    assert result['baseline_source']=='Synthetic demo workdays; independent of provider vehicle history'
    assert result['verified_repayment_capacity'] is False
    assert 'synthetic' in result['limitations'].lower()


def test_payment_notifications_label_synthetic_examples_without_changing_amounts_or_real_titles(monkeypatch):
    from app.routers import finance
    monkeypatch.setattr(finance,'history_view',lambda *a,**k:dict(attention=[],scope_fingerprint='same',as_of='2026-12-06',evidence_basis='provider_history'))
    payments=dict(provenance='declared_scenario',revision='r1',as_of='2026-12-11',items=[dict(id='bill',asset_id='a',account_ref='TF-1008',kind='due_today',currency='INR',outstanding='1000.00',due_date='2026-12-11',suggestion='Check receipt',href='/finance/assets/a',source_as_of='2026-12-11')])
    monkeypatch.setattr(finance,'servicing_view',lambda *a,**k:payments)
    demo=finance.attention('isolated-programme-demo',db=None,user=None)['data']['items'][0]
    assert demo['title'].startswith('Demo') and '1,000.00' in demo['message']
    payments['provenance']='lender_statement'
    real=finance.attention('real-company',db=None,user=None)['data']['items'][0]
    assert not real['title'].startswith('Demo') and real['message']==demo['message']
