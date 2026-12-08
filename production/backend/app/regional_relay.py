"""Bounded fixed-authority HTTP/WS relay. Imports no database or app signer."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import logging
from time import monotonic
from urllib.parse import urlsplit, parse_qs
from uuid import uuid4

import httpx
from app.services.private_logging import install_private_record_factory
install_private_record_factory()

FORWARD = {"authorization", "content-type", "accept", "origin", "user-agent", "cookie", "access-control-request-method", "access-control-request-headers"}
RESPONSE_DROP = {b"connection", b"transfer-encoding", b"content-length", b"content-encoding", b"keep-alive", b"proxy-authenticate", b"proxy-authorization", b"te", b"trailer", b"upgrade"}
logger = logging.getLogger(__name__)


def load_manifest():
    return json.loads(Path(__file__).with_name("relay_routes.json").read_text(encoding="utf-8"))


class RelayLimit(Exception):
    pass


class RegionalRelay:
    def __init__(self, origin, *, client=None, max_active=128):
        parsed = urlsplit(origin)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError("One pinned HTTPS authority origin is required")
        if not 1 <= max_active <= 256:
            raise ValueError("Relay admission must be between 1 and 256")
        self.origin = origin.rstrip("/")
        self.manifest = [(item, re.compile(item["regex"])) for item in load_manifest()]
        self.client = client or httpx.AsyncClient(follow_redirects=False, timeout=10, limits=httpx.Limits(max_connections=max_active, max_keepalive_connections=max_active), trust_env=False)
        self.owns_client = client is None
        self.active, self.max_active = 0, max_active

    async def error(self, send, status, error):
        body = json.dumps({"success": False, "data": None, "message": "Service temporarily unavailable", "error": error}).encode()
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                else:
                    if self.owns_client:
                        await self.client.aclose()
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        path, protocol = scope.get("path", ""), scope["type"]
        route = next((item for item, pattern in self.manifest if item["type"] == protocol and pattern.fullmatch(path) and (protocol == "websocket" or scope["method"] in item["methods"])), None)
        if not route or len(path) > 2048 or "//" in path or "\\" in path or any(x in path for x in ("?", "#", "%")) or any(ord(x)<32 or ord(x)==127 for x in path) or any(p in {".", ".."} for p in path.split("/")) or len(scope.get("query_string", b"")) > 8192:
            if protocol == "websocket":
                return await send({"type": "websocket.close", "code": 4003})
            return await self.error(send, 404, "unsupported_path_or_method")
        if sum(key.lower()==b"authorization" for key, _ in scope.get("headers", [])) > 1:
            if protocol == "websocket":
                return await send({"type": "websocket.close", "code": 4001})
            return await self.error(send, 400, "ambiguous_credentials")
        if self.active >= self.max_active:
            if protocol == "websocket":
                return await send({"type": "websocket.close", "code": 1013})
            return await self.error(send, 503, "relay_capacity_exceeded")
        self.active += 1
        started, status = monotonic(), None
        async def observe(message):
            nonlocal status
            if message['type']=='http.response.start':
                status=message['status']
            elif message['type']=='websocket.close':
                status=message.get('code',1000)
            await send(message)
        try:
            if protocol == "websocket":
                return await self.websocket(scope, receive, observe)
            return await self.http(scope, receive, observe, route.get("decision", False) and scope["method"] != "OPTIONS")
        finally:
            self.active -= 1
            logger.info('relay operation=%s transport=%s status=%s elapsed_ms=%.3f',route['path'].replace('/',':'),protocol,status,(monotonic()-started)*1000)

    def headers(self, scope):
        headers = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope.get("headers", []) if k.decode("latin-1").lower() in FORWARD}
        headers["x-request-id"] = uuid4().hex
        # Forwarded identity/IP/Host are deliberately absent. Authority IP limits
        # see one relay peer; actor limits still use verified app identity.
        return headers

    async def http(self, scope, receive, send, decision):
        started = monotonic()
        response = None
        try:
            async with asyncio.timeout(.2 if decision else 10):
                chunks, size = [], 0
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    size += len(message.get("body", b""))
                    if size > 2_000_000:
                        raise RelayLimit()
                    chunks.append(message.get("body", b""))
                    if not message.get("more_body", False):
                        break
                query = scope.get("query_string", b"").decode("ascii")
                url = self.origin + scope["path"] + ("?"+query if query else "")
                request = self.client.build_request(scope["method"], url, headers=self.headers(scope), content=b"".join(chunks))
                # Exactly one send, including writes. No redirect/retry loop.
                async def forward():
                    nonlocal response
                    response = await self.client.send(request, stream=True, follow_redirects=False)
                    parts, total = [], 0
                    async for part in response.aiter_bytes():
                        total += len(part)
                        if total > 8_000_000:
                            raise RelayLimit()
                        parts.append(part)
                    return b"".join(parts)
                async def disconnected():
                    while (await receive())["type"] != "http.disconnect":
                        pass
                pending = [asyncio.create_task(forward()), asyncio.create_task(disconnected())]
                try:
                    done, _ = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                    if pending[1] in done:
                        return
                    body = pending[0].result()
                finally:
                    for task in pending:
                        task.cancel()
                    await asyncio.gather(*pending, return_exceptions=True)
                if 300 <= response.status_code < 400:
                    return await self.error(send, 503, "upstream_redirect_refused")
                if decision and response.status_code < 400 and (monotonic()-started > .2 or not self.valid_authority(body)):
                    return await self.error(send, 503, "relay_expired_or_invalid")
                headers = [(k, v) for k, v in response.headers.raw if k.lower() not in RESPONSE_DROP]
                headers.append((b"content-length", str(len(body)).encode()))
                await send({"type": "http.response.start", "status": response.status_code, "headers": headers})
                await send({"type": "http.response.body", "body": body})
        except TimeoutError:
            await self.error(send, 503, "relay_deadline_exceeded")
        except RelayLimit:
            await self.error(send, 413, "relay_size_limit")
        except (httpx.HTTPError, UnicodeError, ValueError):
            await self.error(send, 503, "authority_unavailable")
        finally:
            if response is not None:
                await response.aclose()

    @staticmethod
    def valid_authority(body):
        try:
            value = json.loads(body)
            items = []
            def visit(v):
                if isinstance(v, dict):
                    items.append(v)
                    for x in v.values():
                        visit(x)
                elif isinstance(v, list):
                    for x in v:
                        visit(x)
            visit(value)
            positive = any(x.get(k) is True for x in items for k in ("can_authorize", "decision_authorized", "is_feasible"))
            evidence = [x for x in items if x.get("can_authorize") is True]
            if positive and not evidence:
                return False
            for item in evidence:
                expiry = datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00"))
                if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
                    return False
            return True
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError, RecursionError):
            return False

    async def websocket(self, scope, receive, send):
        import websockets
        try:
            query = parse_qs(scope.get("query_string", b"").decode("ascii"), keep_blank_values=True, max_num_fields=2)
        except (UnicodeError, ValueError):
            return await send({"type": "websocket.close", "code": 4001})
        if any(len(values)!=1 for values in query.values()) or set(query)-{"ticket", "driver_id"} or ("ticket" in query and not (os.getenv("WS_QUERY_TICKET_COMPAT_ENABLED", "false").lower() == "true" and os.getenv("WS_QUERY_LOG_EXCLUSION_VERIFIED", "false").lower() == "true")):
            return await send({"type": "websocket.close", "code": 4001})
        if (await receive())["type"] != "websocket.connect":
            return
        url = self.origin.replace("https://", "wss://", 1)+scope["path"]
        if scope.get("query_string"):
            url += "?"+scope["query_string"].decode("ascii")
        protocols = scope.get("subprotocols", [])
        if len(protocols) > 2 or any(p != "trickee.live.v1" and not p.startswith("trickee.ticket.") for p in protocols):
            return await send({"type": "websocket.close", "code": 4001})
        accepted = False
        try:
            async with asyncio.timeout(120):
                async with websockets.connect(url, subprotocols=protocols or None, additional_headers=self.headers(scope), proxy=None, open_timeout=2, close_timeout=1, max_size=1_000_000, max_queue=4, write_limit=32768) as upstream:
                    if upstream.subprotocol not in {None, "trickee.live.v1"}:
                        raise ValueError("Untrusted selected protocol")
                    await send({"type": "websocket.accept", "subprotocol": upstream.subprotocol})
                    accepted = True
                    async def outbound():
                        while True:
                            frame = await receive()
                            if frame["type"] == "websocket.disconnect":
                                return
                            value = frame.get("text") if frame.get("text") is not None else frame.get("bytes", b"")
                            if len(value.encode() if isinstance(value, str) else value) > 1_000_000:
                                raise RelayLimit()
                            await asyncio.wait_for(upstream.send(value), 1)
                    async def inbound():
                        async for frame in upstream:
                            if not isinstance(frame, str) or not self.valid_authority(frame.encode()):
                                await send({"type": "websocket.send", "text": json.dumps({"type": "unavailable", "data": {"can_authorize": False}, "error": "expired_or_invalid_authority"})})
                                return
                            await asyncio.wait_for(send({"type": "websocket.send", "text" if isinstance(frame, str) else "bytes": frame}), 1)
                    tasks = [asyncio.create_task(outbound()), asyncio.create_task(inbound())]
                    try:
                        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                        for task in done:
                            task.result()
                    finally:
                        for task in tasks:
                            task.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
                    await send({"type": "websocket.close", "code": upstream.close_code or 1000})
        except (TimeoutError, OSError, ValueError, RelayLimit, websockets.WebSocketException):
            await send({"type": "websocket.close", "code": 1011 if accepted else 4001})


def create_app():
    return RegionalRelay(os.environ["VOICE_AUTHORITY_ORIGIN"], max_active=int(os.getenv("RELAY_MAX_ACTIVE", "128")))
