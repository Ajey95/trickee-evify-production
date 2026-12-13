"""Published station locations, separate from estimated charging purchases."""
from __future__ import annotations

import json
import math
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from app.services.geo import haversine_km


@lru_cache(maxsize=1)
def station_catalog():
    return json.loads((Path(__file__).parents[1] / 'data/charging_stations_india.json').read_text(encoding='utf-8'))


def _coordinate(lat, lng):
    return (type(lat) in (int, float) and type(lng) in (int, float)
            and math.isfinite(lat) and math.isfinite(lng)
            and -90 <= lat <= 90 and -180 <= lng <= 180 and (lat != 0 or lng != 0))


def nearby_stations(vehicles: list[dict], start: date, end: date, radius_m: int, *, catalog=None):
    catalog = station_catalog() if catalog is None else catalog
    centers, excluded = [], []
    for vehicle in vehicles:
        location = vehicle.get('presentation', {}).get('location') or {}
        candidates = [location] if location.get('evidence_status') == 'provider_recorded' else []
        # Retained stop coordinates come from qualified provider samples, even when a later day's work area is estimated.
        if vehicle.get('activity_version') == 'dataset-activity-v2':
            candidates += [dict(latitude=s.get('lat'), longitude=s.get('lng'), observed_at=s.get('observed_at'))
                           for day in vehicle.get('days', []) for s in day.get('stop_samples', [])]
        qualified = []
        for candidate in candidates:
            try:
                observed = datetime.fromisoformat((candidate.get('observed_at') or '').replace('Z', '+00:00'))
                if observed.tzinfo is not None and start <= observed.astimezone(ZoneInfo('Asia/Kolkata')).date() <= end and _coordinate(candidate.get('latitude'), candidate.get('longitude')):
                    qualified.append((observed, candidate))
            except (ValueError, TypeError):
                continue
        identity = {'vehicle_id': vehicle['vehicle_id'], 'vehicle_code': vehicle['source_vehicle']}
        if not qualified:
            excluded.append({**identity, 'reason': 'No usable recorded search position for this selection'})
            continue
        location = max(qualified, key=lambda item: item[0])[1]
        centers.append({**identity, 'lat': location['latitude'], 'lng': location['longitude'],
                        'observed_at': location['observed_at'], 'geographic_meaning': location.get('geographic_meaning', 'unconfirmed')})

    stations, seen = [], set()
    for station in catalog['stations']:
        if station['id'] in seen or not _coordinate(station.get('lat'), station.get('lng')):
            continue
        seen.add(station['id'])
        nearby = []
        for center in centers:
            distance = haversine_km(center['lat'], center['lng'], station['lat'], station['lng']) * 1000
            if distance <= radius_m:
                nearby.append({**center, 'distance_m': round(distance)})
        if nearby:
            nearby.sort(key=lambda c: (c['distance_m'], c['vehicle_id']))
            stations.append({**station, 'distance_m': nearby[0]['distance_m'], 'nearby_vehicles': nearby,
                             'distance_basis': 'Straight-line distance from recorded coordinates; physical proximity is unconfirmed'})
    stations.sort(key=lambda s: (s['distance_m'], s['id']))
    return {'stations': stations, 'radius_m': radius_m, 'searched_vehicles': centers, 'excluded_vehicles': excluded,
            'catalog': {k: v for k, v in catalog.items() if k != 'stations'}, 'catalog_station_count': len(catalog['stations']),
            'note': 'Published station listings around recorded coordinates. Vehicle coordinate geography is unconfirmed. Coverage is partial; current availability, connector compatibility and tariffs need checking.'}


def nearest_station_context(vehicles, start, end, *, catalog=None):
    """Rank against each vehicle's own position, never the fleet's nearest station."""
    if not vehicles:
        return {}
    radius=25000
    try:
        search=nearby_stations(vehicles,start,end,radius,catalog=catalog)
        centers={row['vehicle_id']:row for row in search['searched_vehicles']}
        excluded={row['vehicle_id']:row['reason'] for row in search['excluded_vehicles']}
        result={}
        for vehicle in vehicles:
            vid=vehicle['vehicle_id'];center=centers.get(vid)
            candidates=[(match['distance_m'],station['id'],station) for station in search['stations']
                        for match in station['nearby_vehicles'] if match['vehicle_id']==vid]
            nearest=min(candidates,key=lambda item:(item[0],item[1])) if candidates else None
            result[vid]=dict(status='candidate' if nearest else 'needs_verification',radius_m=radius,
                position=center,catalog=search['catalog'],
                station={k:nearest[2].get(k) for k in ('id','name','address','operator','access','connections','published_status','source','source_url','source_updated_at')} if nearest else None,
                distance_m=nearest[0] if nearest else None,
                reason='Closest published station to this vehicle’s selected-period position; physical proximity needs verification.' if nearest else
                    'No listed station within 25 km of this recorded position. Catalogue coverage is partial.' if center else excluded.get(vid,'No qualified position available.'),
                note='Latest available position in the selected period, not an alert-time or current location. Straight-line distance is not a road route. Confirm geographic meaning, access, connector compatibility and availability before travel.')
        return result
    except (OSError,ValueError,TypeError,KeyError):
        # Station lookup must not take the shared financial dataset offline.
        return {v['vehicle_id']:dict(status='needs_verification',station=None,position=None,distance_m=None,radius_m=radius,
            reason='Station catalogue could not be read. Retry later or check with the station operator.') for v in vehicles}
