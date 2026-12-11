"""Realtime decisions: server evidence only, no network or generative calls."""
from time import perf_counter

from sqlalchemy import select

from app.models import Driver, Telemetry, Vehicle
from app.services.access import assert_driver_access, assert_vehicle_access,assert_driver_scope,assert_vehicle_scope
from app.services.decision_latency import decision_latency
from app.services import road_authority
from app.services.prediction_supervisor import guard_decision, supervise_vehicle, timestamp, utcnow, recheck_vehicle_safety


def _vehicle_assignment_query(driver_id, vehicle_id=None):
    """Require the latest observations on both sides of a driver assignment."""
    recent = (select(Telemetry.vehicle_id, Telemetry.recorded_at, Telemetry.id)
              .where(Telemetry.driver_id == driver_id)
              .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc()).limit(2).cte("recent_assignment"))
    latest = (select(recent.c.vehicle_id, recent.c.recorded_at)
              .order_by(recent.c.recorded_at.desc(), recent.c.id.desc()).limit(1).subquery())
    ambiguous = (select(recent.c.id).where(recent.c.recorded_at == latest.c.recorded_at,
                                         recent.c.vehicle_id != latest.c.vehicle_id).exists())
    current_driver = (select(Telemetry.driver_id).where(Telemetry.vehicle_id == Vehicle.id)
                      .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc()).limit(1)
                      .correlate(Vehicle).scalar_subquery())
    query = (select(Vehicle.id).join(Driver, Driver.fleet_id == Vehicle.fleet_id)
             .join(latest, latest.c.vehicle_id == Vehicle.id)
             .where(Vehicle.is_active.is_(True), Vehicle.deleted_at.is_(None),
                    Driver.id == driver_id, Driver.deleted_at.is_(None),
                    ~ambiguous, current_driver == driver_id))
    if vehicle_id is not None:
        query = query.where(Vehicle.id == vehicle_id)
    return query


def current_vehicle_for_driver(db, driver_id, *, vehicle_id=None):
    return db.scalar(_vehicle_assignment_query(driver_id,vehicle_id))



def resolve_vehicle(db, user, *, vehicle_id=None, driver_id=None):
    driver_id = driver_id or (user.driver_id if user.role == "driver" else None)
    if vehicle_id and driver_id:
        # Access checks and both assignment directions share one fresh statement.
        request=select(1).subquery()
        latest_driver=(select(Telemetry.driver_id).where(Telemetry.vehicle_id==Vehicle.id)
                       .order_by(Telemetry.recorded_at.desc()).limit(1).correlate(Vehicle).scalar_subquery())
        matched=_vehicle_assignment_query(driver_id,vehicle_id).correlate(None).scalar_subquery()
        vehicle,driver,current_id,observed_driver=db.execute(
            select(Vehicle,Driver,matched,latest_driver).select_from(request)
            .outerjoin(Vehicle,Vehicle.id==vehicle_id).outerjoin(Driver,Driver.id==driver_id)
            .execution_options(populate_existing=True)).one()
        assert_vehicle_scope(user,vehicle,observed_driver)
        assert_driver_scope(user,driver)
        return vehicle if current_id is not None and vehicle.fleet_id==driver.fleet_id else None
    vehicle = assert_vehicle_access(db, user, vehicle_id) if vehicle_id else None
    if driver_id is None:
        return vehicle
    driver = assert_driver_access(db, user, driver_id)
    current_id = current_vehicle_for_driver(db, driver_id, vehicle_id=vehicle_id)
    if current_id is None:
        return None
    vehicle = vehicle or assert_vehicle_access(db, user, current_id)
    return vehicle if vehicle.fleet_id == driver.fleet_id else None


def recheck_decision_subject(db, state, driver_id=None):
    current = recheck_vehicle_safety(db, state)
    if current.get("can_authorize") and driver_id and not current_vehicle_for_driver(
        db, driver_id, vehicle_id=current["vehicle_id"]
    ):
        return {
            **current, "mode": "unavailable", "can_authorize": False, "range_lower_km": None,
            "reason_codes": [*current["reason_codes"], "driver_vehicle_assignment_changed"],
        }
    return current


def evidence(db, vehicle, *, _defer_recheck=False):
    if vehicle:
        return supervise_vehicle(db, vehicle, _defer_recheck=_defer_recheck)
    return {'vehicle_id': None, 'mode': 'unavailable', 'source': None, 'can_authorize': False,
            'range_lower_km': None, 'estimated_soc_pct': None, 'reason_codes': ['vehicle_context_required'],
            'expires_at': utcnow().isoformat()+'Z'}


def withdraw_route(result, state, *, status="guidance_unavailable"):
    """Withdraw every consumer-visible approval, including nested display hints."""
    result = {**result, "supervision": state, "decision_authorized": False,
              "recommended_route": None, "fallback_route": None, "all_routes_infeasible": None,
              "route_status": status, "nudge": {"message": "Current journey guidance is unavailable. Check the vehicle display."}}
    def informational(route):
        return {**route, "is_feasible": False, "decision_authorized": False,
                "feasibility_reason": "Current journey guidance is unavailable."}
    result["ranked_routes"] = [informational(route) for route in result.get("ranked_routes", [])]
    if result.get("best_informational_route"):
        result["best_informational_route"] = informational(result["best_informational_route"])
    if result.get("legs"):
        result["legs"] = [informational(route) for route in result["legs"]]
    return result


def guarded_route_scores(db, vehicle, *, origin=None, destination=None, supervision=None, _finalize=True, _road_context=None, _ordered=False):
    started = perf_counter()
    state = supervision if supervision is not None else evidence(db, vehicle, _defer_recheck=True)
    state = guard_decision(state)
    result = {'ranked_routes': [], 'recommended_route': None, 'fallback_route': None,
              'best_informational_route': None, 'all_routes_infeasible': None,
              'route_status': 'battery_unavailable', 'route_source': None,
              'decision_authorized': False, 'supervision': state,
              'nudge': {'message': 'Route confidence is unavailable. Check the vehicle display.'}}
    if state['can_authorize']:
        from app.services.prediction_supervisor import finite
        from app.services.geo import haversine_km
        server_origin = state.get("location")
        if server_origin and origin:
            if not (finite(origin.get("lat")) and finite(origin.get("lng"))) or haversine_km(origin["lat"], origin["lng"], server_origin["lat"], server_origin["lng"]) > .1:
                server_origin = None
        origin = server_origin
        context = _road_context if _ordered else (road_authority.decision_context(db, vehicle, destination) if destination else None)
        if not context or context.get('source') != 'osm_geofabrik_valhalla' or timestamp(context['expires_at']) <= utcnow():
            result.update(route_status='context_unavailable')
            result['nudge']['message'] = 'Route details need refreshing before a recommendation is available.'
        else:
            state = {**state, 'expires_at': min(timestamp(state['expires_at']), timestamp(context['expires_at'])).isoformat()+'Z',
                     'road_reference': {'generation':context['generation'],'revision':context['revision']}}
            road_authority.register_delivery(db,state)
            distance = context.get('distance_km')
            from app.services.prediction_supervisor import finite
            valid = finite(distance) and distance > 0 and not context.get('incident_closure')
            feasible = bool(valid and distance*(1.30 if _ordered else 1.15) <= state['range_lower_km'])
            route = {'route': 'A', 'name': 'Engineering road distance', 'distance_km': distance,
                     'personalized_eta_min': None, 'eta_provenance': 'unavailable', 'road_evidence': context, 'is_feasible': feasible,
                     'feasibility_reason': None if feasible else 'Insufficient verified range or route evidence.',
                     'source': context['source']}
            result.update(ranked_routes=[route], best_informational_route=route,
                          recommended_route=route if feasible else None, all_routes_infeasible=not feasible,
                          decision_authorized=feasible, route_status='route_available' if feasible else 'review_required',
                          route_source=context['source'], supervision=state)
            if _ordered:
                result['legs']=context.get('legs',[])
                result['total_distance_km']=distance
            result['nudge']['message'] = 'Route is within the current planning reserve.' if feasible else 'Review range and charging before this journey.'
    final_state = recheck_vehicle_safety(db, result['supervision']) if _finalize else result['supervision']
    elapsed_ms = (perf_counter()-started)*1000
    result['supervision'] = guard_decision(final_state, elapsed_ms=elapsed_ms)
    if not result['supervision']['can_authorize']:
        result = withdraw_route(result, result['supervision'])
    decision_latency.observe('route', elapsed_ms)
    return result


def guarded_itinerary(db, vehicle, *, pickup, destination=None, supervision=None, _finalize=True):
    # One ordered generation contains both directed legs. A second unrelated
    # cache entry cannot authorize a pickup or silently skip to its destination.
    context = road_authority.decision_context(db, vehicle, destination, pickup=pickup) if destination else None
    # Pass the typed context explicitly rather than changing global state.
    return guarded_route_scores(db, vehicle, destination=destination, supervision=supervision,
                                _finalize=_finalize, _road_context=context, _ordered=True)


def guarded_charging_decision(db, vehicle, *, origin=None, destination=None, pickup=None, supervision=None, _finalize=True):
    started = perf_counter()
    state = supervision if supervision is not None else evidence(db, vehicle, _defer_recheck=True)
    route = guarded_itinerary(db, vehicle, pickup=pickup, destination=destination, supervision=state, _finalize=False) if pickup else guarded_route_scores(db, vehicle, origin=origin, destination=destination, supervision=state, _finalize=False)
    state = route['supervision']
    # No charger provider currently supplies verified availability/compatibility.
    # Do not turn a nearby place into an authorized charging detour.
    direct = route['decision_authorized'] and state['estimated_soc_pct'] >= 25
    result = {'chosen_option': 'OPTION_C' if direct else 'UNAVAILABLE',
              'action': 'continue_delivery' if direct else 'review_required',
              'message': 'Continue on the verified route within the current reserve.' if direct else
                         'Charging guidance needs verified battery and charger data. Availability is not confirmed.',
              'selected_charger': None, 'recommended_charger': None, 'alternatives': [],
              'reason': 'Availability is not confirmed.', 'availability_confirmed': False,
              'decision_authorized': direct, 'supervision': state, 'wait_window': None,
              'route_recommendation': route, 'fallback_used': state['mode'] != 'verified'}
    final_state = recheck_vehicle_safety(db, state) if _finalize else state
    elapsed_ms = (perf_counter()-started)*1000
    result['supervision'] = guard_decision(final_state, elapsed_ms=elapsed_ms)
    if not result['supervision']['can_authorize']:
        result.update(chosen_option='UNAVAILABLE', action='review_required', decision_authorized=False,
                      selected_charger=None, recommended_charger=None, message='Current charging guidance is unavailable. Check the vehicle display.')
        result['route_recommendation'] = withdraw_route(result['route_recommendation'], result['supervision'])
    decision_latency.observe('charging', elapsed_ms)
    return result
