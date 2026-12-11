from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import get_db
from app.models import User, Driver, Fleet
from app.models.finance import FinanceAsset, FinancePartner
from app.routers.finance_economics import driver_router
from app.services.auth import get_current_user


@pytest.fixture
def mobile(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), 'finance_enabled', True)
    db = db_session
    fleet = Fleet(name='Synthetic test', city='Kochi')
    p = FinancePartner(name='Own company')
    db.add_all([fleet, p]); db.flush()
    driver = Driver(fleet_id=fleet.id, driver_code='test-insights', full_name='Test')
    db.add(driver); db.flush()
    user = User(email='own-mobile@test.example', full_name='Test', role='driver', driver_id=driver.id)
    own = FinanceAsset(partner_id=p.id, source='test', external_asset_id='own', operational_driver_id=driver.id, enrollment_active=True)
    other = FinanceAsset(partner_id=p.id, source='test', external_asset_id='other', enrollment_active=True)
    db.add_all([user, own, other]); db.commit()
    app = FastAPI(); app.include_router(driver_router, prefix='/api/v1')
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app), db, user, own, other


def test_dashboard_withdraws_after_assignment_revocation_and_never_lists_other_accounts(mobile):
    client, db, user, own, other = mobile
    path = '/api/v1/mobile/finance/economics/insights'
    response = client.get(path, params={'asset_id': own.id})
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    data = response.json()['data']
    assert data['account']['asset_id'] == own.id
    assert 'accounts' not in data
    assert data['account']['balance'] is None
    assert client.get(path, params={'asset_id': other.id}).status_code == 403
    own.enrollment_active = False; db.commit()
    assert client.get(path, params={'asset_id': own.id}).status_code == 403


def test_native_loan_preview_uses_exact_website_calculator_and_is_read_only(mobile):
    from app.services.finance_loan_estimate import LoanTerms, calculate
    client, db, user, own, other = mobile
    terms = dict(ex_showroom='100000', insurance='3000', registration_other='5000', accessories='2000', down_payment='20000', annual_rate='23', months=36)
    path = '/api/v1/mobile/finance/economics/insights/preview'
    response = client.post(path, params={'asset_id': own.id}, json={'loan': terms})
    assert response.status_code == 200
    assert response.json()['data']['loan_estimate'] == calculate(LoanTerms(**terms))
    assert db.get(FinanceAsset, own.id).mapping == {}
    assert client.post(path, params={'asset_id': other.id}, json={'loan': terms}).status_code == 403
    assert client.post(path, params={'asset_id': own.id}, json={'loan': {**terms, 'months': 0}}).status_code == 422


def test_battery_checks_current_driver_scope_before_upstream(mobile, monkeypatch):
    from app.routers import soc5
    client, db, user, own, other = mobile
    calls = []
    def upstream(path, params, body=None):
        calls.append(params); return {'status': 'unsupported', 'reason': 'Missing qualified profile', 'forecasts': [], 'measurements': []}
    monkeypatch.setattr(soc5, 'internal', upstream)
    path = '/api/v1/mobile/finance/economics/insights/battery'
    assert client.get(path, params={'asset_id': other.id}).status_code == 403
    assert not calls
    response = client.get(path, params={'asset_id': own.id})
    assert response.status_code == 200
    assert response.json()['data']['status'] == 'unsupported'
    assert calls[0] == {'tenant': own.partner_id, 'vehicle': own.id, 'comparison': 'false'}


def test_export_is_scoped_and_revocation_is_enforced(mobile):
    client, db, user, own, other = mobile
    path = '/api/v1/mobile/finance/economics/insights/export.csv'
    response = client.get(path, params={'asset_id': own.id})
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('text/csv')
    assert other.id not in response.text
    own.operational_driver_id = None; db.commit()
    assert client.get(path, params={'asset_id': own.id}).status_code == 403
