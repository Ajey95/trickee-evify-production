"""SQL and model work must not prevent the ASGI loop from servicing other clients."""
import asyncio
import threading
from types import SimpleNamespace

import pytest
from starlette.requests import Request

from app.routers import predictions


@pytest.mark.parametrize("failure,expected", [(None, "complete"), (ValueError, "input_or_output_ineligible"), (RuntimeError, "model_unavailable")])
def test_every_synchronous_inference_phase_allows_event_loop_progress(monkeypatch, failure, expected):
    async def run():
        loop = asyncio.get_running_loop()
        phases = []
        def checkpoint(name):
            progress = threading.Event()
            loop.call_soon_threadsafe(progress.set)
            assert progress.wait(1), f"{name} blocked the ASGI loop"
            phases.append((name, threading.get_ident()))
        def access(*args):
            checkpoint("scope_read")
            return SimpleNamespace(id="vehicle")
        def model(*args):
            checkpoint("model")
            if failure:
                raise failure()
            return SimpleNamespace(prediction=object())
        def serialize(*args):
            checkpoint("serialization")
            return {"id": "prediction"}
        def supervise(*args):
            checkpoint("fresh_supervision")
            return {"can_authorize": False}
        async def rate_limit(**kwargs):
            pass
        monkeypatch.setattr(predictions, "assert_vehicle_access", access)
        monkeypatch.setattr(predictions.ai_engine, "infer_vehicle", model)
        monkeypatch.setattr(predictions, "prediction_dict", serialize)
        monkeypatch.setattr(predictions, "supervise_vehicle", supervise)
        monkeypatch.setattr(predictions, "check_rate_limit", rate_limit)
        request = Request({"type": "http", "method": "POST", "path": "/api/v1/predictions/infer/vehicle", "headers": []})
        result = await predictions.infer_vehicle("vehicle", request, object(), SimpleNamespace(id="operator"))
        assert result["data"]["inference_status"] == expected
        assert result["data"]["prediction"] is None
        assert {name for name, _ in phases} >= {"scope_read", "model", "fresh_supervision"}
        assert len({thread for _, thread in phases}) == 1
        assert phases[0][1] != threading.get_ident()
    asyncio.run(run())
