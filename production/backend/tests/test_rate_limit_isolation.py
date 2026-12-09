"""Independent database/actor fixtures must not inherit another case's quota."""
import asyncio

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.config import get_settings
from app.services.rate_limit import check_rate_limit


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
