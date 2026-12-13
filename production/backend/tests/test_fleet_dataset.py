from datetime import date,datetime
from decimal import Decimal
import pytest
from fastapi import HTTPException
from app.models import Fleet,Vehicle,User
from app.models.finance import FinancePartner,FinanceAsset,FinanceDailyMetric,FinanceRideEarnings
from app.services.fleet_dataset import dataset_view


def fixture(db):
    db.add_all([Fleet(id='mine',name='Mine',city='Kochi'),Fleet(id='other',name='Other',city='Kochi'),FinancePartner(id='p',name='Partner')]);db.flush()
    for i,fleet in enumerate(['mine','other']):
        v=Vehicle(id=f'v{i}',fleet_id=fleet,vehicle_code=f'V{i}');db.add(v);db.flush()
        a=FinanceAsset(id=f'a{i}',partner_id='p',source='dealer-demo-history',external_asset_id=f'provider{i}',operational_vehicle_id=v.id,mapping={'oem_profile':{'oem':'montra'},'oem_history':{'projection_version':'test','as_of':'2026-12-06T23:59:59Z'},'dealer_profile':{'customer':'PRIVATE'}});db.add(a);db.flush()
        db.add(FinanceDailyMetric(partner_id='p',asset_id=a.id,local_date=date(2026,12,1),version='test',input_hash=f'h{i}',payload={'calculation_version':'oem-analytics-v8','distance_km':0,'as_of':'2026-12-06T23:59:59Z','fields':{'odometer_km':{'state':'suspect'}},'issues':[]}))
        for revision,payout in [(1,'999'),(2,'190')]:
            db.add(FinanceRideEarnings(partner_id='p',asset_id=a.id,source='demo',ride_id='day',revision=revision,payload_hash=f'{i}-{revision}',completed_at=datetime(2026,12,1,12),currency='INR',payout=Decimal(payout),evidence_level='demo_scenario',source_reference='Test demo',raw_payload={'alignment':{'observed_available':False,'estimated_km':'10','total_km':'10'},'breakdown':{'totals':{'trip_count':1,'payout':payout,'operating_net':'160','charging_cash':'9','work_cash_surplus':'161'},'trips':[{'km':'10','payout':payout,'route':'Illustrated','private':'SECRET'}]}}))
    db.commit()


def test_scope_latest_unknown_and_private_data(db_session):
    fixture(db_session)
    u=User(id='u',role='fleet_operator',fleet_id='mine')
    r=dataset_view(db_session,u,date(2026,12,1),date(2026,12,6))
    assert len(r['vehicles'])==1 and r['vehicles'][0]['vehicle_id']=='v0'
    assert r['vehicles'][0]['observed_km'] is None
    assert r['totals']['payout']=='190.00' and r['totals']['estimated_km']=='10.00'
    assert 'PRIVATE' not in str(r) and 'SECRET' not in str(r) and 'provider1' not in str(r)
    assert r['vehicles'][0]['days'][0]['trips'][0]['km']=='10'


def test_scope_denials_and_bad_window(db_session):
    fixture(db_session)
    with pytest.raises(HTTPException):dataset_view(db_session,User(role='driver'),date(2026,12,1),date(2026,12,6))
    with pytest.raises(HTTPException):dataset_view(db_session,User(role='fleet_operator'),date(2026,12,1),date(2026,12,6))
    with pytest.raises(HTTPException):dataset_view(db_session,User(role='trickee_admin'),date(2026,12,6),date(2026,12,1))
    r=dataset_view(db_session,User(id='x',role='fleet_operator',fleet_id='absent'),date(2026,12,1),date(2026,12,6))
    assert r['vehicles']==[] and r['totals']['payout'] is None


def test_charging_endpoint_retains_fleet_vehicle_scope_and_financial_rows(db_session):
    from fastapi import Response
    from app.routers.fleet import fleet_charging_activity
    fixture(db_session)
    user=User(id='u',role='fleet_operator',fleet_id='mine')
    start=end=date(2026,12,1)
    before=dataset_view(db_session,user,start,end)
    response=Response()
    result=fleet_charging_activity(start,end,response,'v0','mine',db_session,user)['data']
    assert response.headers['cache-control']=='no-store'
    assert [v['vehicle_id'] for v in result['vehicles']]==['v0']
    assert result['totals']['recorded_periods'] is None
    assert result['series'][0]['recorded_periods'] is None
    assert dataset_view(db_session,user,start,end)==before
    with pytest.raises(HTTPException) as denied:
        fleet_charging_activity(start,end,Response(),'v1',None,db_session,user)
    assert denied.value.status_code==404
    with pytest.raises(HTTPException) as denied:
        fleet_charging_activity(start,end,Response(),None,'other',db_session,user)
    assert denied.value.status_code==403
    admin=User(id='admin',role='trickee_admin')
    result=fleet_charging_activity(start,end,Response(),None,'other',db_session,admin)['data']
    assert [v['vehicle_id'] for v in result['vehicles']]==['v1']




def test_healthy_zero_latest_cancellation_and_deleted_binding(db_session):
    from app.models.finance import FinanceDailyMetric
    fixture(db_session)
    metric=db_session.query(FinanceDailyMetric).filter_by(asset_id='a0').one()
    metric.payload=dict(metric.payload,fields={'odometer_km':{'state':'observed'}})
    newest=db_session.query(FinanceRideEarnings).filter_by(asset_id='a0',revision=2).one()
    newest.status='cancelled';db_session.commit()
    user=User(id='u',role='fleet_operator',fleet_id='mine')
    result=dataset_view(db_session,user,date(2026,12,1),date(2026,12,6))
    assert result['vehicles'][0]['observed_km']=='0.00'
    assert result['totals']['payout'] is None
    db_session.get(Vehicle,'v0').deleted_at=datetime(2026,12,11);db_session.commit()
    assert dataset_view(db_session,user,date(2026,12,1),date(2026,12,6))['vehicles']==[]


def test_link_seed_repeats_without_mutating_source_or_earnings(db_session):
    from scripts.seed_fleet_dataset import seed
    db=db_session
    db.add(FinancePartner(id='dealer-finance-demo',name='Trickee Finance Demo'));db.flush()
    db.add(FinanceAsset(id='demo',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='source',mapping={'oem_profile':{'oem':'bajaj'}}));db.commit()
    assert seed(db)==seed(db)
    assert db.query(Vehicle).count()==1
    assert db.query(FinanceRideEarnings).count()==0
    assert db.get(FinanceAsset,'demo').mapping=={'oem_profile':{'oem':'bajaj'}}




def test_seeded_battery_and_locations_come_from_same_work_ledger(db_session):
    fixture(db_session)
    row=db_session.query(FinanceRideEarnings).filter_by(asset_id='a0',revision=2).one()
    import copy
    raw=copy.deepcopy(row.raw_payload)
    raw['breakdown']['battery_ledger']={'usable_kwh':'8.4','closing_kwh':'4.2'}
    raw['breakdown']['trips'][0]['destination']={'name':'Illustrated endpoint','latitude':10,'longitude':76}
    row.raw_payload=raw;db_session.commit()
    r=dataset_view(db_session,User(id='u',role='fleet_operator',fleet_id='mine'),date(2026,12,1),date(2026,12,6))
    v=r['vehicles'][0]
    assert v['presentation']['estimated_soc']==50
    assert v['presentation']['location']==raw['breakdown']['trips'][0]['destination']
    assert v['presentation']['provenance']=='declared_scenario'
    assert v['totals']['payout']=='190.00'


def test_legacy_fleet_records_remain_stored_but_are_not_selected(db_session):
    fixture(db_session)
    legacy=FinanceAsset(id='legacy',partner_id='p',source='provider-oem-history',external_asset_id='old-source',operational_vehicle_id='v0',mapping={})
    db_session.add(legacy);db_session.commit()
    result=dataset_view(db_session,User(id='u',role='fleet_operator',fleet_id='mine'),date(2026,12,1),date(2026,12,6))
    assert [v['source_vehicle'] for v in result['vehicles']]==['provider0']
    assert db_session.get(FinanceAsset,'legacy') is not None


@pytest.mark.parametrize('encoding,compressed',[('gzip, deflate',True),('gzip;q=0',False),('identity',False)])
def test_fleet_response_compression_preserves_contract_and_no_store(db_session,encoding,compressed):
    import gzip,json
    from fastapi import Request,Response
    from app.routers.fleet import fleet_dataset
    fixture(db_session)
    user=User(id='u',role='fleet_operator',fleet_id='mine')
    request=Request({'type':'http','headers':[(b'accept-encoding',encoding.encode())]})
    response=Response()
    result=fleet_dataset(request,response,date(2026,12,1),date(2026,12,6),db_session,user)
    expected=dataset_view(db_session,user,date(2026,12,1),date(2026,12,6),include_alerts=True,include_signals=True)
    if compressed:
        assert result.headers['content-encoding']=='gzip'
        assert result.headers['cache-control']=='no-store'
        assert result.headers['vary']=='Accept-Encoding'
        assert json.loads(gzip.decompress(result.body))['data']==expected
    else:
        assert json.loads(result.body)['data']==expected
        assert 'content-encoding' not in result.headers
        assert result.headers['cache-control']=='no-store'
        assert result.headers['vary']=='Accept-Encoding'
        assert response.headers['cache-control']=='no-store'
