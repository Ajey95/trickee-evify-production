"""Release JWT contracts, using independent generated signing keys and no network."""
import json
import secrets
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from sqlalchemy.orm import sessionmaker

from app.models import User
from app.routers import ws
from app.services import auth
from fastapi import HTTPException


@pytest.fixture
def settings():
    return SimpleNamespace(
        secret_key=secrets.token_hex(32), algorithm="HS256",
        supabase_jwt_secret=secrets.token_hex(32), supabase_url="https://project.invalid",
        supabase_jwt_audience="authenticated", supabase_jwks_url=None,
    )


@pytest.fixture
def claims():
    return {"sub": "local-user", "exp": int(time.time()) + 300}


@pytest.mark.parametrize("case", ["valid", "expired", "missing_exp", "invalid_exp", "malformed", "wrong_alg", "wrong_key", "other_aud"])
def test_local_verification(settings, claims, case):
    if case == "expired":
        claims["exp"] = int(time.time()) - 30
    if case == "missing_exp":
        del claims["exp"]
    if case == "invalid_exp":
        claims["exp"] = []
    if case == "other_aud":
        claims["aud"] = "another-client"
    token = jwt.encode(claims, secrets.token_hex(32) if case == "wrong_key" else settings.secret_key,
                       algorithm="HS512" if case == "wrong_alg" else "HS256")
    assert auth._decode_trickee_token("invalid" if case == "malformed" else token, settings) == (
        claims if case == "valid" else None
    )


@pytest.mark.parametrize("case", ["valid", "wrong_iss", "wrong_aud", "missing_aud", "missing_exp", "expired"])
def test_project_claims(settings, claims, case):
    claims.update(iss=settings.supabase_url + "/auth/v1", aud="authenticated")
    if case == "wrong_iss":
        claims["iss"] = "https://other.invalid/auth/v1"
    elif case == "wrong_aud":
        claims["aud"] = "other"
    elif case.startswith("missing_"):
        del claims[case.removeprefix("missing_")]
    elif case == "expired":
        claims["exp"] = int(time.time()) - 30
    token = jwt.encode(claims, settings.supabase_jwt_secret, algorithm="HS256")
    assert auth._decode_supabase_token(token, settings) == (claims if case == "valid" else None)


@pytest.mark.parametrize("alg", ["ES256", "RS256"])
@pytest.mark.parametrize("case", ["rotated", "missing", "wrong_alg", "wrong_key", "encryption_key", "sign_only"])
def test_project_key_selection(settings, claims, monkeypatch, alg, case):
    signing_key = (ec.generate_private_key(ec.SECP256R1()) if alg == "ES256"
                   else rsa.generate_private_key(public_exponent=65537, key_size=2048))
    public_key = signing_key.public_key()
    if case == "wrong_key":
        other_key = (ec.generate_private_key(ec.SECP256R1()) if alg == "ES256"
                     else rsa.generate_private_key(public_exponent=65537, key_size=2048))
        public_key = other_key.public_key()
    jwk = json.loads(jwt.algorithms.get_default_algorithms()[alg].to_jwk(public_key))
    jwk.update(kid="new", alg=alg, use="sig")
    claims.update(iss=settings.supabase_url + "/auth/v1", aud="authenticated")
    token = jwt.encode(claims, signing_key, algorithm=alg, headers={"kid": "new"})
    if case == "wrong_alg":
        jwk["alg"] = "RS512" if alg == "RS256" else "ES384"
    if case == "encryption_key":
        jwk["use"] = "enc"
    if case == "sign_only":
        jwk["key_ops"] = ["sign"]
    calls = []

    def fetch(url, *, force_refresh=False):
        calls.append(force_refresh)
        return {"keys": [jwk] if case != "missing" else []}

    monkeypatch.setattr(auth, "_fetch_supabase_jwks", fetch)
    if case == "missing":
        with pytest.raises(HTTPException) as unavailable:
            auth._decode_supabase_token(token, settings)
        assert unavailable.value.status_code == 503
    else:
        assert auth._decode_supabase_token(token, settings) == (claims if case == "rotated" else None)
    # Key rotation is prepared outside requests; no synchronous forced refresh.
    assert calls == [False]


def test_live_map_ticket_is_scoped_to_its_transport(db_session, monkeypatch, claims, settings):
    user = User(email="ws@example.invalid", role="trickee_admin", full_name="WS Test")
    db_session.add(user)
    db_session.commit()
    claims["sub"] = user.id
    ticket = jwt.encode(dict(claims, purpose="ws_live_map"), settings.secret_key, algorithm="HS256")
    access = jwt.encode(claims, settings.secret_key, algorithm="HS256")
    monkeypatch.setattr(ws, "get_settings", lambda: settings)
    monkeypatch.setattr(ws, "SessionLocal", sessionmaker(bind=db_session.get_bind()))
    assert ws._get_user_from_ticket(ticket).id == user.id
    assert ws._get_user_from_ticket(access) is None
    assert auth._decode_trickee_token(ticket, settings) is None
