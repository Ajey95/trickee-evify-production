"""The model service never substitutes for the application's tenant and role checks."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.config import get_settings
from app.database import get_db
from app.models import User,Fleet,Vehicle
from app.models.finance import FinancePartner,FinanceMembership,FinanceAsset
from app.services.auth import get_current_user
from app.routers import soc5


@pytest.fixture
def gateway(db_session,monkeypatch):
    settings=get_settings();monkeypatch.setattr(settings,'finance_enabled',True)
    p,q=FinancePartner(name='First'),FinancePartner(name='Other')
    user=User(email='soc5-viewer@test.example',full_name='Viewer',role='finance_partner')
    db_session.add_all([p,q,user]);db_session.flush()
    member=FinanceMembership(partner_id=p.id,user_id=user.id)
    a=FinanceAsset(partner_id=p.id,source='test',external_asset_id='same-reference')
    b=FinanceAsset(partner_id=q.id,source='test',external_asset_id='same-reference')
    db_session.add_all([member,a,b]);db_session.commit()
    app=FastAPI();app.include_router(soc5.router,prefix='/api/v1');app.include_router(soc5.finance_router,prefix='/api/v1')
    app.dependency_overrides[get_db]=lambda:db_session;app.dependency_overrides[get_current_user]=lambda:user
    calls=[]
    def upstream(path,params,body=None):calls.append((path,params,body));return dict(status='ok',forecasts=[],measurements=[])
    monkeypatch.setattr(soc5,'internal',upstream)
    return TestClient(app),user,p,q,a,b,member,calls,db_session


def test_finance_scope_is_checked_before_model_service_and_withdrawn_on_revocation(gateway):
    client,user,p,q,a,b,member,calls,db=gateway
    path='/api/v1/finance/soc5'
    assert client.get(path,params=dict(partner_id=q.id,asset_id=b.id)).status_code==403
    assert client.get(path,params=dict(partner_id=p.id,asset_id=b.id)).status_code==404
    assert calls==[]
    assert client.get(path,params=dict(partner_id=p.id,asset_id=a.id)).status_code==200
    assert calls[-1][1]['tenant']==p.id and calls[-1][1]['vehicle']==a.id
    member.is_active=False;db.commit()
    assert client.get(path,params=dict(partner_id=p.id,asset_id=a.id)).status_code==403
    assert len(calls)==1


def test_regular_finance_member_cannot_open_pilot_comparator_or_metrics(gateway):
    client,user,p,q,a,b,member,calls,db=gateway
    assert client.get('/api/v1/finance/soc5',params=dict(partner_id=p.id,asset_id=a.id,comparison=True)).status_code==403
    assert client.get('/api/v1/finance/soc5/metrics',params=dict(partner_id=p.id)).status_code==403
    assert calls==[]


def test_operational_vehicle_scope_and_no_caller_tenant_override(gateway):
    client,user,p,q,a,b,member,calls,db=gateway
    first,other=Fleet(name='One',city='Kochi'),Fleet(name='Two',city='Kochi');db.add_all([first,other]);db.flush()
    v=Vehicle(fleet_id=first.id,vehicle_code='SOC-1');foreign=Vehicle(fleet_id=other.id,vehicle_code='SOC-2')
    db.add_all([v,foreign]);db.flush();user.role='fleet_operator';user.fleet_id=first.id;db.commit()
    assert client.get('/api/v1/soc5/vehicles/'+foreign.id).status_code==404
    assert client.get('/api/v1/soc5/vehicles/'+v.id).status_code==200
    assert calls[-1][1]['tenant']=='fleet:'+first.id
    path='/api/v1/soc5/vehicles/'+v.id+'/telemetry'
    assert client.post(path,json=dict(tenant='other',events=[])).status_code==422
    assert client.post(path,json=dict(events=[])).status_code==200
    assert calls[-1][2]['tenant']=='fleet:'+first.id


def test_default_off_does_not_make_network_requests(monkeypatch):
    settings=get_settings();monkeypatch.setattr(settings,'soc5_enabled',False)
    def denied(*args,**kwargs):raise AssertionError('Disabled forecasts must not invoke the model service')
    monkeypatch.setattr(soc5.httpx,'Client',denied)
    assert soc5.internal('/v1/vehicle',{})['status']=='disabled'
