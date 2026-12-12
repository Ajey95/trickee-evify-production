import copy
from datetime import datetime,timezone,timedelta
from app.models.finance import FinanceRideEarnings,FinanceIngestBatch
from app.services.finance_demo_alignment import stage,ACTIVITY_VERSION
from app.services.finance_emi import latest
from app.services.vehicle_activity import qualify_vehicle,infer_activity
from test_demo_repayment_examples import examples,NOW

def test_new_activity_revision_is_complete_immutable_repeatable_and_retains_terms(examples):
    db,admin,assets=examples
    for row in db.query(FinanceRideEarnings).all():row.evidence_level='demo_scenario';row.raw_payload={**row.raw_payload,'provenance':'declared_scenario'}
    db.commit();stage(db,admin,reporting_at=NOW)
    protected={r.id:(r.payload_hash,copy.deepcopy(r.raw_payload)) for r in db.query(FinanceRideEarnings).all()};terms={a.id:{k:v for k,v in a.mapping['dealer_profile'].items() if k!='work_alignment'} for a in assets};statement=copy.deepcopy(latest(db,assets[0].partner_id).summary)
    sources={a.external_asset_id:infer_activity(qualify_vehicle([],file_hash='file',vehicle=a.external_asset_id,oem='jsa',cutoff=NOW)) for a in assets}
    source=dict(vehicles=sources,files=[dict(name='fixture',sha256='file')],source_fingerprint='fixture')
    old_alignment=copy.deepcopy(assets[0].mapping['dealer_profile']['work_alignment']);revision_at=NOW+timedelta(hours=1)
    result=stage(db,admin,reporting_at=revision_at,activity_source=source)
    assert result['version']==ACTIVITY_VERSION and result['accounts']==len(assets)
    assert all(db.get(FinanceRideEarnings,key).raw_payload==value[1] for key,value in protected.items())
    assert terms=={a.id:{k:v for k,v in a.mapping['dealer_profile'].items() if k!='work_alignment'} for a in assets}
    assert latest(db,assets[0].partner_id).summary==statement
    from app.services.finance_demo_alignment import alignment_at
    assert alignment_at(db,assets[0].partner_id,assets[0].id,assets[0].mapping['dealer_profile']['work_alignment'],NOW)==old_alignment
    count=db.query(FinanceRideEarnings).count();batches=db.query(FinanceIngestBatch).count()
    repeat=stage(db,admin,reporting_at=revision_at,activity_source=source)
    assert repeat['status']=='already_present' and repeat['manifest']==result['manifest']
    assert db.query(FinanceRideEarnings).count()==count and db.query(FinanceIngestBatch).count()==batches

def test_incomplete_revision_is_rejected_before_any_financial_write(examples):
    import pytest
    db,admin,assets=examples;count=db.query(FinanceRideEarnings).count()
    with pytest.raises(ValueError,match='every dataset-linked account'):stage(db,admin,reporting_at=NOW,activity_source={'vehicles':{'missing':{}},'source_fingerprint':'bad'})
    assert db.query(FinanceRideEarnings).count()==count


def test_economics_and_current_driver_plan_use_same_revision_without_demo_login(examples,monkeypatch):
    from app.config import get_settings
    from app.models import Driver,Fleet,User
    from app.services.finance_access import FinanceScope
    from app.services.finance_daily import daily_summary
    from app.services.finance_dealer_daily import daily_details
    from app.services.driver_insights import dashboard
    db,admin,assets=examples
    for row in db.query(FinanceRideEarnings).all():row.evidence_level='demo_scenario';row.raw_payload={**row.raw_payload,'provenance':'declared_scenario'}
    db.commit();source=dict(vehicles={a.external_asset_id:infer_activity(qualify_vehicle([],file_hash='file',vehicle=a.external_asset_id,oem='jsa',cutoff=NOW)) for a in assets},files=[dict(name='fixture',sha256='file')],source_fingerprint='fixture')
    stage(db,admin,reporting_at=NOW,activity_source=source)
    scope=FinanceScope(admin.id,assets[0].partner_id,True);day=NOW.date()-timedelta(days=1)
    detail=daily_details(db,scope,assets[0].id,day)
    economics=daily_summary(db,scope,assets[0].id,day,day)
    total=economics['totals'][0]
    from decimal import Decimal as D
    assert D(str(total['net']))==D(detail['totals']['operating_net'])
    assert D(str(total['charging_cost_total']))==D(detail['totals']['charging_cash'])
    assert D(str(total['estimated_cash_after_costs']))==D(detail['totals']['work_cash_surplus'])
    assert economics['daily'][0]['evidence_status']=='estimated'
    fleet=Fleet(name='Fixture',city='Unconfirmed');db.add(fleet);db.flush();driver=Driver(fleet_id=fleet.id,driver_code='own',full_name='Own');db.add(driver);db.flush()
    user=User(email='v2-driver@test.example',full_name='Own',role='driver',driver_id=driver.id,is_active=True)
    db.add(user);assets[0].operational_driver_id=driver.id;assets[0].enrollment_active=True;db.commit()
    monkeypatch.setattr(get_settings(),'finance_demo_login_enabled',False)
    response=dashboard(db,user,assets[0].id)
    assert response['account']['asset_id']==assets[0].id and response['as_of']==NOW.isoformat()
    assert response['account']['alignment']['version']=='dataset-activity-v2'
