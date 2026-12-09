from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException

from app.models import User
from app.models.finance import FinancePartner, FinanceMembership, FinanceAsset
from app.services.finance_reports import configure_subscription, deliver_due


@pytest.fixture
def report_env(db_session, monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("FINANCE_ENABLED", "true")
    get_settings.cache_clear()
    db = db_session
    user = User(email="member@example.test", full_name="Member", role="finance_partner")
    partner = FinancePartner(name="Own company")
    db.add_all([user, partner])
    db.flush()
    membership = FinanceMembership(user_id=user.id, partner_id=partner.id)
    db.add_all([membership, FinanceAsset(partner_id=partner.id, source="x", external_asset_id="masked")])
    db.commit()
    yield db, user, partner, membership
    get_settings.cache_clear()


def test_email_requires_opt_in_and_live_membership_and_retries_same_identity(report_env):
    db, user, partner, member = report_env
    now = datetime(2026, 12, 9, 6)
    sent = []
    def sender(payload, key):
        sent.append((payload, key))
        return {"email_status": "sent", "message_id": "provider-id"}
    assert deliver_due(db, now=now, sender=sender) == []
    configure_subscription(db, user, partner.id, True, "daily")
    db.commit()
    result = deliver_due(db, now=now, sender=sender)
    assert result[0]["status"] == "sent"
    assert sent[0][0]["to"] == [user.email]
    assert "household" not in sent[0][0]["text"]
    assert deliver_due(db, now=now, sender=sender) == []
    member.is_active = False
    db.commit()
    assert deliver_due(db, now=now+timedelta(days=1), sender=sender) == []


def test_email_failure_retry_optout_and_no_arbitrary_recipient(report_env):
    db, user, partner, _ = report_env
    configure_subscription(db, user, partner.id, True, "weekly")
    db.commit()
    calls = []
    def sender(payload, key):
        calls.append(key)
        return {"email_status": "send_failed"} if len(calls) == 1 else {"email_status": "sent"}
    now = datetime(2026, 12, 9, 6)
    assert deliver_due(db, now=now, sender=sender)[0]["status"] == "retry"
    assert deliver_due(db, now=now+timedelta(minutes=16), sender=sender)[0]["status"] == "sent"
    assert calls[0] == calls[1]
    configure_subscription(db, user, partner.id, False, "weekly")
    db.commit()
    assert deliver_due(db, now=now+timedelta(days=7), sender=sender) == []
    with pytest.raises(HTTPException):
        configure_subscription(db, user, "another-partner", True, "daily")
