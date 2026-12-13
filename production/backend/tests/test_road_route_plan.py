from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app.routers.routes import RoadPlanRequest
from app.services import road_route_plan as service
from app.models import Fleet, Vehicle, User

NOW=datetime(2026,12,6,8,tzinfo=timezone.utc)

def payload(**kwargs):
    return RoadPlanRequest(vehicle_id='v',origin={'lat':21.17,'lng':72.83},destination={'lat':21.21,'lng':72.87},**kwargs)

def road(distance=8000,seconds=600,offset=0):
    return dict(distance=distance,duration=seconds,geometry={'type':'LineString','coordinates':[[72.83,21.17],[72.84+offset,21.19],[72.87,21.21]]})

def response(routes=None):
    return dict(code='Ok',routes=routes or [road(),road(9000,800,.01)],waypoints=[dict(distance=10),dict(distance=20)])

def setup(db):
    db.add_all([Fleet(id='f',name='f',city='f'),Fleet(id='other',name='other',city='x')]);db.flush()
    db.add_all([Vehicle(id='v',fleet_id='f',vehicle_code='v'),Vehicle(id='private',fleet_id='other',vehicle_code='private'),User(id='u',full_name='u',email='u@example.invalid',fleet_id='f',role='fleet_operator')]);db.commit()
    return db.get(User,'u')

def install(monkeypatch):
    monkeypatch.setattr(service,'get_settings',lambda:SimpleNamespace(road_routing_url='https://router.test'))
    monkeypatch.setattr(service,'_road_response',lambda *args:response())
    monkeypatch.setattr(service,'battery_basis',lambda *args:dict(status='available',context=dict(capacity_kwh=10,wh_per_km=100),planning_soc='80',as_of=NOW.isoformat(),source='soc_ensemble',mode='live',fallback_used=False,model_version='qualified-model',reasons=[]))


def test_private_routing_uses_only_its_bound_service_identity(monkeypatch):
    monkeypatch.setattr(service, 'get_settings', lambda: SimpleNamespace(road_routing_audience='https://routing.test'))
    monkeypatch.setattr(service, '_routing_identity', lambda audience, bucket: 'service-token')
    assert service.routing_headers('https://routing.test')['Authorization'] == 'Bearer service-token'
    for base in ['https://different.test', 'http://routing.test']:
        with pytest.raises(HTTPException) as error:
            service.routing_headers(base)
        assert error.value.status_code == 503
    monkeypatch.setattr(service, 'get_settings', lambda: SimpleNamespace(road_routing_audience=None))
    assert 'Authorization' not in service.routing_headers('https://public.test')

def test_provider_geometry_distance_eta_and_shared_battery_arithmetic(db_session,monkeypatch):
    user=setup(db_session);install(monkeypatch)
    result=service.plan(db_session,user,payload(arrival_at='2026-12-13T16:00:00+05:30',buffer_minutes=10))
    route=result['ranked_routes'][0]
    assert route['distance_km']==8 and route['duration_min']==10
    assert route['ev_kwh_used']==.92 and route['soc_end_pct']==70.8
    assert route['energy_plan']['consumption_wh_per_km']=='100.00'
    assert route['energy_plan']['source']=='soc_ensemble' and not route['energy_plan']['fallback_used']
    assert route['energy_plan']['model_version']=='qualified-model'
    assert result['decision_authorized'] is False and route['is_feasible'] is None
    assert result['nudge']['recommended_departure']=='13 Dec 2026, 15:40 IST'
    assert result['ranked_routes'][1]['departure']['departure_at']!=route['departure']['departure_at']
    assert route['geometry']==road()['geometry']

def test_actual_alternative_and_no_alternative_are_not_seed_replacements(db_session,monkeypatch):
    user=setup(db_session);install(monkeypatch)
    original=service.plan(db_session,user,payload());key=original['selected_route_id']
    rerouted=service.plan(db_session,user,payload(selected_route_id=key),reroute=True)
    assert rerouted['recommended_reroute']['route_id']!=key
    monkeypatch.setattr(service,'_road_response',lambda *args:response([road()]))
    same=service.plan(db_session,user,payload(selected_route_id=key),reroute=True)
    assert same['recommended_reroute'] is None and same['reroute_status']=='no_alternative'

def test_user_soc_and_zero_vs_unknown_battery_are_preserved(db_session,monkeypatch):
    user=setup(db_session);install(monkeypatch)
    route=service.plan(db_session,user,payload(soc_start=0))['ranked_routes'][0]
    assert route['soc_start']==0 and route['soc_end_pct']==0
    assert not route['planning_within_reserve'] and route['battery_source']=='user_entered'
    monkeypatch.setattr(service,'battery_basis',lambda *args:dict(context={}))
    result=service.plan(db_session,user,payload())
    assert result['ranked_routes'][0]['ev_kwh_used'] is None
    assert result['ranked_routes'][0]['soc_end_pct'] is None
    assert result['ranked_routes'][0]['distance_km']==8

@pytest.mark.parametrize('bad', [dict(soc_start=float('nan')),dict(arrival_at='2026-12-13T16:00:00'),dict(origin={'lat':float('inf'),'lng':72}),dict(buffer_minutes=-1)])
def test_input_boundaries(bad):
    values=payload().model_dump();values.update(bad)
    with pytest.raises(ValidationError):RoadPlanRequest(**values)

def test_scope_checked_before_any_external_request(db_session,monkeypatch):
    user=setup(db_session)
    monkeypatch.setattr(service,'road_routes',lambda *args:pytest.fail('Foreign fleet caused a provider call'))
    foreign=payload().model_copy(update={'vehicle_id':'private'})
    with pytest.raises(HTTPException) as denied:service.plan(db_session,user,foreign)
    assert denied.value.status_code==403

def test_provider_snaps_geometry_and_duplicates_are_checked(monkeypatch):
    install(monkeypatch);point=payload()
    data=response([road(),road()]);monkeypatch.setattr(service,'_road_response',lambda *args:data)
    assert len(service.road_routes(point.origin,point.destination))==1
    data['waypoints'][0]['distance']=251
    with pytest.raises(HTTPException) as invalid:service.road_routes(point.origin,point.destination)
    assert invalid.value.status_code==422
    data['waypoints'][0]['distance']=1;data['routes']=[road(distance=float('nan'))]
    with pytest.raises(HTTPException):service.road_routes(point.origin,point.destination)
    data['routes']=[dict(geometry='bad geometry',distance=10,duration=10)]
    with pytest.raises(HTTPException):service.road_routes(point.origin,point.destination)
    data['waypoints']=None
    with pytest.raises(HTTPException):service.road_routes(point.origin,point.destination)

def test_provider_not_configured_or_offline_does_not_fall_back(monkeypatch):
    point=payload();monkeypatch.setattr(service,'get_settings',lambda:SimpleNamespace(road_routing_url=None))
    with pytest.raises(HTTPException) as missing:service.road_routes(point.origin,point.destination)
    assert missing.value.status_code==503
    import httpx
    monkeypatch.setattr(httpx.Client,'stream',lambda *args,**kwargs:(_ for _ in ()).throw(httpx.ConnectError('offline')))
    with pytest.raises(HTTPException) as offline:service._road_response('https://unreachable.test','1,2;3,4',1)
    assert offline.value.status_code==503
