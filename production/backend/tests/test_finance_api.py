from datetime import datetime
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.database import get_db
from app.services.auth import get_current_user
from app.models import User, AccessRequest
from app.models.finance import FinancePartner, FinanceMembership, FinanceAsset


@pytest.fixture
def db_session():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from app.database import Base

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, autoflush=False)() as session:
        yield session
    engine.dispose()


@pytest.fixture
def setup(db_session, monkeypatch):
    monkeypatch.setenv("FINANCE_ENABLED", "true")
    from app.config import get_settings

    get_settings.cache_clear()
    from app.routers.finance import router, admin_router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    p, q = FinancePartner(name="A"), FinancePartner(name="B")
    user = User(email="viewer@test.com", full_name="Viewer", role="finance_partner")
    admin = User(email="admin@test.com", full_name="Admin", role="trickee_admin")
    db_session.add_all([p, q, user, admin])
    db_session.flush()
    member = FinanceMembership(partner_id=p.id, user_id=user.id)
    a, b = (
        FinanceAsset(partner_id=p.id, source="test", external_asset_id="EV1"),
        FinanceAsset(partner_id=q.id, source="test", external_asset_id="EV1"),
    )
    db_session.add_all([member, a, b])
    db_session.commit()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_user] = lambda: user
    yield TestClient(app), db_session, user, admin, p, q, a, b, member, app
    get_settings.cache_clear()


def test_loan_estimate_is_scoped_validated_and_does_not_write_records(setup):
    client, db, user, admin, p, q, a, b, member, app = setup
    from app.models.finance import FinanceIngestBatch
    body = dict(ex_showroom='100000', insurance='0', registration_other='0', accessories='0',
                down_payment='0', annual_rate='23', months=36)
    before = db.query(FinanceIngestBatch).count()
    response = client.post('/api/v1/finance/dealer/loan-estimate', params={'partner_id': p.id, 'asset_id': a.id}, json=body)
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert response.json()['data']['terms']['annual_rate'] == '23'
    assert len(response.json()['data']['schedule']) == 36
    assert db.query(FinanceIngestBatch).count() == before
    assert client.post('/api/v1/finance/dealer/loan-estimate', params={'partner_id': p.id, 'asset_id': b.id}, json=body).status_code == 404
    assert client.post('/api/v1/finance/dealer/loan-estimate', params={'partner_id': q.id, 'asset_id': b.id}, json=body).status_code == 403
    assert client.post('/api/v1/finance/dealer/loan-estimate', params={'partner_id': p.id, 'asset_id': a.id}, json={**body, 'down_payment': '100001'}).status_code == 422


def test_insurance_estimate_respects_asset_scope_and_does_not_invent_a_live_policy(setup):
    client, db, user, admin, p, q, a, b, member, app = setup
    body=dict(insured_value='100000',own_damage_rate='3',third_party='5000',personal_accident='1000',add_ons='500',effective_on='2026-12-10')
    endpoint='/api/v1/finance/dealer/insurance-estimate'
    assert client.post(endpoint,params={'partner_id':p.id,'asset_id':b.id},json=body).status_code==404
    assert client.post(endpoint,params={'partner_id':q.id,'asset_id':b.id},json=body).status_code==403
    assert client.post(endpoint,params={'partner_id':p.id,'asset_id':a.id},json=body).status_code==422
    assert client.post(endpoint,params={'partner_id':p.id,'asset_id':a.id},json={**body,'driving_score':100}).status_code==422


def test_api_portfolio_and_detail_do_not_leak(setup):
    client, db, user, admin, p, q, a, b, member, app = setup
    response = client.get("/api/v1/finance/portfolio", params={"partner_id": p.id})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert [x["id"] for x in response.json()["data"]["assets"]] == [a.id]
    assert (
        client.get(
            f"/api/v1/finance/assets/{b.id}", params={"partner_id": p.id}
        ).status_code
        == 404
    )
    assert (
        client.get("/api/v1/finance/portfolio", params={"partner_id": q.id}).status_code
        == 403
    )
    member.is_active = False
    db.commit()
    assert (
        client.get("/api/v1/finance/portfolio", params={"partner_id": p.id}).status_code
        == 403
    )


def test_finance_viewer_cannot_import(setup):
    client, db, user, admin, p, *_ = setup
    response = client.post(
        "/api/v1/admin/finance/imports/preview",
        json={"partner_id": p.id, "source": "test", "records": [{"asset_id": "EV1"}]},
    )
    assert response.status_code == 403


def test_dealer_summary_and_account_export_stay_in_tenant_scope(setup):
    client,db,user,admin,p,q,a,b,member,app=setup
    assert client.get('/api/v1/finance/dealer',params={'partner_id':p.id}).status_code==200
    assert client.get('/api/v1/finance/dealer',params={'partner_id':q.id}).status_code==403
    assert client.get('/api/v1/finance/dealer',params={'partner_id':p.id,'asset_id':b.id}).status_code==404
    assert client.get('/api/v1/finance/emi/export.csv',params={'partner_id':p.id,'asset_id':b.id}).status_code==404
    member.is_active=False;db.commit()
    assert client.get('/api/v1/finance/dealer',params={'partner_id':p.id}).status_code==403


def test_oem_reports_and_subscriptions_remain_in_current_member_scope(setup):
    client, db, user, admin, partner, other, own, foreign, member, app = setup
    params={"partner_id":partner.id,"start":"2026-11-01","end":"2026-11-30"}
    summary=client.get("/api/v1/finance/oems",params=params)
    assert summary.status_code==200
    assert summary.json()["data"]["total_assets"]==1
    for format in ("csv","json"):
        report=client.get(f"/api/v1/finance/reports/showcase.{format}",params=params)
        assert report.status_code==200 and report.headers["cache-control"]=="no-store"
        if format=="json":
            assert [row["id"] for row in report.json()["assets"]]==[own.id]
    preference={"partner_id":partner.id,"enabled":True,"cadence":"daily"}
    assert client.put("/api/v1/finance/reports/subscription",json={**preference,"recipient":"outside@example.test"}).status_code==422
    assert client.put("/api/v1/finance/reports/subscription",json=preference).status_code==200
    member.is_active=False;db.commit()
    assert client.get("/api/v1/finance/reports/showcase.csv",params=params).status_code==403
    assert client.put("/api/v1/finance/reports/subscription",json=preference).status_code==403
def test_admin_can_approve_google_identity_and_assign_partner(setup):
    client, db, user, admin, p, q, a, b, member, app = setup
    app.dependency_overrides[get_current_user] = lambda: admin
    pending = AccessRequest(
        email="new@example.com",
        full_name="New",
        requested_role="finance_partner",
        supabase_user_id="verified-google-id",
    )
    db.add(pending)
    db.commit()
    response = client.post(
        f"/api/v1/admin/finance/access-requests/{pending.id}/approve",
        json={"partner_id": p.id},
    )
    assert response.status_code == 200
    approved = db.query(User).filter_by(email=pending.email).one()
    assert (
        approved.role == "finance_partner"
        and approved.driver_id is None
        and approved.fleet_id is None
    )
    assert (
        db.query(FinanceMembership)
        .filter_by(user_id=approved.id, partner_id=p.id, is_active=True)
        .one()
    )
    assert pending.status == "approved"


def test_export_allowlists_and_escapes_source_identifiers(setup):
    client, db, user, admin, p, q, a, b, member, app = setup
    a.label = "=EVIL()"
    db.commit()
    r = client.get("/api/v1/finance/export.csv", params={"partner_id": p.id})
    assert r.status_code == 200 and "'=EVIL()" in r.text
    assert b.id not in r.text


def test_insurance_requires_rules_and_approval(setup):
    from app.services.finance_insurance import payment_summary
    from app.models.finance import FinanceInsurancePlan, FinanceInsuranceDecision

    client, db, user, admin, p, q, a, b, member, app = setup
    plan = FinanceInsurancePlan(
        partner_id=p.id,
        asset_id=a.id,
        policy_reference="P1",
        insurer="Test",
        loan_monthly=4000,
        premium=600,
        effective_at=datetime(2026, 1, 1),
        source_reference="doc1",
    )
    db.add(plan)
    db.flush()
    db.add(
        FinanceInsuranceDecision(
            partner_id=p.id,
            asset_id=a.id,
            plan_id=plan.id,
            approved_premium=500,
            effective_at=datetime(2026, 12, 1),
            evidence_reference="insurer-letter",
            recorded_by=admin.id,
        )
    )
    db.commit()
    assert payment_summary(db, plan, datetime(2026, 11, 26))["monthly_total"] == 4600
    assert payment_summary(db, plan, datetime(2026, 12, 2))["monthly_total"] == 4500


def test_admin_read_commits_explicit_partner_audit(setup):
    client, db, user, admin, p, q, a, b, member, app = setup
    app.dependency_overrides[get_current_user] = lambda: admin
    response = client.get(
        f"/api/v1/finance/assets/{a.id}/insurance", params={"partner_id": p.id}
    )
    assert response.status_code == 200
    assert not db.in_transaction()


def test_daily_breakdown_and_download_reject_foreign_asset_and_revocation(setup):
    client,db,user,admin,p,q,a,b,member,app=setup
    for path in ('/dealer/day','/dealer/day.csv'):
        assert client.get('/api/v1/finance'+path,params={'partner_id':p.id,'asset_id':b.id,'local_date':'2026-12-09'}).status_code==404
        assert client.get('/api/v1/finance'+path,params={'partner_id':q.id,'asset_id':b.id,'local_date':'2026-12-09'}).status_code==403
    member.is_active=False;db.commit()
    assert client.get('/api/v1/finance/dealer/day',params={'partner_id':p.id,'asset_id':a.id,'local_date':'2026-12-09'}).status_code==403
