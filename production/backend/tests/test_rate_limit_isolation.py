"""Independent database/actor fixtures must not inherit another case's quota."""
import asyncio

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.config import get_settings
from app.services.rate_limit import check_rate_limit
from app.services import rate_limit


@pytest.mark.parametrize("fresh_case", [0, 1])
def test_each_case_has_its_own_identity_budget_but_still_enforces_it(monkeypatch, fresh_case):
    monkeypatch.setattr(get_settings(), "redis_url", None)
    request = Request({"type": "http", "headers": [], "client": ("reused-fixture-identity", 1)})
    async def exercise():
        await check_rate_limit(request=request, namespace="case-isolation", limit=1)
        with pytest.raises(HTTPException) as failure:
            await check_rate_limit(request=request, namespace="case-isolation", limit=1)
        assert failure.value.status_code == 429
    asyncio.run(exercise())


@pytest.mark.parametrize('delay,accepted',[(.055,True),(1,False)])
def test_shared_budget_has_headroom_but_outage_still_fails_closed(monkeypatch,delay,accepted):
    settings=get_settings()
    monkeypatch.setattr(settings,'serving_worker_count',4)
    monkeypatch.setattr(settings,'redis_url','redis://synthetic.invalid')
    monkeypatch.setattr(settings,'decision_deadline_ms',200)
    cancelled=[]
    async def shared(*args):
        try:await asyncio.sleep(delay)
        except asyncio.CancelledError:cancelled.append(True);raise
        return 1
    monkeypatch.setattr(rate_limit,'_redis_increment',shared)
    request=Request({'type':'http','headers':[],'client':('synthetic',1)})
    async def exercise():
        if accepted:
            await check_rate_limit(request=request,namespace='bounded-shared-tail',limit=10)
            assert not cancelled
        else:
            with pytest.raises(HTTPException) as failure:
                await check_rate_limit(request=request,namespace='bounded-shared-outage',limit=10)
            assert failure.value.status_code==503 and cancelled==[True]
    asyncio.run(exercise())
