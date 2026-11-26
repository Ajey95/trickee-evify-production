import pytest
from fastapi import HTTPException
from app.models import User


def test_partner_membership_is_not_just_a_tag(db_session, monkeypatch):
    from app.models.finance import FinancePartner, FinanceMembership, FinanceAsset
    from app.services.finance_access import require_finance_scope, assert_finance_asset

    monkeypatch.setenv("FINANCE_ENABLED", "true")
    from app.config import get_settings

    get_settings.cache_clear()
    a, b = FinancePartner(name="A"), FinancePartner(name="B")
    user = User(
        email="finance@example.com", full_name="Finance", role="finance_partner"
    )
    db_session.add_all([a, b, user])
    db_session.flush()
    member = FinanceMembership(partner_id=a.id, user_id=user.id)
    asset = FinanceAsset(partner_id=b.id, source="test", external_asset_id="same")
    db_session.add_all([member, asset])
    db_session.commit()
    scope = require_finance_scope(db_session, user, a.id)
    assert scope.partner_id == a.id
    with pytest.raises(HTTPException) as exc:
        assert_finance_asset(db_session, scope, asset.id)
    assert exc.value.status_code == 404
    with pytest.raises(HTTPException):
        require_finance_scope(db_session, user, b.id)
    a.is_active = False
    db_session.commit()
    with pytest.raises(HTTPException):
        require_finance_scope(db_session, user, a.id)
    a.is_active = True
    member.is_active = False
    db_session.commit()
    with pytest.raises(HTTPException):
        require_finance_scope(db_session, user, a.id)
    member.is_active = True
    user.role = "fleet_operator"
    db_session.commit()
    with pytest.raises(HTTPException):
        require_finance_scope(db_session, user, a.id)
    get_settings.cache_clear()


def test_google_identity_does_not_grant_workspace_access(db_session, monkeypatch):
    from app.services import auth

    payload = {
        "sub": "google-identity",
        "email": "pending@example.com",
        "app_metadata": {"provider": "google", "providers": ["google"]},
        "amr": [{"method": "oauth", "provider": "google"}],
    }
    monkeypatch.setattr(auth, "_decode_supabase_token", lambda *_: payload)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(token="verified-in-test", db=db_session)
    assert exc.value.status_code == 403
    from app.models import AccessRequest

    assert (
        db_session.query(AccessRequest).filter_by(email=payload["email"]).one().status
        == "pending"
    )


def test_finance_password_session_is_denied(db_session, monkeypatch):
    from app.services import auth

    user = User(
        email="approved@example.com",
        full_name="Approved",
        role="finance_partner",
        supabase_user_id="sid",
    )
    db_session.add(user)
    db_session.commit()
    payload = {"sub": "sid", "email": user.email, "app_metadata": {"provider": "email"}}
    monkeypatch.setattr(auth, "_decode_supabase_token", lambda *_: payload)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(token="verified-in-test", db=db_session)
    assert exc.value.status_code == 403
