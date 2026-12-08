"""Isolate decision DB work from the default inference/provider worker limit.

Bounded HTTP admission caps queued work; a small per-loop worker group avoids
GIL/ORM contention while keeping synchronous work off the event loop.
"""
import asyncio
from threading import Lock
from time import perf_counter
from weakref import WeakKeyDictionary

import anyio
from fastapi import HTTPException

from app.config import get_settings
from app.services.decision_latency import decision_latency

_limiters = WeakKeyDictionary()
_lock = Lock()


async def run_decision(function):
    started = perf_counter()
    loop = asyncio.get_running_loop()
    with _lock:
        limiter = _limiters.get(loop)
        if limiter is None:
            limiter = anyio.CapacityLimiter(get_settings().decision_worker_count)
            _limiters[loop] = limiter

    def compute():
        queue_ms = (perf_counter()-started)*1000
        decision_latency.observe('decision_queue', queue_ms)
        if queue_ms > get_settings().decision_deadline_ms:
            raise HTTPException(503, 'decision_deadline_exceeded')
        return function()

    # Default cancellation waits for the worker; the request DB Session cannot
    # be closed/reused while an abandoned background job still touches it.
    return await anyio.to_thread.run_sync(compute, limiter=limiter)
