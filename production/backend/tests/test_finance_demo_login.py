import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.database import get_db
from app.config import get_settings
from app.models import User
from app.models.finance import FinancePartner, FinanceMembership
from app.routers.auth import router as auth_router
from app.routers.finance import router as finance_router
from app.services.auth import hash_password
from app.services.finance_demo import DEMO_USER_ID, DEMO_EMAIL, DEMO_PARTNERS


@pytest.fixture
def demo(db_session, monkeypatch):
    settings=get_settings()
    monkeypatch.setattr(settings,'environment','demo')
    monkeypatch.setattr(settings,'database_url','sqlite:///test.sqlite')
    monkeypatch.setattr(settings,'finance_demo_login_enabled',True)
    monkeypatch.setattr(settings,'finance_enabled',True)
    monkeypatch.setattr(settings,'legacy_auth_enabled',False)
    monkeypatch.setattr(settings,'auth_required_provider','google')
    db=db_session
    user=User(id=DEMO_USER_ID,email=DEMO_EMAIL,role='finance_partner',full_name='EMI demo',auth_provider='demo',password_hash=hash_password('test-only-password'))
    db.add(user)
    for partner in [*DEMO_PARTNERS,'unrelated-company']:
        db.add(FinancePartner(id=partner,name=partner))
    db.flush()
    for partner in [*DEMO_PARTNERS,'unrelated-company']:
        db.add(FinanceMembership(partner_id=partner,user_id=user.id))
    db.commit()
    app=FastAPI();app.include_router(auth_router,prefix='/api/v1');app.include_router(finance_router,prefix='/api/v1')
    app.dependency_overrides[get_db]=lambda:db
    return TestClient(app),db,user,settings


def sign_in(client,password='test-only-password'):
    return client.post('/api/v1/auth/demo-finance-login',json={'email':DEMO_EMAIL,'password':password})


def test_demo_has_real_finance_session_but_only_showcase_companies(demo):
    client,db,user,settings=demo
    assert sign_in(client,'wrong').status_code==401
    response=sign_in(client);assert response.status_code==200,response.text
    client.headers['Authorization']='Bearer '+response.json()['data']['access_token']
    assert client.get('/api/v1/auth/me').json()['data']['role']=='finance_partner'
    assert {p['id'] for p in client.get('/api/v1/finance/partners').json()['data']}==DEMO_PARTNERS
    assert client.get('/api/v1/finance/emi/attention',params={'partner_id':'unrelated-company'}).status_code==403
    assert client.get('/api/v1/finance/emi/attention',params={'partner_id':'showcase-isolated'}).status_code==200
    grant=db.query(FinanceMembership).filter_by(partner_id='showcase-isolated',user_id=user.id).one();grant.is_active=False;db.commit()
    assert client.get('/api/v1/finance/emi/export.csv',params={'partner_id':'showcase-isolated'}).status_code==403


@pytest.mark.parametrize('change,value',[('environment','production'),('finance_demo_login_enabled',False),('database_url','postgresql://invalid/example')])
def test_demo_login_and_existing_tokens_fail_closed_outside_local_demo(demo,monkeypatch,change,value):
    client,db,user,settings=demo
    token=sign_in(client).json()['data']['access_token']
    monkeypatch.setattr(settings,change,value)
    assert sign_in(client).status_code==404
    assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+token}).status_code==401


def test_demo_identity_cannot_turn_into_admin_or_accept_another_finance_account(demo):
    client,db,user,settings=demo
    token=sign_in(client).json()['data']['access_token']
    user.role='trickee_admin';db.commit()
    assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+token}).status_code==401
    assert sign_in(client).status_code==401


def test_password_login_does_not_claim_google_identity(demo,monkeypatch):
    client,db,user,settings=demo
    monkeypatch.setattr(settings,'legacy_auth_enabled',True)
    monkeypatch.setattr(settings,'auth_required_provider','legacy')
    user.auth_provider='google';db.commit()
    response=client.post('/api/v1/auth/login',json={'email':DEMO_EMAIL,'password':'test-only-password'})
    assert response.status_code==200
    token=response.json()['data']['access_token']
    assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+token}).status_code==403
