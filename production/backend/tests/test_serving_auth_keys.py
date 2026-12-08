"""Cold and rotated provider keys never fetch inside a bearer verifier."""
import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi import HTTPException

from app.services import auth


@pytest.mark.parametrize("alg", ["ES256", "RS256"])
def test_remote_keys_prepare_outside_verification_and_rotate_fail_closed(monkeypatch, alg):
    settings = SimpleNamespace(supabase_url="https://prepared.invalid", supabase_jwks_url=None, supabase_jwt_secret=None, supabase_jwt_audience="authenticated")
    key = ec.generate_private_key(ec.SECP256R1()) if alg == "ES256" else rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.get_default_algorithms()[alg].to_jwk(key.public_key()))
    jwk.update(kid="rotated", alg=alg, use="sig")
    claims = dict(sub="u", exp=int(time.time())+300, iss="https://prepared.invalid/auth/v1", aud="authenticated")
    token = jwt.encode(claims, key, algorithm=alg, headers={"kid": "rotated"})
    auth._JWKS_CACHE.clear()
    def forbidden(*args, **kwargs):
        pytest.fail("bearer verification attempted network I/O")
    monkeypatch.setattr(auth.httpx, "Client", forbidden)
    with pytest.raises(HTTPException) as cold:
        auth._decode_supabase_token(token, settings)
    assert cold.value.status_code == 503
    auth._JWKS_CACHE["https://prepared.invalid/auth/v1/.well-known/jwks.json"] = (time.time()+100, {"keys": [dict(jwk, kid="old")]})
    with pytest.raises(HTTPException) as rotated:
        auth._decode_supabase_token(token, settings)
    assert rotated.value.status_code == 503
    auth._JWKS_CACHE["https://prepared.invalid/auth/v1/.well-known/jwks.json"] = (time.time()+100, {"keys": [jwk]})
    assert auth._decode_supabase_token(token, settings) == claims
    expired = jwt.encode(dict(claims, exp=int(time.time())-10), key, algorithm=alg, headers={"kid": "rotated"})
    assert auth._decode_supabase_token(expired, settings) is None
    auth._JWKS_CACHE.clear()


def test_identity_preparation_stops_reading_oversize_stream(monkeypatch):
    import httpx
    consumed=[]
    class Stream(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(3):
                consumed.append(True)
                yield b'x'*65536
            pytest.fail('Read continued after the bounded response limit')
    transport=httpx.MockTransport(lambda request:httpx.Response(200,stream=Stream()))
    original=httpx.Client
    monkeypatch.setattr(auth.httpx,'Client',lambda **kwargs:original(transport=transport,**kwargs))
    with pytest.raises(ValueError,match='too large'):
        auth.refresh_supabase_jwks('https://prepared.invalid/keys')
    assert len(consumed)==3


def test_shared_serving_key_lifecycle_prepares_outside_request_and_stops(monkeypatch):
    import asyncio
    import threading
    ready=threading.Event()
    calls=[]
    def prepare(url):
        calls.append((url,threading.get_ident()))
        ready.set()
    monkeypatch.setattr(auth,'refresh_supabase_jwks',prepare)
    async def run():
        app=SimpleNamespace(state=SimpleNamespace())
        settings=SimpleNamespace(supabase_url='https://prepared.invalid',supabase_jwks_url=None)
        loop_thread=threading.get_ident()
        auth.start_identity_refresh(app,settings)
        for _ in range(100):
            if ready.is_set():break
            await asyncio.sleep(.01)
        assert ready.is_set() and calls[0][0]=='https://prepared.invalid/auth/v1/.well-known/jwks.json'
        assert calls[0][1]!=loop_thread
        await auth.stop_identity_refresh(app)
        assert app.state.identity_refresh.cancelled()
    asyncio.run(run())
