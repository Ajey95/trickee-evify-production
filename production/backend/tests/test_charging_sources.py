import base64,io
from datetime import datetime
from decimal import Decimal
import pytest
from PIL import Image
from fastapi import HTTPException
from app.services.charging_bills import store_bill, read_bill
from app.services.charging_reports import ReportCommand, record_report, list_reports
from app.services.finance_economics import driver_scope
from app.services.finance_access import FinanceScope
from app.models import FinanceChargingCost, MobileChargingSession
from app.models.finance_economics import FinanceExpense
from test_finance_economics import env as env


def image():
    out=io.BytesIO();Image.new('RGB',(600,300),'white').save(out,format='PNG');return base64.b64encode(out.getvalue()).decode()


def payload(e,**changes):
    return dict(asset_id=e.asset.id,action_id='new-report',expected_revision=0,cost=dict(source_kind='location_estimate',latitude=9.9973,longitude=76.3005,station_name='Demo Kaloor stop',operator='ANERT',charger_type='AC',started_at='2026-12-04T11:15:00+05:30',duration_minutes=30,meter_kwh=5,energy=dict(distance_km=100)),**changes)


def test_photo_is_validated_private_and_deduplicated(env):
    e=env;scope=driver_scope(e.db,e.user,e.asset.id,write=True)
    bill=store_bill(e.db,scope,e.user,e.asset.id,image(),'bill.png');e.db.commit()
    again=store_bill(e.db,scope,e.user,e.asset.id,image(),'same.png')
    assert again['id']==bill['id'] and bill['content_type']=='image/jpeg'
    result=read_bill(e.db,scope,e.user,bill['id'])
    assert result['content_base64'] and result['width']==600
    with pytest.raises(HTTPException):read_bill(e.db,FinanceScope(e.user.id,e.other.id),e.user,bill['id'])
    with pytest.raises(HTTPException):store_bill(e.db,scope,e.user,e.asset.id,base64.b64encode(b'<svg/>').decode(),'bill.svg')


def test_report_revision_moves_estimate_to_reported_without_double_cash(env):
    e=env;scope=driver_scope(e.db,e.user,e.asset.id,write=True)
    estimate=record_report(e.db,scope,e.user,ReportCommand(**payload(e)));e.db.commit()
    assert estimate['status']=='estimated' and estimate['amount']==40
    assert e.db.query(FinanceExpense).count()==0
    report=payload(e,session_id=estimate['session_id']);report['action_id']='driver-amount';report['expected_revision']=1
    report['cost'].update(source_kind='driver_reported',reported_amount='43')
    manual=record_report(e.db,scope,e.user,ReportCommand(**report));e.db.commit()
    assert manual['amount']==43 and manual['costing']['verification']=='driver_reported_unverified'
    assert e.db.query(FinanceExpense).count()==1
    assert record_report(e.db,scope,e.user,ReportCommand(**report))['revision']==2
    assert len(list_reports(e.db,scope,asset_id=e.asset.id)['items'])==1
    stale=payload(e,session_id=estimate['session_id']);stale['action_id']='stale';stale['expected_revision']=1
    with pytest.raises(HTTPException) as exc:record_report(e.db,scope,e.user,ReportCommand(**stale))
    assert exc.value.status_code==409


def test_bill_report_rechecks_ownership_and_voids_reported_cash_on_explicit_estimate(env):
    e=env;scope=driver_scope(e.db,e.user,e.asset.id,write=True)
    photo=store_bill(e.db,scope,e.user,e.asset.id,image(),'bill.png');e.db.commit()
    body=payload(e,bill_id=photo['id']);body['cost'].update(source_kind='driver_reported',evidence_kind='bill_photo',reported_amount='44')
    original=record_report(e.db,scope,e.user,ReportCommand(**body));e.db.commit()
    assert original['bill']['id']==photo['id']
    body=payload(e,session_id=original['session_id'],replace_reported=True);body.update(action_id='replace',expected_revision=1)
    result=record_report(e.db,scope,e.user,ReportCommand(**body));e.db.commit()
    assert result['status']=='estimated' and result['linked_expense_id'] is None
    assert e.db.query(FinanceExpense).order_by(FinanceExpense.revision.desc()).first().is_void
    e.asset.enrollment_active=False;e.db.commit()
    body.update(action_id='revoked',expected_revision=2)
    with pytest.raises(HTTPException):record_report(e.db,scope,e.user,ReportCommand(**body))


def test_website_api_photo_report_finance_csv_and_cross_scope(env):
    e=env;e.current[0]=e.user
    path='/api/v1/mobile/finance/economics'
    upload=e.client.post(path+'/bill-photos',json=dict(asset_id=e.asset.id,filename='bill.png',content_base64=image()))
    assert upload.status_code==200,upload.text
    bill=upload.json()['data']
    mismatch=e.client.post(path+'/bill-photos',json=dict(asset_id=e.asset.id,partner_id=e.other.id,filename='bill.png',content_base64=image()))
    assert mismatch.status_code==422
    body=payload(e,bill_id=bill['id']);body['cost'].update(source_kind='driver_reported',evidence_kind='bill_photo',reported_amount='45')
    result=e.client.post(path+'/cost-reports',json=body)
    assert result.status_code==200,result.text
    saved=result.json()['data'];charge=e.db.get(MobileChargingSession,saved['session_id'])
    assert charge.context['financial_report_only'] and charge.ended_at and charge.lat is None and charge.lng is None
    assert len(e.client.get(path+'/cost-reports',params={'asset_id':e.asset.id}).json()['data']['items'])==1
    e.current[0]=e.admin
    params=dict(partner_id=e.partner.id,asset_id=e.asset.id)
    csv=e.client.get('/api/v1/finance/economics/cost-reports.csv',params=params)
    assert csv.status_code==200,csv.text
    assert 'driver_reported,bill_photo,45.00,INR' in csv.text
    assert 'content_base64' not in csv.text and 'charging-bill-photo' not in csv.text
    photo=e.client.get('/api/v1/finance/economics/bill-photos/'+bill['id'],params=params)
    assert photo.status_code==200 and photo.json()['data']['content_base64']
    params['partner_id']=e.other.id
    assert e.client.get('/api/v1/finance/economics/bill-photos/'+bill['id'],params=params).status_code==404
    e.current[0]=e.outsider
    assert e.client.get(path+'/bill-photos/'+bill['id'],params={'asset_id':e.asset.id}).status_code in {403,404}


def test_declared_model_fills_trip_energy_without_double_counting_charge_payment(env):
    from app.services.charging_projection import purchase_snapshot,consumption_details
    e=env;scope=driver_scope(e.db,e.user,e.asset.id,write=True)
    row=record_report(e.db,scope,e.user,ReportCommand(**payload(e)));e.db.commit()
    receipts,_=purchase_snapshot(e.db,scope,e.asset,e.driver.id,e.trip.started_at.date(),e.trip.ended_at.date())
    detail=consumption_details(receipts,e.trip,'INR',None,10)
    assert detail and detail['energy_model']['basis']=='declared_engineering_estimate'
    assert detail['cost']>0 and detail['energy_kwh']>0
    assert detail['cost']==(Decimal(str(detail['energy_kwh']))*40/(Decimal(5)*Decimal('.9'))).quantize(Decimal('.01'))
    assert e.db.query(FinanceExpense).count()==0


def test_legacy_completed_stop_is_visible_and_gets_report_without_duplicate_session(env):
    from app.services.finance_charging import enqueue_charging
    e=env;e.current[0]=e.user
    charge=MobileChargingSession(user_id=e.user.id,driver_id=e.driver.id,vehicle_id=e.trip.vehicle_id,started_at=datetime(2026,12,4,5,45),ended_at=datetime(2026,12,4,6,15),lat=9.9973,lng=76.3005,charger_name='Existing Kaloor stop')
    e.db.add(charge);e.db.flush();enqueue_charging(e.db,charge);e.db.commit()
    path='/api/v1/mobile/finance/economics'
    result=e.client.get(path+'/cost-reports',params={'asset_id':e.asset.id}).json()['data']
    stop=result['items'][0]
    assert stop['session_id']==charge.id and stop.get('costing') is None
    assert stop['duration_minutes']==30 and stop['started_at']=='2026-12-04T05:45:00Z'
    exported=e.client.get(path+'/cost-reports.csv',params={'asset_id':e.asset.id})
    assert 'legacy_record' in exported.text
    body=payload(e,session_id=charge.id);body['expected_revision']=stop['revision']
    body['cost'].update(source_kind='driver_reported',reported_amount='44')
    saved=e.client.post(path+'/cost-reports',json=body)
    assert saved.status_code==200,saved.text
    assert saved.json()['data']['amount']==44 and e.db.query(MobileChargingSession).count()==1
