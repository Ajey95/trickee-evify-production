"""Opt-in portfolio digests to the current member's own approved account email."""
import hashlib
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text

from app.config import get_settings
from app.models import User
from app.models.finance import (FinancePartner, FinanceMembership, FinanceAsset,
                                FinanceReportSubscription, FinanceReportDelivery)
from app.services.finance_access import require_finance_scope
from app.services.audit import record_security_event


def configure_subscription(db, user, partner_id, enabled, cadence):
    require_finance_scope(db, user, partner_id)
    if user.role != "finance_partner" or cadence not in {"daily", "weekly"}:
        raise HTTPException(422, "A finance member and daily or weekly cadence are required")
    row = db.query(FinanceReportSubscription).filter_by(partner_id=partner_id, user_id=user.id).with_for_update().first()
    if row is None:
        try:
            with db.begin_nested():
                row = FinanceReportSubscription(partner_id=partner_id, user_id=user.id)
                db.add(row)
                db.flush()
        except IntegrityError:
            row = db.query(FinanceReportSubscription).filter_by(partner_id=partner_id, user_id=user.id).with_for_update().one()
    row.enabled, row.cadence, row.updated_at = enabled, cadence, datetime.utcnow()
    record_security_event(db, event_type="finance_report_subscription", user=user,
                          metadata={"partner_id": partner_id, "enabled": enabled, "cadence": cadence})
    return row


def subscription_view(db, user, partner_id):
    require_finance_scope(db, user, partner_id)
    row = db.get(FinanceReportSubscription, (partner_id, user.id))
    settings = get_settings()
    return dict(enabled=bool(row and row.enabled), cadence=row.cadence if row else "weekly",
                recipient="Your approved account email", provider_configured=bool(settings.resend_api_key and settings.report_from_email),
                scheduling="Delivered by the finance report worker; no emails are sent by this settings request")


def send_digest(payload, key):
    settings = get_settings()
    if not settings.resend_api_key or not settings.report_from_email:
        return {"email_status": "not_configured"}
    try:
        with httpx.Client(timeout=settings.external_api_timeout_seconds) as client:
            response = client.post("https://api.resend.com/emails", json={"from": settings.report_from_email, **payload},
                headers={"Authorization": f"Bearer {settings.resend_api_key}", "Idempotency-Key": key})
            response.raise_for_status()
            return {"email_status": "sent", "message_id": response.json().get("id")}
    except (httpx.HTTPError, ValueError):
        return {"email_status": "send_failed"}


def deliver_due(db, *, now=None, sender=None, limit=100, partner_id=None):
    now = now or datetime.utcnow()
    if sender is None:
        settings = get_settings()
        if not settings.finance_enabled or not settings.resend_api_key or not settings.report_from_email:
            return [{"status": "unconfigured"}]
        sender = send_digest
    candidates_query = db.query(FinanceReportSubscription.partner_id, FinanceReportSubscription.user_id).filter_by(enabled=True)
    if partner_id:
        candidates_query=candidates_query.filter_by(partner_id=partner_id)
    # shortcut: one pilot batch has at most 100 subscribers; add keyset paging before that limit is exceeded.
    candidates = candidates_query.order_by(FinanceReportSubscription.partner_id, FinanceReportSubscription.user_id).limit(min(limit, 100)).all()
    results = []
    for partner_id, user_id in candidates:
        sub = db.query(FinanceReportSubscription).filter_by(partner_id=partner_id, user_id=user_id, enabled=True).populate_existing().first()
        partner = db.get(FinancePartner, partner_id, populate_existing=True)
        user = db.query(User.id,User.email,User.role,User.is_active,User.deleted_at).filter_by(id=user_id).first()
        member = db.query(FinanceMembership).filter_by(partner_id=partner_id, user_id=user_id, is_active=True).first()
        if not sub or not partner or not partner.is_active or not user or not user.is_active or user.deleted_at or user.role != "finance_partner" or not member:
            db.rollback()
            continue
        today = now.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date()
        end = today-timedelta(days=1 if sub.cadence == "daily" else today.weekday()+1)
        begin = end-timedelta(days=0 if sub.cadence == "daily" else 6)
        period = f"{sub.cadence}:{end.isoformat()}"
        if db.get_bind().dialect.name=="postgresql" and not db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtextextended(:key,0))"),{"key":f"finance-digest:{partner_id}:{user_id}:{period}"}):
            db.rollback()
            continue
        row = db.get(FinanceReportDelivery, (partner_id, user_id, period))
        if row and (row.status in {"sent", "review_required"} or row.retry_after > now):
            db.rollback()
            continue
        if row and (now-row.first_attempt_at >= timedelta(hours=23) or row.attempts >= 3):
            row.status = "review_required"
            db.commit()
            results.append({"status": "review_required"})
            continue
        if row is None:
            row = FinanceReportDelivery(partner_id=partner_id, user_id=user_id, period_key=period,
                provider_key=hashlib.sha256(f"{partner_id}:{user_id}:{period}".encode()).hexdigest(),
                first_attempt_at=now, attempts=0)
            db.add(row)
        row.status, row.retry_after = "pending", now+timedelta(minutes=15)
        row.attempts += 1
        key = row.provider_key
        count = db.query(FinanceAsset).filter_by(partner_id=partner_id, data_tag="finance").count()
        from app.services.oem_analytics import portfolio_history
        from app.services.finance_access import FinanceScope
        history = portfolio_history(db, FinanceScope(user_id, partner_id), begin, end)
        observed = "Unavailable" if history["distance_km"] is None else f"{history['distance_km']:.2f} km"
        from app.services.finance_emi import attention
        payments=attention(db,partner_id,cutoff=now.replace(tzinfo=timezone.utc))
        payment_note=(f"Repayment attention for {payments['reporting_date']}: recorded overdue {payments['counts']['overdue']}, due today {payments['counts']['due_today']}, next 7 days {payments['counts']['due_soon']}, needs verification {payments['counts']['verification']}. Statement as of {payments['source_as_of']}.\n" if payments["revision"] else "No repayment statement supplied; overdue status is not established.\n")
        payload = dict(to=[user.email], subject=f"Trickee portfolio digest · {end.isoformat()}",
            text=f"{partner.name}\nReporting dates: {begin.isoformat()} to {end.isoformat()} ({partner.timezone}).\n"
                 f"Authorised financed assets: {count}.\n"
                 f"Eligible observed distance: {observed}; contributing vehicles {history['eligible_assets']}/{history['total_assets']}.\n"
                 f"Evidence items requiring review: {len(history['attention'])}. Coverage is partial, not confirmed workdays.\n"
                 +payment_note+"Review activity, quality issues and permitted shared summaries in your signed-in finance workspace.\n"
                 "Missing earnings or consent remain unavailable. Historical telemetry is not current vehicle safety evidence.\n"
                 f"Open https://www.trickee.co.in/finance?partner_id={partner_id}&start={begin}&end={end} to download the current scoped CSV/report.\n"
                 "Turn off automatic email in Finance report settings.")
        db.commit()
        # Recheck after the durable claim: a queued digest cannot survive revocation.
        db.expire_all()
        fresh = db.get(FinanceReportSubscription, (partner_id, user_id))
        current = db.query(User.id,User.email,User.role,User.is_active,User.deleted_at).filter_by(id=user_id).first()
        active_partner = db.get(FinancePartner, partner_id)
        permitted = db.query(FinanceMembership).filter_by(partner_id=partner_id, user_id=user_id, is_active=True).first()
        if not fresh or not fresh.enabled or not current or not current.is_active or current.deleted_at or current.role != "finance_partner" or not active_partner or not active_partner.is_active or not permitted:
            db.rollback()
            continue
        payload["to"] = [current.email]
        response = sender(payload, key)
        row = db.get(FinanceReportDelivery, (partner_id, user_id, period))
        row.status = "sent" if response.get("email_status") == "sent" else "retry"
        db.commit()
        results.append({"status": row.status})
    return results
