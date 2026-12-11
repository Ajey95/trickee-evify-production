import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


def test_fixed_origin_relay_preserves_app_auth_and_strips_forged_identity():
    from app.regional_relay import RegionalRelay

    seen = []
    async def upstream(request):
        seen.append(dict(request.headers))
        return JSONResponse({"success": True, "data": {"id": "u"}})
    async def run():
        authority = Starlette(routes=[Route("/api/v1/auth/me", upstream)])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=authority)) as target:
            relay = RegionalRelay("https://authority.invalid", client=target)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=relay), base_url="https://india.invalid") as client:
                response = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer opaque-test", "X-Forwarded-For": "forged", "X-Serverless-Authorization": "forged-identity", "X-Forwarded-Host": "evil.invalid"})
                assert response.status_code == 200 and response.json()["data"]["id"] == "u"
                assert (await client.get("/not-a-supported-route")).status_code == 404
                assert (await client.post("/api/v1/auth/me")).status_code == 404
        assert seen[0]["authorization"] == "Bearer opaque-test"
        assert seen[0]["host"] == "authority.invalid"
        assert not any(k.startswith("x-forwarded") or k == "x-serverless-authorization" for k in seen[0])
    asyncio.run(run())


def test_relay_withdraws_late_or_expired_positive_and_never_replays_write():
    from app.regional_relay import RegionalRelay

    async def run():
        count = 0
        mode = "expired"
        async def upstream(request):
            nonlocal count
            count += 1
            if mode == "late":
                await asyncio.sleep(.23)
            return JSONResponse({"success": True, "data": {"is_feasible": True, "supervision": {"can_authorize": True, "expires_at": (datetime.now(timezone.utc)+timedelta(seconds=-1 if mode == "expired" else 20)).isoformat()}}})
        authority = Starlette(routes=[Route("/api/v1/routes/score", upstream, methods=["POST"])])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=authority)) as target:
            relay = RegionalRelay("https://authority.invalid", client=target)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=relay), base_url="https://india.invalid") as client:
                for state in ("expired", "late"):
                    mode = state
                    response = await client.post("/api/v1/routes/score", json={"request": "one"})
                    assert response.status_code == 503
                    assert response.json()["data"] is None
        assert count == 2
    asyncio.run(run())


def test_relay_disconnect_cancels_upstream_and_releases_admission():
    from app.regional_relay import RegionalRelay
    async def run():
        entered, cancelled = asyncio.Event(), asyncio.Event()
        async def slow(request):
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        authority=Starlette(routes=[Route('/api/v1/auth/me',slow)])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=authority)) as target:
            relay=RegionalRelay('https://authority.invalid',client=target,max_active=1)
            messages=asyncio.Queue()
            await messages.put({'type':'http.request','body':b'','more_body':False})
            sent=[]
            async def send(message):
                sent.append(message)
            scope={'type':'http','path':'/api/v1/auth/me','method':'GET','query_string':b'','headers':[]}
            task=asyncio.create_task(relay(scope,messages.get,send))
            await asyncio.wait_for(entered.wait(),1)
            assert relay.active==1
            await messages.put({'type':'http.disconnect'})
            await asyncio.wait_for(task,1)
            assert cancelled.is_set() and relay.active==0 and sent==[]
    asyncio.run(run())


def test_relay_bounds_body_and_refuses_redirect_without_forwarding_twice():
    from app.regional_relay import RegionalRelay
    async def run():
        calls=[]
        async def redirect(request):
            calls.append(await request.body())
            return JSONResponse({},status_code=307,headers={'Location':'https://untrusted.invalid'})
        authority=Starlette(routes=[Route('/api/v1/auth/login',redirect,methods=['POST'])])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=authority)) as target:
            relay=RegionalRelay('https://authority.invalid',client=target)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=relay),base_url='https://india.invalid') as client:
                assert (await client.post('/api/v1/auth/login',content=b'x')).status_code==503
                assert (await client.post('/api/v1/auth/login',content=b'x'*2_000_001)).status_code==413
        assert calls==[b'x']
    asyncio.run(run())


def test_actual_registered_route_manifest_matches_release_surface():
    from app.main import app
    from app.regional_relay import load_manifest
    from fastapi.routing import iter_route_contexts

    registered = {(r.path, method) for r in iter_route_contexts(app.routes) if r.methods for method in r.methods}
    published = {(r["path"], method) for r in load_manifest() if r["type"] == "http" for method in r["methods"] if method != "OPTIONS"}
    assert registered == published
    assert any(r["path"] == "/ws/live-map" and r["type"] == "websocket" for r in load_manifest())


def test_real_tls_websocket_relay_preserves_protocol_and_withholds_expired_frame(tmp_path, monkeypatch):
    import ipaddress
    import socket
    import threading
    import time
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from fastapi.testclient import TestClient
    import uvicorn
    from app.regional_relay import RegionalRelay
    from app.services.private_logging import private_log_config

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = datetime.now(timezone.utc)
    cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False).sign(key, hashes.SHA256())
    cert_path, key_path = tmp_path/'cert.pem', tmp_path/'key.pem'
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    monkeypatch.setenv('SSL_CERT_FILE', str(cert_path))
    expired = [False]
    offered = []
    async def authority(scope, receive, send):
        if scope['type'] == 'lifespan':
            while True:
                event = await receive()
                await send({'type': 'lifespan.startup.complete' if event['type']=='lifespan.startup' else 'lifespan.shutdown.complete'})
                if event['type']=='lifespan.shutdown':
                    return
        if scope['type'] != 'websocket':
            return
        await receive()
        offered.append(scope['subprotocols'])
        await send({'type':'websocket.accept','subprotocol':'trickee.live.v1'})
        data = {'can_authorize': False} if not expired[0] else {'can_authorize': True,'expires_at': (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()}
        await send({'type':'websocket.send','text':json.dumps({'type':'live_map','data':data})})
        while (await receive())['type'] != 'websocket.disconnect':
            pass
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(authority,host='127.0.0.1',port=port,ssl_certfile=str(cert_path),ssl_keyfile=str(key_path),log_config=private_log_config(),access_log=False,proxy_headers=False))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        relay=RegionalRelay(f'https://127.0.0.1:{port}')
        with TestClient(relay) as client:
            protocols=['trickee.live.v1','trickee.ticket.NONSECRET_TRANSPORT_PROBE']
            with client.websocket_connect('/ws/live-map',subprotocols=protocols) as ws:
                assert ws.accepted_subprotocol == 'trickee.live.v1'
                assert ws.receive_json() == {'type':'live_map','data':{'can_authorize':False}}
            expired[0]=True
            with client.websocket_connect('/ws/live-map',subprotocols=protocols) as ws:
                frame=ws.receive_json()
                assert frame['type']=='unavailable' and frame['data']['can_authorize'] is False
        assert offered == [protocols,protocols]
    finally:
        server.should_exit=True
        thread.join(timeout=5)
        assert not thread.is_alive()


def test_relay_preserves_real_cors_preflight_on_guarded_decision_path():
    from starlette.middleware.cors import CORSMiddleware
    from app.regional_relay import RegionalRelay
    async def run():
        authority=Starlette(routes=[Route('/api/v1/routes/score',lambda request:JSONResponse({}),methods=['POST'])])
        authority.add_middleware(CORSMiddleware,allow_origins=['https://client.invalid'],allow_methods=['POST'],allow_headers=['Authorization','Content-Type'])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=authority)) as target:
            relay=RegionalRelay('https://authority.invalid',client=target)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=relay),base_url='https://india.invalid') as client:
                response=await client.options('/api/v1/routes/score',headers={'Origin':'https://client.invalid','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'authorization,content-type'})
        assert response.status_code==200 and response.text=='OK'
        assert response.headers['access-control-allow-origin']=='https://client.invalid'
        assert 'POST' in response.headers['access-control-allow-methods']
    asyncio.run(run())


def test_relay_rejects_duplicate_authorization_and_ambiguous_path_without_upstream_send():
    from app.regional_relay import RegionalRelay
    async def run():
        calls=[]
        async def upstream(request):
            calls.append(request.url.path)
            return httpx.Response(200,json={})
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as target:
            relay=RegionalRelay('https://authority.invalid',client=target)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=relay),base_url='https://india.invalid') as client:
                assert (await client.get('/api/v1/auth/me',headers=[('Authorization','Bearer one'),('Authorization','Bearer two')])).status_code==400
                assert (await client.get('/api/v1/finance/programmes/opaque%3Fquery/summary')).status_code==404
        assert calls==[]
    asyncio.run(run())


def test_relay_rejects_nonascii_ws_query_with_bounded_close():
    from app.regional_relay import RegionalRelay
    async def run():
        relay=RegionalRelay('https://authority.invalid')
        sent=[]
        async def receive():return {'type':'websocket.connect'}
        async def send(message):sent.append(message)
        try:
            await relay({'type':'websocket','path':'/ws/live-map','query_string':bytes([255]),'headers':[],'subprotocols':[]},receive,send)
            assert sent==[{'type':'websocket.close','code':4001}]
        finally:
            await relay.client.aclose()
    asyncio.run(run())
