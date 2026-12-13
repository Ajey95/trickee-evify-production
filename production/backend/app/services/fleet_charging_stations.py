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


def sample_chargers(activity):
    """Closest published listing per retained fix within 5 km, keyed by sample time."""
    result = {}
    for point in activity.get('coordinate_samples') or []:
        lat, lng = point.get('lat'), point.get('lng')
        if point.get('evidence_status') != 'provider_recorded' or not _coordinate(lat, lng):
            continue
        best = 5.0
        for station in station_catalog()['stations']:
            if not _coordinate(station.get('lat'), station.get('lng')) or abs(station['lat'] - lat) > .05:
                continue
            km = haversine_km(lat, lng, station['lat'], station['lng'])
            if km <= best:
                best = km
                result[point['observed_at']] = dict(name=station['name'], distance_m=round(km * 1000),
                                                    source_url=station['source_url'])
    return result
