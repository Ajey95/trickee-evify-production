"""Opt-in portfolio digests to the current member's own approved account email."""
import hashlib
import copy
from uuid import uuid5,NAMESPACE_URL
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text,and_,or_

from app.config import get_settings
from app.models import User
from app.models.finance import (FinancePartner, FinanceMembership, FinanceAsset,
                                FinanceReportSubscription, FinanceReportDelivery,FinanceIngestBatch)
from app.services.finance_access import require_finance_scope, fleet_partner_allowed
from app.services.audit import record_security_event
from app.services.finance_mail_transport import configured,send_gmail


def configure_subscription(db, user, partner_id, enabled, cadence):
    require_finance_scope(db, user, partner_id)
    if user.role not in {"finance_partner", "fleet_operator"} or cadence not in {"daily", "weekly"}:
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
                recipient="Your approved account email", provider_configured=None,sender_readiness="unknown",
                scheduling="Delivered by the finance report worker; no emails are sent by this settings request")


def _digest_payload(db,user,partner,begin,end,now):
    count = db.query(FinanceAsset).filter_by(partner_id=partner.id, data_tag="finance").count()
    from app.services.oem_analytics import portfolio_history
    from app.services.finance_access import FinanceScope
    history = portfolio_history(db, FinanceScope(user.id, partner.id), begin, end)
    observed = "Unavailable" if history["distance_km"] is None else f"{history['distance_km']:.2f} km"
    from app.services.finance_emi import attention
    payments=attention(db,partner.id,cutoff=now.replace(tzinfo=timezone.utc))
    payment_note=(f"Repayment attention for {payments['reporting_date']}: recorded overdue {payments['counts']['overdue']}, due today {payments['counts']['due_today']}, next 7 days {payments['counts']['due_soon']}, needs verification {payments['counts']['verification']}. Statement as of {payments['source_as_of']}.\n" if payments["revision"] else "No repayment statement supplied; overdue status is not established.\n")
    urgent=sorted((r for r in payments.get('records',[]) if r['kind'] in {'overdue','due_today','due_soon','verification'}),key=lambda r:({'overdue':0,'due_today':1,'verification':2,'due_soon':3}[r['kind']],r['due_date']))[:5]
    for record in urgent:
        value=f"{record['currency']} {record['outstanding']}" if record.get('outstanding') is not None else 'Amount needs verification'
        payment_note+=f"Account {record['account_ref']}: {record['kind'].replace('_',' ')}, {value}, due {record['due_date']}. {record.get('suggestion') or 'Review the account and confirm the next step'}.\n"
    payload = dict(to=[user.email], subject=f"Trickee portfolio digest · {end.isoformat()}",
        text=f"{partner.name}\nReporting dates: {begin.isoformat()} to {end.isoformat()} ({partner.timezone}).\n"
             f"Authorised financed assets: {count}.\n"
             f"Eligible observed distance: {observed}; contributing vehicles {history['eligible_assets']}/{history['total_assets']}.\n"
             f"Evidence items requiring review: {len(history['attention'])}. Coverage is partial, not confirmed workdays.\n"
             +payment_note+"Review activity, quality issues and permitted shared summaries in your signed-in finance workspace.\n"
             "Missing earnings or consent remain unavailable. Historical telemetry is not current vehicle safety evidence.\n"
             f"Open https://www.trickee.co.in/finance?partner_id={partner.id}&start={begin}&end={end} to download the current scoped CSV/report.\n"
             "Turn off automatic email in Finance report settings.")
    return payload


def preview_digest(db,user,partner_id,cadence,*,now=None):
    require_finance_scope(db,user,partner_id)
    if user.role not in {'finance_partner','fleet_operator'} or cadence not in {'daily','weekly'}:
        raise HTTPException(403,'Finance members preview their own approved email')
    now=now or datetime.utcnow();partner=db.get(FinancePartner,partner_id)
    today=now.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date()
    end=today-timedelta(days=1 if cadence=='daily' else today.weekday()+1)
    begin=end-timedelta(days=0 if cadence=='daily' else 6)
    payload=_digest_payload(db,user,partner,begin,end,now)
    return dict(**payload,preview_only=True,period_start=str(begin),period_end=str(end),timezone=partner.timezone)


def delivery_history(db,user,partner_id):
    require_finance_scope(db,user,partner_id)
    if user.role not in {'finance_partner','fleet_operator'}:raise HTTPException(403,'Finance members view their own email history')
    if db.get_bind().dialect.name=='postgresql' and db.info.get('serving_scope'):
        return db.scalar(text('SELECT serving_report_deliveries(:partner)'),{'partner':partner_id}) or []
    rows=db.query(FinanceReportDelivery).filter_by(partner_id=partner_id,user_id=user.id).order_by(FinanceReportDelivery.first_attempt_at.desc()).limit(30).all()
    return [dict(period=r.period_key,status=r.status,attempts=r.attempts,first_attempt_at=r.first_attempt_at.isoformat()+'Z',retry_after=r.retry_after.isoformat()+'Z' if r.status=='retry' else None) for r in rows]


def send_digest(payload, key):
    settings = get_settings()
    if not configured(settings):
        return {"email_status": "not_configured"}
    if settings.report_email_provider=='gmail':return send_gmail(payload,key,settings)
    try:
        with httpx.Client(timeout=settings.external_api_timeout_seconds) as client:
            response = client.post("https://api.resend.com/emails", json={"from": settings.report_from_email, **payload},
                headers={"Authorization": f"Bearer {settings.resend_api_key}", "Idempotency-Key": key})
            response.raise_for_status()
            return {"email_status": "sent", "message_id": response.json().get("id")}
    except (httpx.HTTPError, ValueError):
        return {"email_status": "send_failed"}


def _candidates(db,partner_id):
    last=None
    while True:
        query=db.query(FinanceReportSubscription.partner_id,FinanceReportSubscription.user_id).filter_by(enabled=True)
        if partner_id:query=query.filter_by(partner_id=partner_id)
        if last:
            query=query.filter(or_(FinanceReportSubscription.partner_id>last[0],and_(FinanceReportSubscription.partner_id==last[0],FinanceReportSubscription.user_id>last[1])))
        page=query.order_by(FinanceReportSubscription.partner_id,FinanceReportSubscription.user_id).limit(100).all()
        if not page:return
        last=tuple(page[-1])
        yield from page


def deliver_due(db, *, now=None, sender=None, limit=100, partner_id=None):
    now = now or datetime.utcnow()
    if sender is None:
        settings = get_settings()
        if not settings.finance_enabled or not configured(settings):
            return [{"status": "unconfigured"}]
        sender = send_digest
    if not 1<=limit<=100:raise ValueError('One worker attempts at most 100 reports')
    results = []
    for partner_id, user_id in _candidates(db,partner_id):
        if len(results)>=limit:break
        sub = db.query(FinanceReportSubscription).filter_by(partner_id=partner_id, user_id=user_id, enabled=True).populate_existing().first()
        partner = db.get(FinancePartner, partner_id, populate_existing=True)
        user = db.query(User.id,User.email,User.role,User.is_active,User.deleted_at,User.fleet_id).filter_by(id=user_id).first()
        member = db.query(FinanceMembership).filter_by(partner_id=partner_id, user_id=user_id, is_active=True).first()
        if not sub or not partner or not partner.is_active or not user or not user.is_active or user.deleted_at or user.role not in {"finance_partner", "fleet_operator"} or not (member or fleet_partner_allowed(db,user,partner_id)):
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
        settings=get_settings()
        existing=row is not None
        previous_status=row.status if existing else None
        if row is None:
            row = FinanceReportDelivery(partner_id=partner_id, user_id=user_id, period_key=period,
                provider_key=hashlib.sha256(f"{partner_id}:{user_id}:{period}".encode()).hexdigest(),
                first_attempt_at=now, attempts=0)
            db.add(row)
        row.status, row.retry_after = "pending", now+timedelta(minutes=15)
        row.attempts += 1
        key = row.provider_key
        snapshot_id=str(uuid5(NAMESPACE_URL,'finance-report-payload:'+key))
        snapshot=db.get(FinanceIngestBatch,snapshot_id)
        # An old or changed transport cannot safely inherit another provider's retry identity.
        if existing and (snapshot is None or snapshot.summary.get('provider')!=settings.report_email_provider or snapshot.summary.get('sender')!=settings.report_from_email or (snapshot.summary.get('provider')=='gmail' and previous_status=='pending')):
            row.status='review_required';db.commit();results.append({'status':'review_required'});continue
        if snapshot is None:
            from app.services.finance_ingest import digest
            payload=_digest_payload(db,user,partner,begin,end,now)
            snapshot=FinanceIngestBatch(id=snapshot_id,partner_id=partner_id,source='finance-report-payload',mapping_version='digest-v1',payload_hash=digest(payload),imported_by=user_id,summary={'period':period,'recipient_user_id':user_id,'payload':payload,'provider':settings.report_email_provider,'sender':settings.report_from_email})
            db.add(snapshot)
        else:payload=copy.deepcopy(snapshot.summary['payload'])
        db.commit()
        # Recheck after the durable claim: a queued digest cannot survive revocation.
        db.expire_all()
        fresh = db.get(FinanceReportSubscription, (partner_id, user_id))
        current = db.query(User.id,User.email,User.role,User.is_active,User.deleted_at,User.fleet_id).filter_by(id=user_id).first()
        active_partner = db.get(FinancePartner, partner_id)
        permitted = db.query(FinanceMembership).filter_by(partner_id=partner_id, user_id=user_id, is_active=True).first()
        if not fresh or not fresh.enabled or not current or not current.is_active or current.deleted_at or current.role not in {"finance_partner","fleet_operator"} or not active_partner or not active_partner.is_active or not (permitted or fleet_partner_allowed(db,current,partner_id)):
            db.rollback()
            continue
        if payload['to']!=[current.email]:
            row=db.get(FinanceReportDelivery,(partner_id,user_id,period));row.status='review_required';db.commit()
            results.append({'status':'review_required'});continue
        response = sender(payload, key)
        row = db.get(FinanceReportDelivery, (partner_id, user_id, period))
        row.status = "sent" if response.get("email_status") == "sent" else "review_required" if response.get('email_status')=='review_required' else "retry"
        db.commit()
        results.append({"status": row.status})
    return results
