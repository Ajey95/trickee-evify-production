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


def test_explicit_decision_subject_reads_one_current_snapshot(db_session):
    from sqlalchemy import event
    from app.models import User
    _,vehicle,_,_,driver,user=seed_window(db_session)
    vehicle_id,driver_id,user_id=vehicle.id,driver.id,user.id
    db_session.expunge_all();user=db_session.get(User,user_id)
    reads=[]
    def observe(c,cursor,sql,params,context,many):reads.append(sql)
    engine=db_session.get_bind();event.listen(engine,'before_cursor_execute',observe)
    try:
        assert decisions.resolve_vehicle(db_session,user,vehicle_id=vehicle_id,driver_id=driver_id).id==vehicle_id
        assert len(reads)==1,'Explicit subject access and assignment require one current statement'
    finally:event.remove(engine,'before_cursor_execute',observe)


def test_route_fault_reason_survives_non_authorizing_expiry(db_session):
    _, vehicle, *_ = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'; db_session.commit()
    result = decisions.guarded_route_scores(db_session, vehicle)
    assert result['supervision']['mode'] == 'fault'
    assert result['decision_authorized'] is False
    assert result['supervision']['can_authorize'] is False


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
    assert result['route_status'] == 'context_unavailable', result


def test_verified_route_uses_server_range_and_conservative_limit(db_session, monkeypatch):
    _, vehicle, *_ = seed_window(db_session)
    context = {'source': 'osm_geofabrik_valhalla', 'distance_km': 2, 'generation':'guard-fixture','revision':1, 'duration_traffic_min': 5,
               'expires_at': (datetime.utcnow()+timedelta(seconds=20)).isoformat()}
    monkeypatch.setattr(decisions.road_authority, 'decision_context', lambda *args, **kwargs: context)
    monkeypatch.setattr(decisions.road_authority, 'verify_delivery', lambda *args: True)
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
    import asyncio
    result = asyncio.run(score_routes(RouteScoreRequest(driver_id=driver.id, soc_start=100), db_session, user))['data']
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


def test_profile_cannot_issue_charging_or_continue_advice_during_fault(db_session, monkeypatch):
    from app.services.live_driver_profile import live_driver_profile
    _, vehicle, _, _, driver, _ = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'; db_session.commit()
    monkeypatch.setattr(external_context, 'nearest_chargers', lambda *a, **kw: [{'name': 'Unverified', 'distance_m': 50}])
    monkeypatch.setattr(external_context, 'route_context', lambda *a, **kw: {})
    result = live_driver_profile(db_session, driver)
    assert result['supervision']['mode'] == 'fault'
    assert 'continue delivery' not in result['next_best_action'].lower()
    assert 'charge now' not in result['next_best_action'].lower()
    assert result['charging']['nearest_charger'] is None


def test_assignment_with_expired_pickup_context_cannot_authorize(db_session, monkeypatch):
    import asyncio
    from app.routers.intelligence import OrderAssignmentRequest, assign_delivery_order
    from starlette.requests import Request
    _, vehicle, _, _, driver, user = seed_window(db_session)
    pickup, dropoff = {'lat': 21.18, 'lng': 72.84}, {'lat': 21.19, 'lng': 72.85}
    def context(origin, destination):
        if destination == pickup:
            expires = datetime.utcnow()+timedelta(milliseconds=20)
        else:
            time.sleep(.05)
            expires = datetime.utcnow()+timedelta(seconds=20)
        return {'source': 'google_directions', 'distance_km': 1, 'expires_at': expires.isoformat()}
    monkeypatch.setattr(external_context, 'cached_decision_directions', context)
    payload = OrderAssignmentRequest(available_drivers=[{'driver_id': driver.id, 'vehicle_id': vehicle.id, 'soc': 100}],
        order={'restaurant_location': pickup, 'customer_location': dropoff, 'delivery_distance_km': 1})
    request = Request({'type': 'http', 'headers': [], 'client': ('expiry-test', 1)})
    result = asyncio.run(assign_delivery_order(payload, request, db_session, user))['data']
    assert not result['decision_authorized']
    assert result['assigned_driver'] is None


def test_charging_order_cannot_skip_far_pickup(db_session, monkeypatch):
    import asyncio
    from app.routers.intelligence import ChargingDecisionRequest, charging_decision
    from starlette.requests import Request
    _, vehicle, _, _, driver, user = seed_window(db_session)
    pickup, dropoff = {'lat': 22.18, 'lng': 72.84}, {'lat': 21.19, 'lng': 72.85}
    def context(origin, destination):
        return {'source': 'google_directions', 'distance_km': 100 if destination == pickup else 1,
                'expires_at': (datetime.utcnow()+timedelta(seconds=20)).isoformat()}
    monkeypatch.setattr(external_context, 'cached_decision_directions', context)
    payload = ChargingDecisionRequest(driver={'driver_id': driver.id, 'vehicle_id': vehicle.id},
        order={'restaurant_location': pickup, 'customer_location': dropoff, 'delivery_distance_km': 1})
    request = Request({'type': 'http', 'headers': [], 'client': ('pickup-test', 1)})
    result = asyncio.run(charging_decision(payload, request, db_session, user))['data']
    assert not result['decision_authorized']
    assert result['chosen_option'] == 'UNAVAILABLE'


def test_caller_notification_cannot_override_fault_hold(db_session, monkeypatch):
    import asyncio
    from app.routers.notifications import NotificationPersonalizeRequest, personalize_notification
    from app.services.ai import llm_client
    from starlette.requests import Request
    _, vehicle, _, _, driver, user = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'; db_session.commit()
    monkeypatch.setattr(llm_client, 'compose', no_external)
    payload = NotificationPersonalizeRequest(alert_type='route_change', severity='low',
        action='Continue delivery along the longer route', vehicle_id=vehicle.id, driver_id=driver.id)
    request = Request({'type': 'http', 'headers': [], 'client': ('notification-test', 1)})
    result = asyncio.run(personalize_notification(payload, request, db_session, user))['data']
    assert result['send'] is False
    assert payload.action not in result['message']


def test_legacy_charging_alert_cannot_bypass_fault_hold(db_session):
    from app.services.alert_service import maybe_create_charging_alert
    _, vehicle, rows, _, _, _ = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'
    rows[-1].soc, rows[-1].speed, rows[-1].ignition_on = 10, 0, False
    db_session.commit()
    assert maybe_create_charging_alert(db_session, rows[-1]) is None


def test_vehicle_warning_copy_is_not_generated_by_llm(db_session, monkeypatch):
    from app.models import Alert
    from app.services.ai import llm_client
    from app.services.alert_service import _personalized_alert_message
    _, vehicle, _, _, _, user = seed_window(db_session)
    monkeypatch.setattr(llm_client, 'compose', no_external)
    alert = Alert(vehicle_id=vehicle.id, alert_type='driver_risk', message='Battery warning reported.', soc_at_alert=10)
    db_session.add(alert); db_session.flush()
    message, _, _ = _personalized_alert_message(db_session, alert, 'Battery warning reported.', user)
    assert message == 'Battery warning reported.'


def test_live_reply_withdraws_earlier_route_when_fault_arrives(db_session, monkeypatch):
    from sqlalchemy import text
    from app.services.live_intelligence import live_driver_decision
    _, vehicle, _, _, driver, _ = seed_window(db_session)
    calls = 0
    def context(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            with db_session.bind.begin() as connection:
                connection.execute(text('UPDATE vehicles SET safety_hold_reason=:reason WHERE id=:id'),
                                   {'reason': 'reported_battery_fault', 'id': vehicle.id})
        return {'source': 'osm_geofabrik_valhalla', 'distance_km': 1, 'generation':'fault-fixture','revision':1,
                'expires_at': (datetime.utcnow()+timedelta(seconds=20)).isoformat()}
    monkeypatch.setattr(decisions.road_authority, 'decision_context', context)
    monkeypatch.setattr(decisions.road_authority, 'verify_delivery', lambda *args: True)
    result = live_driver_decision(db_session, driver, destination={'lat': 21.19, 'lng': 72.85})
    assert not result['route_recommendation']['decision_authorized']
    assert result['supervision']['mode'] == 'fault'
    assert 'within the current' not in result['driver_nudge']['message']


def test_pickup_without_delivery_leg_cannot_authorize_order(db_session, monkeypatch):
    _, vehicle, *_ = seed_window(db_session)
    monkeypatch.setattr(external_context, 'cached_decision_directions', lambda *a: {
        'source': 'google_directions', 'distance_km': 1,
        'expires_at': (datetime.utcnow()+timedelta(seconds=20)).isoformat()})
    result = decisions.guarded_charging_decision(db_session, vehicle, pickup={'lat': 21.18, 'lng': 72.84})
    assert not result['decision_authorized']
    assert result['chosen_option'] == 'UNAVAILABLE'


def test_late_fault_withdraws_all_nested_charging_guidance(db_session, monkeypatch):
    from sqlalchemy import text
    _, vehicle, *_ = seed_window(db_session)
    monkeypatch.setattr(external_context, 'cached_decision_directions', lambda *a: {
        'source': 'google_directions', 'distance_km': 1,
        'expires_at': (datetime.utcnow()+timedelta(seconds=20)).isoformat()})
    actual, calls = decisions.recheck_vehicle_safety, 0
    def recheck(db, state):
        nonlocal calls
        calls += 1
        if calls == 1:
            with db.bind.begin() as connection:
                connection.execute(text('UPDATE vehicles SET safety_hold_reason=:reason WHERE id=:id'),
                                   {'reason': 'reported_battery_fault', 'id': vehicle.id})
        return actual(db, state)
    monkeypatch.setattr(decisions, 'recheck_vehicle_safety', recheck)
    result = decisions.guarded_charging_decision(db_session, vehicle, destination={'lat': 21.19, 'lng': 72.85})
    nested = result['route_recommendation']
    assert nested['supervision']['mode'] == 'fault'
    assert all(not route['is_feasible'] for route in nested['ranked_routes'])
    assert 'within the current' not in nested['nudge']['message']


def test_unknown_assistant_intent_cannot_invoke_llm_during_fault(db_session, monkeypatch):
    from app.services.ai_features import assistant_answer
    from app.services.ai import llm_client
    _, vehicle, _, _, driver, user = seed_window(db_session)
    vehicle.safety_hold_reason = 'reported_battery_fault'; db_session.commit()
    monkeypatch.setattr(llm_client, 'compose', no_external)
    result = assistant_answer(db_session, user, driver, vehicle, 'app', 'Should I accept another courier job?', None)
    assert result['supervision']['mode'] == 'fault'


def test_current_assignment_uses_one_fresh_statement_and_observes_revocation(db_session):
    from sqlalchemy import event,update
    from app.models import Driver
    now,v,rows,prediction,d,u=seed_window(db_session)
    vehicle_id,driver_id=v.id,d.id
    reads=[]
    def observe(c,cursor,sql,params,context,many):
        if sql.lstrip().upper().startswith(("SELECT","WITH")):reads.append(sql)
    bind=db_session.get_bind();event.listen(bind,"before_cursor_execute",observe)
    try:
        assert decisions.current_vehicle_for_driver(db_session,driver_id,vehicle_id=vehicle_id)==vehicle_id
        assert len(reads)==1,"Current two-way assignment must not require two network round trips"
        db_session.execute(update(Driver).where(Driver.id==driver_id).values(deleted_at=now).execution_options(synchronize_session=False))
        assert decisions.current_vehicle_for_driver(db_session,driver_id,vehicle_id=vehicle_id) is None
    finally:event.remove(bind,"before_cursor_execute",observe)
