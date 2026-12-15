"""Read-only journey projections; recorded inputs and planning seeds stay distinct."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D, ROUND_CEILING
from hashlib import sha256
from math import asin, cos, radians, sin, sqrt
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.services import fleet_week_data
from app.services.activity_metrics import recorded_stationary, finite
from app.services.driving_score import driving_score
from app.services.fleet_week_plan import WeekTerms, TZ, charging_steps
from app.services.soc_energy_planning import calculate_plan, number, stamp
from app.services.soc_history import reading_reason

VERSION = 'journey-forecast-v1'
STYLE = {'smooth': D('1'), 'mixed': D('1.1'), 'harsh': D('1.25')}
# Explicit planning locations, never inferred current GPS or historical station visits.
PLACES = [(21.1702, 72.8311), (21.2131, 72.8708), (21.2244, 72.8313),
          (21.1959, 72.7925), (21.2045, 72.8402), (21.1700, 72.8526)]


class JourneyInput(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    vehicle_id: str = Field(min_length=1, max_length=64)
    history_start: date
    history_end: date
    origin_lat: float = Field(ge=-90, le=90)
    origin_lng: float = Field(ge=-180, le=180)
    destination_lat: float = Field(ge=-90, le=90)
    destination_lng: float = Field(ge=-180, le=180)
    opening_soc: D | None = Field(default=None, ge=0, le=100, decimal_places=2)
    reserve_pct: D = Field(default=D(15), ge=5, le=50, decimal_places=2)
    charger_kw: D = Field(default=D('2.2'), ge=D('.2'), le=150, decimal_places=2)
    style: Literal['history', 'smooth', 'mixed', 'harsh'] = 'history'
    departure_at: datetime | None = None
    include_charging: bool = False
    selected_route_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode='after')
    def valid_period(self):
        if self.history_end < self.history_start or (self.history_end-self.history_start).days > 365:
            raise ValueError('Choose up to 366 days of source history')
        if (self.origin_lat, self.origin_lng) == (self.destination_lat, self.destination_lng):
            raise ValueError('Choose different start and destination points')
        if self.departure_at and self.departure_at.tzinfo is None:
            raise ValueError('Departure must include a timezone')
        return self


def field(value, evidence, basis, observed_at=None):
    return dict(value=float(value), evidence=evidence, basis=basis, observed_at=observed_at)


def prepare(context, profile, code, source=None):
    """Fill only this projection. Never save seeds into provider/financial tables."""
    result = deepcopy(context)
    source = source or {}
    inventory = result['inventory']
    index = int(sha256(code.encode()).hexdigest()[:8], 16)
    inputs = {}
    for key, low, high, fallback in [('capacity_kwh', D('.5'), D(150), D('8.4')),
                                     ('wh_per_km', D(10), D(1000), D(45))]:
        value = number(inventory.get(key))
        supplied = value is not None and low <= value <= high
        if not supplied:
            value = number((profile.get('scenario') or {}).get('usable_kwh')) if key == 'capacity_kwh' else number((profile.get('work_alignment') or {}).get('rates', {}).get('baseline_wh_per_km'))
            if value is None or not low <= value <= high:
                value = fallback
        inventory[key] = str(value)
        inputs[key] = field(value, 'estimated', inventory.get('consumption_source') or 'Retained vehicle planning reference' if supplied else 'Retained profile or explicit planning seed')
    closes = [r for r in (source.get('closing_observations') or {}).values()
              if reading_reason(stamp(r.get('at')), finite(r.get('value')), r) is None]
    latest = max(closes, key=lambda r: stamp(r['at']), default=None)
    soc = number(latest['value']) if latest else number(inventory.get('baseline_soc'))
    if soc is None or not 0 <= soc <= 100:
        soc = D(55 + index % 21)
        at = None
        basis = 'Repeatable vehicle-specific starting-SOC planning seed'
    else:
        at = latest['at'] if latest else inventory.get('baseline_at')
        basis = 'Qualified provider SOC at its original timestamp' if latest else 'Dated battery inventory from the shared work ledger'
    inputs['opening_soc'] = field(soc, 'provider_recorded' if latest else 'estimated', basis, at)
    inventory.update(baseline_soc=str(soc), baseline_at=at, baseline_source='provider_recorded' if latest else 'seeded_inventory')
    exposures = (profile.get('scenario') or {}).get('insurance') or {}
    score = driving_score(exposures.get('braking_events'), exposures.get('acceleration_events'),
                          exposures.get('moving_seconds', (exposures.get('eligible_trips') or 0)*720), exposures.get('eligible_trips'),
                          qualified=True, provenance='declared_scenario')
    style = {'Smooth': 'smooth', 'Normal': 'mixed', 'Harsh': 'harsh'}.get(score['style'])
    style = style or ['smooth', 'mixed', 'harsh'][index % 3]
    pace = source.get('pace_summary') or []
    km = sum((D(str(r.get('km') or 0)) for r in pace), D(0))
    seconds = sum((D(str(r.get('moving_seconds') or 0)) for r in pace), D(0))
    speed = km / seconds * 3600 if km > 0 and seconds > 0 else number(result.get('speed_kmh'))
    speed = max(D(8), min(D(45), speed or D(22)))
    inputs['speed_kmh'] = field(speed, 'calculated' if seconds > 0 else 'estimated',
        'Source-bound movement pace, bounded 8–45 km/h for the planning route' if seconds > 0 else 'Own work-history pace or retained 22 km/h reference')
    result.update(inputs=inputs, behaviour=dict(style=style, evidence='estimated',
        basis='Retained assumed braking/acceleration profile' if score['value'] is not None else 'Repeatable vehicle-specific planning profile',
        attribution='Vehicle behaviour estimate; a verified individual-driver assignment is not established.',
        rate_includes_style=True, factors={k: str(v) for k, v in STYLE.items()}))
    # Unconfirmed/masked provider coordinates are not automatically treated as road locations.
    result['locations'] = [dict(lat=lat, lng=lng, label=f'Estimated planning {"start" if i == 0 else "destination"}', evidence_status='estimated')
        for i, (lat, lng) in enumerate([PLACES[index % len(PLACES)], PLACES[(index+1) % len(PLACES)]])]
    if not result.get('history'):
        end=date.fromisoformat(result['source']['history_end'])
        start=max(date.fromisoformat(result['source']['history_start']),end-timedelta(days=6))
        result['history']=[dict(date=str(start+timedelta(days=i)),km=str(25+index%31),partial_coverage=True,evidence_status='estimated') for i in range((end-start).days+1)]
        result['source'].update(forecast_distance_basis='Estimated vehicle planning profile; own covered work history is missing',seeded_history_days=len(result['history']))
    result['source']['planning_seed_version'] = VERSION
    return result


def context(db, user, vehicle_id, start, end, now=None):
    now = now or datetime.now(timezone.utc)
    terms = WeekTerms(vehicle_id=vehicle_id, start_date=now.astimezone(TZ).date(), history_start=start, history_end=end)
    base = fleet_week_data.context(db, user, terms)
    asset, _ = fleet_week_data.linked(db, user, vehicle_id)[0]
    source = recorded_stationary(asset, start, end, include_closing=True, include_pace=True) or {}
    result = prepare(base, (asset.mapping or {}).get('dealer_profile') or {}, asset.external_asset_id, source)
    result['source']['provider_read_reason'] = source.get('reason')
    return result


def model_evidence(db, user, vehicle_id):
    from app.routers.soc5 import internal, vehicle_subject
    subject = vehicle_subject(db, user, vehicle_id)
    try:
        return internal('/v1/vehicle', subject, timeout=3)
    except HTTPException as error:
        if error.status_code not in (409, 422, 429, 503):
            raise
        return dict(forecasts=[], reason='Vehicle-history energy estimate used while model inputs or service need review.')


def model_prefix(evidence, opening, capacity, duration, now, departure, include_charging):
    result = dict(applied=False, status='history_estimate', reason='Uses the vehicle-history energy estimate.', horizon_minutes=5)
    forecasts = evidence.get('forecasts') or []
    if not isinstance(forecasts, list) or not forecasts or not isinstance(forecasts[0], dict):
        return result
    f = forecasts[0]
    issued, target = stamp(f.get('issued_at')), stamp(f.get('target_at'))
    start = number(f.get('observed_start_soc'))
    lead = f.get('lead') if isinstance(f.get('lead'), dict) else {}
    result.update(reference_mode=f.get('mode'), model_version=lead.get('model_version'), forecast_id=f.get('forecast_id'), issued_at=f.get('issued_at'), target_at=f.get('target_at'))
    if f.get('mode') != 'live':
        result.update(status='archived_reference', reason='Archived trained-model results are retained in model details; they are not a fresh prediction for this departure.')
        return result
    if (not issued or not target or (target-issued).total_seconds() != 300 or not issued <= now < target
            or (now-issued).total_seconds() > 300 or not isinstance(evidence.get('profile'),dict) or evidence['profile'].get('live_verified') is not True
            or abs((departure-now).total_seconds()) > 60 or include_charging):
        result['reason'] = 'Model timing does not match this departure; vehicle-history energy estimate used.'
        return result
    value = number(lead.get('predicted_soc'))
    if lead.get('status') != 'ok' or not lead.get('model_version') or not lead.get('checksum') or start is None or value is None or not 0 <= start <= 100 or not 0 <= value <= 100 or abs(start-opening) > 2 or not 0 <= start-value <= 15:
        result['reason'] = 'Model status, starting SOC or driving-only change does not qualify for this journey; history estimate used.'
        return result
    # Only the unexpired part of the five-minute horizon is applied, never recursively extended.
    minutes = min(D(str(duration)), D(str((target-now).total_seconds()/60)))
    result.update(applied=True, status='model_assisted', minutes=float(minutes),
        battery_kwh=str(capacity*(start-value)/100*minutes/D(5)),
        reason='Trained-model consumption informs only the remaining qualified five-minute window; later travel uses vehicle-history consumption. One 15% energy margin applies.')
    return result


def estimated_route(payload, context):
    lat1, lat2 = radians(payload.origin_lat), radians(payload.destination_lat)
    delta = radians(payload.destination_lng-payload.origin_lng)
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin(delta/2)**2
    km = 6371*2*asin(min(1, sqrt(max(0, h))))*1.30
    if not .01 <= km <= 500:
        raise HTTPException(422, 'Choose distinct planning locations within 500 km')
    key = sha256(str((payload.origin_lat, payload.origin_lng, payload.destination_lat, payload.destination_lng)).encode()).hexdigest()[:20]
    return dict(route_id='estimated-'+key, distance_km=km, duration_min=km/context['inputs']['speed_kmh']['value']*60,
                geometry=None, evidence='estimated', name='Estimated planning route',
                basis='Selected-point straight-line distance × 1.30 and vehicle pace; road routing needs confirmation. No road geometry is fabricated.')


def calculate(context, payload, route, evidence, now):
    departure = payload.departure_at or now
    if not now-timedelta(minutes=5) <= departure <= now+timedelta(days=90):
        raise HTTPException(422, 'Choose departure now or within the next 90 days')
    departure = max(now, departure).astimezone(TZ)
    opening = payload.opening_soc if payload.opening_soc is not None else D(str(context['inputs']['opening_soc']['value']))
    capacity = D(context['inventory']['capacity_kwh'])
    base_rate = D(context['inventory']['wh_per_km'])
    baseline_style = context['behaviour']['style']
    selected_style = baseline_style if payload.style == 'history' else payload.style
    # Existing net consumption already contains the retained style; adjust only by its ratio.
    factor = STYLE[selected_style]/STYLE[baseline_style]
    rate = base_rate*factor
    km, duration = D(str(route['distance_km'])), D(str(route['duration_min']))
    if not km.is_finite() or not duration.is_finite() or not 0<km<=500 or not 0<duration<=2880:
        raise HTTPException(422, 'Choose a journey within 500 km and 48 hours')
    model = model_prefix(evidence, opening, capacity, duration, now, departure, payload.include_charging)
    opening_at=stamp(context['inputs']['opening_soc'].get('observed_at'))
    if model['applied'] and payload.opening_soc is None and (opening_at is None or not 0<=(now-opening_at).total_seconds()<=600):
        model.update(applied=False,status='history_estimate',reason='Starting SOC is dated or seeded; enter a current reading to align the short-term model with this departure.')
    prefix_minutes = D(str(model.get('minutes') or 0)) if model['applied'] else D(0)
    prefix_km = km*prefix_minutes/duration if duration > 0 else D(0)
    prefix_energy = D(model['battery_kwh']) if model['applied'] else D(0)
    net = (km-prefix_km)*rate/1000+prefix_energy
    effective_rate = net/km*1000
    # Zero predicted near-term consumption is a known zero, not missing consumption.
    planning_context = dict(context['inventory'], wh_per_km=str(max(D('.000001'), effective_rate)),
                            baseline_soc=str(opening), baseline_at=now.isoformat())
    uncharged = calculate_plan(planning_context, {}, km, payload.reserve_pct, now)
    # The target SOC is rounded up by the shared engine. Reusing rounded kWh could leave
    # a small second top-up after charging, so retain exact target-derived quantity here.
    need = capacity*max(D(0), D(uncharged['charge']['target_soc'])-opening)/100
    steps = charging_steps(capacity*opening/100, need, capacity, payload.charger_kw, D('.9'))
    charging_minutes = sum(s[1] for s in steps)
    applied = payload.include_charging and bool(steps)
    charged = sum((s[0] for s in steps), D(0)) if applied else D(0)
    start_soc = min(D(100), opening+charged/capacity*100)
    planning_context['baseline_soc'] = str(start_soc)
    energy = calculate_plan(planning_context, {}, km, payload.reserve_pct, now)
    driving_start = departure+timedelta(minutes=charging_minutes if applied else 0)
    arrival = driving_start+timedelta(minutes=float(duration))
    points = [dict(time=int(departure.timestamp()*1000), soc=float(opening), activity='charging' if applied else 'driving')]
    cursor = departure
    stock = opening
    if applied:
        for gain, minutes, _ in steps:
            cursor += timedelta(minutes=minutes)
            stock += gain/capacity*100
            points.append(dict(time=int(cursor.timestamp()*1000), soc=round(float(stock), 4), activity='charging'))
    marks = sorted({D(0), duration, prefix_minutes} | {duration*D(i)/24 for i in range(1, 24)})
    # Sample the same margin-adjusted budget used by cards; include the model boundary explicitly.
    engine_energy = D(energy['route_km'])*D(energy['consumption_wh_per_km'])*D('1.15')/1000
    energy['journey_energy_kwh'] = str(engine_energy)
    raw_total = net*D('1.15')
    for minute in marks:
        if minute == 0:
            continue
        if model['applied'] and prefix_minutes > 0 and minute <= prefix_minutes:
            spent = prefix_energy*minute/prefix_minutes*D('1.15')
        else:
            distance = km*max(D(0), minute-prefix_minutes)/duration
            spent = (prefix_energy+distance*rate/1000)*D('1.15')
        spent = engine_energy*spent/raw_total if raw_total > 0 else engine_energy*minute/duration
        soc = max(D(0), start_soc-spent/capacity*100)
        if minute == duration:
            soc = D(energy['arrival_soc'])
        points.append(dict(time=int((driving_start+timedelta(minutes=float(minute))).timestamp()*1000), soc=round(float(soc), 4), activity='driving'))
    points = sorted({p['time']: p for p in points}.values(), key=lambda p: p['time'])
    source_input = deepcopy(context['inputs'])
    if payload.opening_soc is not None:
        source_input['opening_soc'] = field(opening, 'user_entered', 'User-entered planning starting SOC')
    source_input.update(reserve_pct=field(payload.reserve_pct, 'user_entered', 'Selected planning reserve'),
        charger_kw=field(payload.charger_kw, 'user_entered', 'Selected charger wall power; access assumed'))
    last_range = max(D(0), D(energy['range_km'])-km)
    return dict(version=VERSION, calculated_at=now.isoformat(), evidence_status='estimated', vehicle=context['vehicle'],
        source=context['source'], inputs=source_input, behaviour={**context['behaviour'], 'selected_style': selected_style,
            'relative_energy_factor': str(factor), 'selection_evidence': 'estimated' if payload.style == 'history' else 'user_entered',
            'method': 'History already includes its retained style. Overrides adjust by selected style factor ÷ retained style factor; the ML prefix is not adjusted twice.'},
        model=model, route=route, opening_soc=float(opening), departure_soc=float(start_soc),
        requested_departure=departure.isoformat(), departure_at=driving_start.isoformat(), arrival_at=arrival.isoformat(),
        arrival_soc=float(energy['arrival_soc']), range_km=float(energy['range_km']), remaining_range_km=float(last_range),
        reserve_pct=float(payload.reserve_pct), energy_plan=energy, points=points,
        charging=dict(applied=applied, minutes=charging_minutes, battery_kwh=float(sum((s[0] for s in steps),D(0))),
            wall_kwh=float((sum((s[0] for s in steps),D(0))/D('.9')).quantize(D('.01'),rounding=ROUND_CEILING)), action=uncharged['charge']['action']),
        status='intermediate_charge_required' if energy['charge']['action'] == 'split_trip' else 'charge_required' if energy['charge']['action'] != 'enough_for_trip' else 'within_planning_budget',
        decision_authorized=False,
        method='Estimated journey budget over selected road or explicitly estimated distance. Starting SOC, style, reserve and source time are shared by cards, graph and CSV. Charging losses and the 15% consumption margin apply once. No bank/financial ledger or provider observation is changed.')


def preview(db, user, payload, now=None):
    now = now or datetime.now(timezone.utc)
    if payload.departure_at and not now-timedelta(minutes=5)<=payload.departure_at<=now+timedelta(days=90):
        raise HTTPException(422, 'Choose departure now or within the next 90 days')
    data = context(db, user, payload.vehicle_id, payload.history_start, payload.history_end, now)
    evidence = model_evidence(db, user, payload.vehicle_id)
    from app.routers.routes import Location
    from app.services.road_route_plan import road_routes
    try:
        routes = road_routes(Location(lat=payload.origin_lat, lng=payload.origin_lng), Location(lat=payload.destination_lat, lng=payload.destination_lng))
        routes = [{**r, 'evidence': 'calculated', 'basis': 'OSRM road geometry/distance; travel time is estimated without live traffic'} for r in routes]
    except HTTPException as error:
        if error.status_code != 503:
            raise
        routes = [estimated_route(payload, data)]
    route = next((r for r in routes if r['route_id'] == payload.selected_route_id), routes[0])
    result = calculate(data, payload, route, evidence if isinstance(evidence, dict) else {}, now)
    result['routes'] = routes
    return result
