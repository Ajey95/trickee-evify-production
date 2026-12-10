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


def test_preview_and_history_are_current_member_scoped_and_preview_never_sends(report_env):
    from app.services.finance_reports import preview_digest,delivery_history
    from app.models.finance import FinanceReportDelivery,FinanceReportSubscription
    db,user,partner,member=report_env
    preview=preview_digest(db,user,partner.id,'daily',now=datetime(2026,12,10,7))
    assert preview['subject'].endswith('2026-12-09') and preview['preview_only']
    assert preview['to']==[user.email] and 'finance?' in preview['text']
    assert db.query(FinanceReportDelivery).count()==0 and db.query(FinanceReportSubscription).count()==0
    assert delivery_history(db,user,partner.id)==[]
    configure_subscription(db,user,partner.id,True,'daily');db.commit()
    deliver_due(db,now=datetime(2026,12,10,7),sender=lambda payload,key:{'email_status':'sent'})
    history=delivery_history(db,user,partner.id)
    assert len(history)==1 and history[0]['status']=='sent' and 'provider_key' not in history[0]
    member.is_active=False;db.commit()
    with pytest.raises(HTTPException):preview_digest(db,user,partner.id,'daily')
    with pytest.raises(HTTPException):delivery_history(db,user,partner.id)


def test_retry_reuses_the_frozen_payload_when_company_data_changes(report_env):
    db,user,partner,_=report_env
    configure_subscription(db,user,partner.id,True,'daily');db.commit();calls=[]
    def sender(payload,key):
        import copy
        calls.append((copy.deepcopy(payload),key))
        return {'email_status':'send_failed'} if len(calls)==1 else {'email_status':'sent'}
    now=datetime(2026,12,10,7)
    deliver_due(db,now=now,sender=sender)
    db.add(FinanceAsset(partner_id=partner.id,source='new-feed',external_asset_id='new-account'));db.commit()
    deliver_due(db,now=now+timedelta(minutes=16),sender=sender)
    assert calls[0]==calls[1]


def test_gmail_claim_without_acknowledgement_requires_review_after_worker_restart(report_env,monkeypatch):
    from app.config import get_settings
    from app.models.finance import FinanceReportDelivery
    db,user,partner,_=report_env;configure_subscription(db,user,partner.id,True,'daily');db.commit()
    monkeypatch.setattr(get_settings(),'report_email_provider','gmail')
    now=datetime(2026,12,10,7)
    db.add(FinanceReportDelivery(partner_id=partner.id,user_id=user.id,period_key='daily:2026-12-09',provider_key='fixed-provider-key',status='pending',attempts=1,first_attempt_at=now-timedelta(hours=1),retry_after=now-timedelta(minutes=1)));db.commit()
    calls=[]
    result=deliver_due(db,now=now,sender=lambda payload,key:calls.append(payload))
    assert result==[{'status':'review_required'}] and calls==[]


def test_email_preview_explains_urgent_accounts_with_amount_date_and_action(report_env,monkeypatch):
    from app.services.finance_reports import preview_digest
    db,user,partner,_=report_env
    monkeypatch.setattr('app.services.finance_emi.attention',lambda *args,**kwargs:dict(revision='statement',reporting_date='2026-12-10',source_as_of='2026-12-10',counts=dict(overdue=1,due_today=0,due_soon=0,verification=0),records=[dict(account_ref='TF-1001',currency='INR',outstanding='250.00',due_date='2026-12-08',kind='overdue',suggestion='Confirm repayment date with the account owner')]))
    result=preview_digest(db,user,partner.id,'daily',now=datetime(2026,12,10,7))
    assert 'TF-1001' in result['text'] and 'INR 250.00' in result['text'] and '2026-12-08' in result['text']
    assert 'Confirm repayment date' in result['text']
