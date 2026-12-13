"""Selected-point road previews. No historical journey or driving authority is asserted."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
import json
import math
from time import monotonic
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from app.config import get_settings
from app.models.finance import FinanceAsset
from app.services.access import assert_vehicle_access, assert_driver_access
from app.services.soc_energy_planning import asset_plan, route_plan_from_basis

TZ = ZoneInfo('Asia/Kolkata')


@lru_cache(maxsize=4)
def _routing_identity(audience, bucket):
    # Cloud Run service identity; never reuse an application user's session.
    try:
        with httpx.Client(timeout=3, follow_redirects=False, trust_env=False) as client:
            response = client.get('http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity',
                                  params={'audience': audience, 'format': 'full'}, headers={'Metadata-Flavor': 'Google'})
            response.raise_for_status()
            token = response.text.strip()
            if response.headers.get('Metadata-Flavor') != 'Google' or len(token) > 20000 or len(token.split('.')) != 3:
                raise ValueError('Invalid service identity response')
            return token
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(503, 'Road routing service identity is unavailable') from error


def routing_headers(base):
    headers = {'User-Agent': 'TrickeeRouteIntel/1.0 (+https://trickee.co.in)'}
    audience = getattr(get_settings(), 'road_routing_audience', None)
    if audience:
        if not base.startswith('https://') or audience != base.rstrip('/'):
            raise HTTPException(503, 'Road routing service identity configuration needs verification')
        headers['Authorization'] = 'Bearer ' + _routing_identity(audience, int(monotonic() // 300))
    return headers


@lru_cache(maxsize=128)
def _road_response(base, coordinates, bucket):
    # Small process-local, 30s road cache; no telemetry, finance data or provider key.
    try:
        with httpx.Client(timeout=httpx.Timeout(8, connect=3), follow_redirects=False, headers=routing_headers(base)) as client:
            with client.stream('GET', base.rstrip('/')+'/route/v1/driving/'+coordinates,
                               params=dict(alternatives='true', geometries='geojson', overview='simplified', steps='false')) as response:
                response.raise_for_status()
                body=bytearray()
                for block in response.iter_bytes():
                    body.extend(block)
                    if len(body)>2_000_000:raise ValueError('Road response exceeds preview limit')
        data=json.loads(body)
        if not isinstance(data,dict) or data.get('code')!='Ok' or not data.get('routes'):raise ValueError('No road route connects the selected points')
        return {**data,'received_at':datetime.now(timezone.utc).isoformat()}
    except (httpx.HTTPError,ValueError,TypeError) as error:
        raise HTTPException(503,'Road routing unavailable; no work-trip or straight-line replacement was used') from error


def road_routes(origin,destination):
    base=get_settings().road_routing_url
    if not base:raise HTTPException(503,'Road routing is not configured; set ROAD_ROUTING_URL to the approved OSRM-compatible service')
    coordinates=';'.join(f"{p.lng:.6f},{p.lat:.6f}" for p in (origin,destination))
    data=_road_response(base,coordinates,int(monotonic()//30))
    waypoints=data.get('waypoints',[])
    if not isinstance(waypoints,list) or len(waypoints)!=2 or any(not isinstance(w,dict) or not isinstance(w.get('distance'),(int,float)) or not math.isfinite(w['distance']) or not 0<=w['distance']<=250 for w in waypoints):
        raise HTTPException(422,'A selected point is more than 250 m from a routable road; move the marker onto a road')
    if not isinstance(data.get('routes'),list):raise HTTPException(503,'Road provider returned an invalid route collection')
    routes=[]
    for candidate in data['routes'][:3]:
        if not isinstance(candidate,dict):continue
        distance=candidate.get('distance');seconds=candidate.get('duration');geometry=candidate.get('geometry') or {}
        if not isinstance(geometry,dict):continue
        points=geometry.get('coordinates') or []
        if (not isinstance(distance,(int,float)) or not math.isfinite(distance) or not 0<distance<=500000
                or not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or seconds<=0
                or geometry.get('type')!='LineString' or not isinstance(points,list) or not 2<=len(points)<=20000
                or any(not isinstance(p,list) or len(p)!=2 or any(not isinstance(x,(int,float)) or not math.isfinite(x) for x in p) or abs(p[0])>180 or abs(p[1])>90 for p in points)):
            continue
        identity=sha256(json.dumps(points,separators=(',',':')).encode()).hexdigest()[:20]
        if any(r['route_id']==identity for r in routes):continue
        routes.append(dict(route_id=identity,route=identity,name=f'Road option {len(routes)+1}',route_name=f'Road option {len(routes)+1}',
            distance_km=distance/1000,duration_min=seconds/60,personalized_eta_min=seconds/60,avg_speed_kmh=distance/seconds*3.6,
            geometry=geometry,snapped_waypoints=waypoints,provider_received_at=data.get('received_at'),road_source='OSRM / OpenStreetMap',eta_source='Road-network speed estimate; no live traffic',is_feasible=None,is_ev_optimal=False))
    if not routes:raise HTTPException(422,'No usable road route within the 500 km planning limit')
    return routes


def battery_basis(db,user,vehicle,payload,now):
    asset=db.query(FinanceAsset).filter(FinanceAsset.operational_vehicle_id==vehicle.id,FinanceAsset.source=='dealer-demo-history').first()
    if asset and user.role in ('fleet_operator','trickee_admin'):
        from app.services.finance_access import require_finance_scope
        scope=require_finance_scope(db,user,asset.partner_id)
        base=asset_plan(db,scope,asset.id,0,payload.reserve_pct,end=payload.evidence_end,now=now)
        context=dict(base['context'])
        context.update(baseline_soc=base.get('planning_soc'),baseline_at=base.get('as_of'),baseline_source=base.get('source'))
    else:
        base={};context=dict(capacity_kwh=vehicle.battery_capacity_kwh,wh_per_km=None)
    base['context']=context
    return base


def departure_for(route,payload,now):
    arrival=payload.arrival_at
    depart=arrival-timedelta(minutes=route['duration_min']+payload.buffer_minutes) if arrival else now
    expected=depart+timedelta(minutes=route['duration_min'])
    timing=dict(recommended_departure=depart.astimezone(TZ).strftime('%d %b %Y, %H:%M IST'),departure_at=depart.isoformat(),
        expected_arrival=expected.isoformat(),requested_arrival=arrival.isoformat() if arrival else None,buffer_applied_min=payload.buffer_minutes if arrival else 0,
        late_by_minutes=max(0,(now-depart).total_seconds()/60) if arrival else 0,
        message='Departure = arrival deadline − selected road ETA − chosen buffer. No live traffic or charging time is included; review charging separately.' if arrival else 'Departure is now; arrival uses the selected road ETA. No live traffic or charging time is included.')
    energy=route.get('energy_plan') or {}
    if energy.get('status')!='available':timing['message']+=' Battery evidence is unavailable; this is travel-only timing.'
    elif energy['charge']['action']!='enough_for_trip':timing['message']+=' Charging or an intermediate stop is required; complete that plan before departure.'
    return timing


def plan(db,user,payload,*,reroute=False):
    vehicle=assert_vehicle_access(db,user,payload.vehicle_id)
    if payload.driver_id:
        driver=assert_driver_access(db,user,payload.driver_id)
        if driver.fleet_id!=vehicle.fleet_id:raise HTTPException(403,'Driver and vehicle must belong to the same fleet')
    now=datetime.now(timezone.utc)
    if payload.origin==payload.destination:raise HTTPException(422,'Choose different start and destination points')
    routes=road_routes(payload.origin,payload.destination)
    base=battery_basis(db,user,vehicle,payload,now)
    for route in routes:
        energy=route_plan_from_basis(base,route['distance_km'],payload.reserve_pct,now,payload.soc_start)
        route.update(energy_plan=energy,ev_kwh_used=float(energy['required_battery_kwh']) if energy.get('required_battery_kwh') is not None else None,
            soc_end_pct=float(energy['arrival_soc']) if energy.get('arrival_soc') is not None else None,
            soc_start=float(energy['planning_soc']) if energy.get('planning_soc') is not None else None,
            soc_required_pct=float(energy['required_battery_kwh'])/float(energy['capacity_kwh'])*100 if energy.get('capacity_kwh') else None,
            range_remaining_km=max(0,float(energy['range_km'])-route['distance_km']) if energy.get('range_km') is not None else None,
            planning_within_reserve=energy['status']=='available' and energy['charge']['action']=='enough_for_trip',
            feasibility_reason='Planning estimate only; driving permission and current vehicle condition are not established',battery_source=energy.get('source'),battery_as_of=energy.get('as_of'))
    for route in routes:
        energy=route['energy_plan'];charge=energy['charge']
        if energy['status']=='available':
            route['destination_charge_plan']=dict(needed=charge['action']!='enough_for_trip',current_soc_pct=route['soc_start'],destination_soc_required_pct=route['soc_required_pct'],buffer_pct=payload.reserve_pct,target_soc_pct=float(charge['target_soc']),top_up_soc_pct=max(0,float(charge['target_soc'])-route['soc_start']),charge_minutes=None,message='Intermediate charging or a shorter leg is required.' if charge['action']=='split_trip' else f"Battery top-up needed: {charge['battery_kwh']} kWh. Charging time requires separately supported charger power." if charge['action']=='charge_before_trip' else 'Within the estimated battery and reserve budget.')
    routes.sort(key=lambda r:(not r['planning_within_reserve'],r['duration_min']))
    for index,route in enumerate(routes):route['rank']=index+1
    selected=next((r for r in routes if r['route_id']==payload.selected_route_id),routes[0])
    alternate=next((r for r in routes if r['route_id']!=payload.selected_route_id ),None) if reroute and payload.selected_route_id else None
    original=selected
    if payload.incident_delay_minutes and alternate and alternate['duration_min']>=original['duration_min']+payload.incident_delay_minutes:alternate=None
    if alternate:selected=alternate
    for route in routes:route['departure']=departure_for(route,payload,now)
    timing=dict(selected['departure'])
    if reroute:timing['message']=('An alternative road route was found; review its ETA and battery budget. Road closures and live traffic are not confirmed.' if alternate else 'No different road alternative was returned. The current route was refreshed; no reroute was invented.')
    return dict(vehicle_id=vehicle.id,driver_id=payload.driver_id,ranked_routes=routes,selected_route_id=selected['route_id'],best_informational_route=selected,
        recommended_route=None,recommended_reroute=alternate,decision_authorized=False,route_status='road_preview_ready',route_source='OSRM / OpenStreetMap',
        generated_at=now.isoformat(),expires_at=(now+timedelta(seconds=120)).isoformat(),nudge=timing,
        battery_evidence=dict(source=base.get('source'),as_of=base.get('as_of'),reasons=base.get('reasons',[]),model_version=base.get('model_version')),
        message='Road geometry and distance are routing-provider results, not measured historical journeys. ETA and battery use are estimates. Dataset GPS geography may be masked; verify selected coordinates. Generic driving profile does not certify commercial-vehicle access.',
        delay_comparison=dict(assumed_delay_min=payload.incident_delay_minutes,original_road_eta_min=original['duration_min'],assumed_delayed_eta_min=original['duration_min']+payload.incident_delay_minutes,alternative_road_eta_min=alternate['duration_min'] if alternate else None) if reroute else None,
        attribution='© OpenStreetMap contributors · OSRM',reroute_status='alternative_available' if alternate else 'no_alternative' if reroute else None)
