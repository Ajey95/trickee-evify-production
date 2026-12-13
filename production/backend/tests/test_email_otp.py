import asyncio
import json
import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import EmailOtpChallenge, EmailOtpRateLimit, Fleet, RefreshSession, SecurityEvent, User
from app.services import email_otp
from app.services.email_otp import send_code as real_send_code

EMAIL = 'viewer@example.com'


@pytest.fixture
def otp(monkeypatch):
    monkeypatch.setenv('SECRET_KEY', 'isolated-email-otp-tests-not-a-production-secret')
    monkeypatch.setenv('EMAIL_OTP_ENABLED', 'true')
    monkeypatch.setenv('AUTH_REQUIRED_PROVIDER', 'google')
    monkeypatch.setenv('LEGACY_AUTH_ENABLED', 'false')
    monkeypatch.setenv('RESEND_API_KEY', 'isolated-fake-mail-key')
    monkeypatch.setenv('EMAIL_OTP_FROM_EMAIL', 'Trickee <login@example.com>')
    monkeypatch.setenv('AUTH_RATE_LIMIT_PER_MINUTE', '100')
    get_settings.cache_clear()
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions.begin() as db:
        db.add(Fleet(id='fleet', name='Isolated fleet', city='Fixture'))
        db.flush()
        db.add(User(id='viewer', email=EMAIL, full_name='Viewer', role='fleet_operator',
                    fleet_id='fleet', auth_provider='google', google_sub='existing-google-identity',
                    access_mode='read_only', capabilities=[], is_active=True))
    def database():
        with sessions() as db:
            yield db
    app.dependency_overrides[get_db] = database
    outbox = []
    async def send(email, code, challenge):
        outbox.append((email, code, challenge))
        return True
    monkeypatch.setattr(email_otp, 'send_code', send)
    monkeypatch.setattr(email_otp.secrets, 'randbelow', lambda _: 7)
    # Keep the pre-existing process-global API limiter separate from other fixtures.
    with TestClient(app, headers={'X-Forwarded-For': 'isolated-otp-' + uuid.uuid4().hex}) as client:
        yield client, sessions, outbox
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def request(client, email=EMAIL):
    return client.post('/api/v1/auth/email-otp/request', json={'email': email})


def verify(client, challenge, code='000007', email=EMAIL):
    return client.post('/api/v1/auth/email-otp/verify', json={
        'email': email, 'challenge_id': challenge, 'code': code,
    })


def test_code_login_is_single_use_and_keeps_permissions_and_google_identity(otp):
    client, sessions, outbox = otp
    response = request(client, ' VIEWER@EXAMPLE.COM ')
    assert response.status_code == 202
    assert response.headers['cache-control'] == 'no-store'
    challenge = response.json()['data']['challenge_id']
    assert outbox == [(EMAIL, '000007', challenge)]
    assert '000007' not in response.text
    with sessions() as db:
        stored = db.get(EmailOtpChallenge, 'viewer')
        assert stored.code_hash != '000007' and len(stored.code_hash) == 64
        assert stored.email_hash != EMAIL
    result = verify(client, challenge)
    assert result.status_code == 200
    data = result.json()['data']
    assert jwt.get_unverified_claims(data['access_token'])['auth_provider'] == 'email_otp'
    assert data['user']['role'] == 'fleet_operator' and data['user']['access_mode'] == 'read_only'
    assert data['user']['fleet_id'] == 'fleet' and data['user']['capabilities'] == []
    assert data['user']['google_sub'] == 'existing-google-identity'
    headers = {'Authorization': 'Bearer ' + data['access_token']}
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 200
    assert client.get('/api/v1/admin/users', headers=headers).status_code == 403
    assert client.post('/api/v1/routes/plan', headers=headers, json={}).status_code == 403
    assert verify(client, challenge).status_code == 400
    with sessions() as db:
        assert db.query(RefreshSession).count() == 1
        assert db.get(User, 'viewer').auth_provider == 'google'
        assert all('000007' not in str(row.event_metadata) for row in db.query(SecurityEvent))


def test_refresh_does_not_relabel_email_session_as_google_and_logout_revokes(otp):
    client, _, _ = otp
    data = verify(client, request(client).json()['data']['challenge_id']).json()['data']
    original = data['refresh_token']
    refreshed = client.post('/api/v1/auth/refresh', json={'refresh_token': original})
    assert refreshed.status_code == 200
    new = refreshed.json()['data']
    assert jwt.get_unverified_claims(new['access_token'])['auth_provider'] == 'email_otp'
    assert client.post('/api/v1/auth/refresh', json={'refresh_token': original}).status_code == 401
    assert client.post('/api/v1/auth/logout', json={'refresh_token': new['refresh_token']}).status_code == 200
    assert client.post('/api/v1/auth/refresh', json={'refresh_token': new['refresh_token']}).status_code == 401


def test_approved_viewer_without_any_google_identity_can_sign_in(otp):
    client, sessions, _ = otp
    with sessions.begin() as db:
        user = db.get(User, 'viewer')
        user.google_sub = None; user.auth_provider = 'supabase'
    response = verify(client, request(client).json()['data']['challenge_id'])
    assert response.status_code == 200
    data = response.json()['data']
    assert data['user']['google_sub'] is None and data['user']['access_mode'] == 'read_only'
    assert client.get('/api/v1/auth/me', headers={'Authorization':'Bearer '+data['access_token']}).status_code == 200
    with sessions() as db: assert db.get(User, 'viewer').auth_provider == 'supabase'


@pytest.mark.parametrize('change', ['inactive', 'deleted', 'admin', 'finance'])
def test_revoked_or_privileged_user_cannot_complete_a_previously_requested_code(otp, change):
    client, sessions, _ = otp
    challenge = request(client).json()['data']['challenge_id']
    with sessions.begin() as db:
        user = db.get(User, 'viewer')
        if change == 'inactive': user.is_active = False
        elif change == 'deleted': user.deleted_at = datetime.utcnow()
        else: user.role = 'trickee_admin' if change == 'admin' else 'finance_partner'
    assert verify(client, challenge).status_code == 400
    with sessions() as db: assert db.query(RefreshSession).count() == 0


def test_unknown_inactive_and_google_only_accounts_get_generic_response_without_email(otp):
    client, sessions, outbox = otp
    with sessions.begin() as db:
        for role in ['trickee_admin', 'finance_partner']:
            db.add(User(email=role+'@example.com', full_name='Fixture', role=role, is_active=True))
        db.add(User(email='inactive@example.com', full_name='Inactive', role='fleet_operator', is_active=False))
    bodies = [request(client, address).json()['data'] for address in [
        'unknown@example.com', 'trickee_admin@example.com', 'finance_partner@example.com', 'inactive@example.com']]
    assert len({body['message'] for body in bodies}) == 1
    assert not outbox
    with sessions() as db:
        assert db.query(User).count() == 4 and db.query(EmailOtpChallenge).count() == 0


def test_five_wrong_attempts_lock_the_code_and_expiry_rejects_correct_codes(otp):
    client, sessions, _ = otp
    challenge = request(client).json()['data']['challenge_id']
    for _ in range(5): assert verify(client, challenge, '000008').status_code == 400
    assert verify(client, challenge).status_code == 400
    with sessions.begin() as db:
        state = db.get(EmailOtpChallenge, 'viewer')
        state.attempts = 0; state.expires_at = datetime.utcnow() - timedelta(seconds=1)
    assert verify(client, challenge).status_code == 400


def test_cooldown_is_shared_and_resend_invalidates_the_old_code(otp, monkeypatch):
    client, sessions, outbox = otp
    old = request(client).json()['data']['challenge_id']
    rejected = request(client)
    assert rejected.status_code == 429 and int(rejected.headers['retry-after']) > 0
    assert len(outbox) == 1
    with sessions.begin() as db:
        db.query(EmailOtpRateLimit).filter(EmailOtpRateLimit.key.like('send-cooldown:%')).update(
            {'resets_at': datetime.utcnow() - timedelta(seconds=1)})
    monkeypatch.setattr(email_otp.secrets, 'randbelow', lambda _: 8)
    new = request(client).json()['data']['challenge_id']
    assert new != old and verify(client, old).status_code == 400
    assert verify(client, new, '000008').status_code == 200
    with sessions() as db: assert db.query(EmailOtpChallenge).count() == 1


def test_wrong_email_cannot_reuse_another_accounts_challenge(otp):
    client, _, _ = otp
    challenge = request(client).json()['data']['challenge_id']
    assert verify(client, challenge, email='different@example.com').status_code == 400
    assert verify(client, challenge).status_code == 200


def test_changing_forwarded_headers_cannot_bypass_the_otp_peer_quota(otp):
    client, _, outbox = otp
    prefix=uuid.uuid4().hex
    for index in range(31):
        response=client.post('/api/v1/auth/email-otp/request', json={'email':f'unknown{index}@example.com'},
                             headers={'X-Forwarded-For':prefix+str(index)})
        assert response.status_code==(202 if index<30 else 429)
    assert not outbox


def test_delivery_failure_never_activates_the_challenge(otp, monkeypatch):
    client, sessions, _ = otp
    async def failed(*args): return False
    monkeypatch.setattr(email_otp, 'send_code', failed)
    response = request(client)
    assert response.status_code == 202
    assert verify(client, response.json()['data']['challenge_id']).status_code == 400
    with sessions() as db:
        assert not db.get(EmailOtpChallenge, 'viewer').ready
        assert db.query(RefreshSession).count() == 0


@pytest.mark.parametrize('change', ['disabled', 'privileged'])
def test_existing_email_sessions_fail_closed_after_policy_changes(otp, monkeypatch, change):
    client, sessions, _ = otp
    data = verify(client, request(client).json()['data']['challenge_id']).json()['data']
    if change == 'disabled': monkeypatch.setattr(get_settings(), 'email_otp_enabled', False)
    else:
        with sessions.begin() as db: db.get(User, 'viewer').role = 'trickee_admin'
    assert client.get('/api/v1/auth/me', headers={'Authorization':'Bearer '+data['access_token']}).status_code == 401
    assert client.post('/api/v1/auth/refresh', json={'refresh_token':data['refresh_token']}).status_code == 401


def test_disabled_service_and_invalid_payloads_do_not_send_or_create_state(otp, monkeypatch):
    client, sessions, outbox = otp
    assert client.post('/api/v1/auth/email-otp/request', json={'email':EMAIL,'role':'trickee_admin'}).status_code == 422
    assert verify(client, 'not-a-challenge', '12345').status_code == 422
    monkeypatch.setattr(get_settings(), 'email_otp_enabled', False)
    assert request(client).status_code == 503
    assert not outbox
    with sessions() as db: assert db.query(EmailOtpChallenge).count() == 0


@pytest.mark.parametrize('status,payload,accepted', [(200,{'id':'accepted-id'},True), (200,{'id':''},False),
    (200,[],False), (401,{'message':'Unauthorized'},False), (429,{'message':'Limited'},False)])
def test_mail_transport_requires_a_real_acceptance_and_uses_one_recipient(otp, monkeypatch, status, payload, accepted):
    import httpx
    requests=[]
    original=httpx.AsyncClient
    def handle(request):
        requests.append(request)
        return httpx.Response(status,json=payload)
    monkeypatch.setattr(email_otp.httpx,'AsyncClient',lambda **kwargs:original(transport=httpx.MockTransport(handle),**kwargs))
    assert asyncio.run(real_send_code(EMAIL,'000007','isolated-challenge')) is accepted
    message=json.loads(requests[0].content)
    assert message['to']==[EMAIL] and '000007' in message['text']
    assert requests[0].headers['Idempotency-Key']=='email-otp-isolated-challenge'
