import time
from datetime import datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import get_settings
from app.services.external_context import external_context
from app.services import guarded_decisions as decisions
from app.services.decision_latency import DecisionLatencyMiddleware
from test_prediction_supervisor import seed_window


@pytest.fixture(autouse=True)
def configure_test_cadence(monkeypatch):
    monkeypatch.setattr(get_settings(), 'supervisor_model_cadence_seconds', 5)


def no_external(*args, **kwargs):
    raise AssertionError('realtime path attempted external I/O')


def test_caller_soc_cannot_approve_stale_route(db_session, monkeypatch):
    now, vehicle, rows, _, driver, user = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    monkeypatch.setattr(external_context, 'directions', no_external)
    result = decisions.guarded_route_scores(db_session, vehicle, origin={'lat': 21.17, 'lng': 72.83},
                                           destination={'lat': 21.19, 'lng': 72.85})
    assert result['recommended_route'] is None
    assert result['decision_authorized'] is False
    assert result['supervision']['can_authorize'] is False


def test_cold_context_returns_without_provider_or_fake_route(db_session, monkeypatch):
    _, vehicle, *_ = seed_window(db_session)
    monkeypatch.setattr(external_context, 'directions', no_external)
    result = decisions.guarded_route_scores(db_session, vehicle, origin={'lat': 21.17, 'lng': 72.83},
                                           destination={'lat': 21.19, 'lng': 72.85})
    assert result['recommended_route'] is None
    assert result['route_status'] == 'context_unavailable'


def test_verified_route_uses_server_range_and_conservative_limit(db_session, monkeypatch):
    _, vehicle, *_ = seed_window(db_session)
    context = {'source': 'google_directions', 'distance_km': 2, 'duration_traffic_min': 5,
               'expires_at': (datetime.utcnow()+timedelta(seconds=20)).isoformat()}
    monkeypatch.setattr(external_context, 'cached_decision_directions', lambda *args: context)
    result = decisions.guarded_route_scores(db_session, vehicle, origin={'lat': 21.17, 'lng': 72.83},
                                           destination={'lat': 21.19, 'lng': 72.85})
    assert result['decision_authorized'] is True
    assert result['recommended_route']['distance_km'] == 2
    context['distance_km'] = 100
    result = decisions.guarded_route_scores(db_session, vehicle, origin={'lat': 21.17, 'lng': 72.83},
                                           destination={'lat': 21.19, 'lng': 72.85})
    assert result['recommended_route'] is None


def test_unknown_battery_cannot_default_to_deliver_directly(db_session, monkeypatch):
    _, vehicle, *_ = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    monkeypatch.setattr(external_context, 'nearest_chargers', no_external)
    result = decisions.guarded_charging_decision(db_session, vehicle, origin={'lat': 21.17, 'lng': 72.83},
                                                destination={'lat': 21.19, 'lng': 72.85})
    assert result['chosen_option'] == 'UNAVAILABLE'
    assert result['selected_charger'] is None
    assert result['decision_authorized'] is False


def test_http_deadline_discards_late_positive_response(monkeypatch):
    monkeypatch.setattr(get_settings(), 'decision_deadline_ms', 10)
    app = FastAPI()
    app.add_middleware(DecisionLatencyMiddleware)
    @app.post('/api/v1/routes/score')
    def route():
        time.sleep(.025)
        return {'success': True, 'data': {'decision_authorized': True, 'recommended_route': {'route': 'A'}}}
    response = TestClient(app).post('/api/v1/routes/score')
    assert response.status_code == 503
    assert response.json()['data'] is None
    assert response.headers['x-decision-deadline-missed'] == 'true'
    assert 'Server-Timing' in response.headers


def test_route_api_does_not_use_request_soc_as_evidence(db_session):
    from app.routers.routes import RouteScoreRequest, score_routes
    _, vehicle, _, _, driver, user = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    result = score_routes(RouteScoreRequest(driver_id=driver.id, soc_start=100), db_session, user)['data']
    assert result['recommended_route'] is None
    assert result['decision_authorized'] is False


def test_ai_battery_and_route_tools_obey_supervisor(db_session):
    from app.services.ai.tool_registry import AIToolRegistry
    _, vehicle, _, _, driver, user = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    registry = AIToolRegistry(db_session, user, feature='test')
    battery = registry.call('get_battery_prediction', {'vehicle_id': vehicle.id})
    assert battery.data['supervision']['can_authorize'] is False
    route = registry.call('get_route_score', {'vehicle_id': vehicle.id, 'driver_id': driver.id, 'current_soc': 100})
    assert route.data['recommended_route'] is None


def test_charger_and_live_advice_cannot_call_external_provider_when_untrusted(db_session, monkeypatch):
    from app.services.ai_features import recommend_charger
    from app.services.live_intelligence import live_driver_decision
    _, vehicle, _, _, driver, user = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    monkeypatch.setattr(external_context, 'nearest_chargers', no_external)
    monkeypatch.setattr(external_context, 'route_context', no_external)
    result = recommend_charger(db_session, user, driver, vehicle, 21.17, 72.83, 100, 1, 30)
    assert result['recommended_charger'] is None
    live = live_driver_decision(db_session, driver, destination={'lat': 21.19, 'lng': 72.85})
    assert live['charging_recommendation']['decision_authorized'] is False
    assert live['route_recommendation']['decision_authorized'] is False


def test_intelligence_charging_ignores_client_soc_and_range(db_session):
    import asyncio
    from starlette.requests import Request
    from app.routers.intelligence import ChargingDecisionRequest, charging_decision
    _, vehicle, _, _, driver, user = seed_window(db_session, now=datetime.utcnow()-timedelta(minutes=5))
    payload = ChargingDecisionRequest(driver={'driver_id': driver.id, 'vehicle_id': vehicle.id,
        'soc': 100, 'current_range_km': 500, 'current_location': {'lat': 21.17, 'lng': 72.83}},
        order={'restaurant_location': {'lat': 21.19, 'lng': 72.85}, 'delivery_distance_km': 1})
    request = Request({'type': 'http', 'method': 'POST', 'path': '/api/v1/intelligence/charging/decision', 'headers': [], 'client': ('test', 1)})
    result = asyncio.run(charging_decision(payload, request, db_session, user))['data']
    assert result['chosen_option'] == 'UNAVAILABLE'
    assert result['supervision']['can_authorize'] is False


def test_slow_rate_limit_dependency_has_bounded_wait(monkeypatch):
    import asyncio
    from starlette.requests import Request
    from app.services import rate_limit
    monkeypatch.setattr(get_settings(), 'redis_url', 'redis://test.invalid')
    async def hung_counter(*args):
        await asyncio.sleep(2)
    monkeypatch.setattr(rate_limit, '_redis_increment', hung_counter)
    request = Request({'type': 'http', 'headers': [], 'client': ('test-latency', 1)})
    async def check():
        await asyncio.wait_for(rate_limit.check_rate_limit(request=request, namespace='bounded-test', limit=10), timeout=.15)
    asyncio.run(check())


def test_saturated_decision_capacity_rejects_without_queueing(monkeypatch):
    import asyncio
    import httpx
    monkeypatch.setattr(get_settings(), 'decision_concurrency_limit', 1)
    app = FastAPI()
    app.add_middleware(DecisionLatencyMiddleware)
    async def scenario():
        entered, release = asyncio.Event(), asyncio.Event()
        @app.post('/api/v1/routes/score')
        async def route():
            entered.set()
            await release.wait()
            return {'success': True, 'data': {'decision_authorized': False}}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            first = asyncio.create_task(client.post('/api/v1/routes/score'))
            await entered.wait()
            try:
                response = await asyncio.wait_for(client.post('/api/v1/routes/score'), timeout=.08)
                assert response.status_code == 503
                assert response.json()['error'] == 'decision_capacity_exceeded'
            finally:
                release.set()
                await first
    asyncio.run(scenario())
