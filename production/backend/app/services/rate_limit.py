from __future__ import annotations

import asyncio
import hashlib
import time
from uuid import uuid4
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable

from fastapi import Depends, HTTPException, Request, status

from app.config import get_settings
from app.models import User
from app.services.auth import get_current_user
from app.services.redis_clients import async_client, shared_key


_memory_windows: dict[str, deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    # Caller forwarding headers are not an authenticated peer identity. A relay
    # shares this bounded peer budget; authenticated limits remain actor-scoped.
    return request.client.host if request.client else "unknown"


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


# Redis time prevents worker clock skew. Rejected calls do not consume storage
# or extend a fixed counter forever under continuous traffic.
_ROLLING_LIMIT = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then return limit + 1 end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window)
return count + 1
"""


async def _redis_increment(key: str, window_seconds: int, redis_url: str, limit: int) -> int | None:
    try:
        return int(await async_client(redis_url).eval(
            _ROLLING_LIMIT, 1, key, window_seconds * 1000, limit, uuid4().hex,
        ))
    except Exception:
        return None


async def check_rate_limit(
    *,
    request: Request,
    namespace: str,
    limit: int,
    window_seconds: int = 60,
    subject: str | None = None,
) -> None:
    if limit <= 0:
        return

    settings = get_settings()
    identity = subject or _client_ip(request)
    key = shared_key(f"rate:{namespace}:{_hash_key(identity)}")

    if settings.redis_url:
        try:
            count = await asyncio.wait_for(_redis_increment(key, window_seconds, settings.redis_url, limit),
                                           # Include pool acquisition/scheduling around the50ms socket read.
                                           # The separate200ms delivery guard still withdraws late decisions.
                                           timeout=min(.08, settings.decision_deadline_ms / 2500))
        except TimeoutError:
            count = None
        if count is not None:
            if count > limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Try again shortly.",
                )
            return

    if settings.serving_worker_count > 1:
        raise HTTPException(status_code=503, detail="Shared request budget temporarily unavailable.")

    now = time.monotonic()
    window_start = now - window_seconds
    bucket = _memory_windows[key]
    while bucket and bucket[0] < window_start:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Try again shortly.",
        )
    bucket.append(now)


def ip_rate_limit(namespace: str, limit_getter: Callable[[], int]) -> Callable[[Request], Awaitable[None]]:
    async def dependency(request: Request) -> None:
        await check_rate_limit(request=request, namespace=namespace, limit=limit_getter())

    return dependency


async def user_rate_limit(
    request: Request,
    current_user: User,
    *,
    namespace: str,
    limit: int,
) -> None:
    await check_rate_limit(
        request=request,
        namespace=namespace,
        limit=limit,
        subject=f"user:{current_user.id}",
    )


async def rate_limited_user(request: Request, current_user: User = Depends(get_current_user)) -> User:
    settings = get_settings()
    await user_rate_limit(
        request,
        current_user,
        namespace="authenticated",
        limit=settings.global_rate_limit_per_minute,
    )
    return current_user
