"""Approved-account email challenges; no plaintext code, signup or permission changes."""
import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta
from email.utils import parseaddr

import httpx
from fastapi import HTTPException
from sqlalchemy import case, delete, func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.config import get_settings
from app.models import EmailOtpChallenge, EmailOtpRateLimit, User
from app.services.account_policy import email_otp_eligible
from app.services.audit import record_security_event

logger = logging.getLogger(__name__)
LIFETIME_SECONDS = 600
RESEND_SECONDS = 60
MAX_ATTEMPTS = 5
INVALID_CODE = 'That code is invalid or expired. Request a new code.'


def _digest(purpose, value):
    key = hmac.new(get_settings().secret_key.encode(), b'trickee-email-otp-v1', hashlib.sha256).digest()
    return hmac.new(key, (purpose + ':' + value).encode(), hashlib.sha256).hexdigest()


def _insert(db, model):
    return (pg_insert if db.get_bind().dialect.name == 'postgresql' else sqlite_insert)(model)


def _available():
    settings = get_settings()
    sender = settings.email_otp_from_email or settings.report_from_email
    if not settings.email_otp_enabled or not settings.resend_api_key or '@' not in parseaddr(sender or '')[1]:
        raise HTTPException(503, 'Email sign-in is temporarily unavailable. Google sign-in is still available.')


def _rate(db, key, limit, seconds, now):
    bucket = EmailOtpRateLimit
    expired = bucket.resets_at <= now
    statement = _insert(db, bucket).values(key=key, hits=1, resets_at=now + timedelta(seconds=seconds))
    statement = statement.on_conflict_do_update(index_elements=['key'], set_={
        'hits': case((expired, 1), else_=bucket.hits + 1),
        'resets_at': case((expired, now + timedelta(seconds=seconds)), else_=bucket.resets_at),
    }).returning(bucket.hits, bucket.resets_at)
    hits, reset = db.execute(statement).one()
    if hits > limit:
        db.commit()
        raise HTTPException(429, 'Too many attempts. Please wait before trying again.',
                            headers={'Retry-After': str(max(1, int((reset - now).total_seconds())))})


def _limits(db, request, email_hash, now, sending):
    # Shared SQL counters fail closed across replicas; never fall back to process memory.
    stale = [row[0] for row in db.query(EmailOtpRateLimit.key)
             .filter(EmailOtpRateLimit.resets_at <= now).order_by(EmailOtpRateLimit.resets_at)
             .limit(100).with_for_update(skip_locked=True)]
    if stale:
        db.execute(delete(EmailOtpRateLimit).where(EmailOtpRateLimit.key.in_(stale), EmailOtpRateLimit.resets_at <= now))
        # Release cleanup locks before taking per-identity quota locks.
        db.commit()
    # ASGI peer identity avoids trusting an arbitrary client-supplied X-Forwarded-For.
    peer = request.client.host if request.client else 'unknown'
    ip_hash = _digest('peer', peer)
    action = 'send' if sending else 'verify'
    _rate(db, action + '-ip:' + ip_hash, 30 if sending else 60, 900, now)
    if sending:
        _rate(db, 'send-hour:' + email_hash, 5, 3600, now)
        _rate(db, 'send-quarter:' + email_hash, 3, 900, now)
        _rate(db, 'send-cooldown:' + email_hash, 1, RESEND_SECONDS, now)
    else:
        _rate(db, 'verify-email:' + email_hash, 10, 900, now)


async def send_code(email, code, challenge_id):
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8, connect=3), trust_env=False) as client:
            response = await client.post('https://api.resend.com/emails', headers={
                'Authorization': 'Bearer ' + settings.resend_api_key,
                'Idempotency-Key': 'email-otp-' + challenge_id,
            }, json={
                'from': settings.email_otp_from_email or settings.report_from_email,
                'to': [email], 'subject': 'Your Trickee sign-in code',
                'text': f'Your Trickee sign-in code is {code}.\n\nIt expires in 10 minutes and can be used once. '
                        'Only the most recently requested code works. Never share this code. '
                        'If you did not request it, you can ignore this email.',
            })
        data = response.json()
        identifier = data.get('id') if isinstance(data, dict) else None
        return response.status_code == 200 and isinstance(identifier, str) and 0 < len(identifier) <= 255
    except (httpx.HTTPError, ValueError):
        return False


async def request_code(db, request, email, *, now=None):
    _available()
    now = now or datetime.utcnow()
    email = str(email).strip().lower()
    tag = _digest('email', email)
    challenge_id = secrets.token_urlsafe(32)
    _limits(db, request, tag, now, True)
    matches = db.query(User).filter(func.lower(User.email) == email).limit(2).all()
    user = matches[0] if len(matches) == 1 else None
    if not email_otp_eligible(user):
        db.commit()
    else:
        code = f'{secrets.randbelow(1_000_000):06d}'
        values = dict(user_id=user.id, challenge_id=challenge_id, email_hash=tag,
                      code_hash=_digest('code', challenge_id + ':' + tag + ':' + code),
                      expires_at=now + timedelta(seconds=LIFETIME_SECONDS), attempts=0, ready=False, used_at=None)
        statement = _insert(db, EmailOtpChallenge).values(**values)
        db.execute(statement.on_conflict_do_update(index_elements=['user_id'], set_={k: v for k, v in values.items() if k != 'user_id'}))
        db.commit()
        accepted = await send_code(email, code, challenge_id)
        if accepted:
            db.execute(update(EmailOtpChallenge).where(EmailOtpChallenge.challenge_id == challenge_id,
                       EmailOtpChallenge.expires_at > now).values(ready=True))
        else:
            logger.error('email_otp_delivery_failed')
        record_security_event(db, event_type='email_otp_requested' if accepted else 'email_otp_delivery_failed',
                              request=request, metadata={'target_user_id': user.id})
        db.commit()
    # The same response is returned for unknown, inactive, restricted and delivery-failed accounts.
    return {'challenge_id': challenge_id, 'expires_in_seconds': LIFETIME_SECONDS,
            'resend_after_seconds': RESEND_SECONDS,
            'message': 'If this email has approved fleet or driver access, a sign-in code will arrive shortly.'}


def verify_code(db, request, email, challenge_id, code, *, now=None):
    _available()
    now = now or datetime.utcnow()
    email = str(email).strip().lower()
    tag = _digest('email', email)
    _limits(db, request, tag, now, False)
    challenge = db.query(EmailOtpChallenge).filter_by(challenge_id=challenge_id, email_hash=tag).first()
    expected = _digest('code', challenge_id + ':' + tag + ':' + code)
    valid = bool(challenge and challenge.ready and challenge.used_at is None and challenge.expires_at > now
                 and challenge.attempts < MAX_ATTEMPTS and hmac.compare_digest(challenge.code_hash, expected))
    user = db.get(User, challenge.user_id) if valid else None
    if valid and (not email_otp_eligible(user) or user.email.lower() != email):
        valid = False
    if valid:
        # Conditional consumption gives exactly one winner even for simultaneous correct requests.
        winner = db.execute(update(EmailOtpChallenge).where(
            EmailOtpChallenge.challenge_id == challenge_id, EmailOtpChallenge.code_hash == expected,
            EmailOtpChallenge.used_at.is_(None), EmailOtpChallenge.ready.is_(True),
            EmailOtpChallenge.expires_at > now, EmailOtpChallenge.attempts < MAX_ATTEMPTS,
        ).values(used_at=now).returning(EmailOtpChallenge.user_id)).scalar_one_or_none()
        if winner:
            return user
    if challenge:
        db.execute(update(EmailOtpChallenge).where(EmailOtpChallenge.challenge_id == challenge_id,
                   EmailOtpChallenge.used_at.is_(None)).values(attempts=EmailOtpChallenge.attempts + 1))
    db.commit()
    raise HTTPException(400, INVALID_CODE)
