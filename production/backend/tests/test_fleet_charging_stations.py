import copy
from datetime import date

import pytest
from fastapi import HTTPException

from app.models import User
from app.services.fleet_charging_stations import nearby_stations, station_catalog


def vehicle(id='one', lat=28.32, lng=77.32, status='provider_recorded', at='2026-12-06T12:00:00Z'):
    return {'vehicle_id': id, 'source_vehicle': id, 'presentation': {'location': {
        'latitude': lat, 'longitude': lng, 'observed_at': at, 'evidence_status': status, 'geographic_meaning': 'unconfirmed'}}}


def test_station_union_distances_scope_no_duplicates_and_no_input_mutation():
    stations = [{'id': 'a', 'lat': 28.321, 'lng': 77.32, 'name': 'Named station'}, {'id': 'outside', 'lat': 30, 'lng': 77}]
    catalog = {'source': 'Test provider', 'stations': stations + [stations[0]]}
    vehicles = [vehicle(), vehicle('two', lat=28.322)]
    before = copy.deepcopy((vehicles, catalog)); day = date(2026, 12, 6)
    result = nearby_stations(vehicles, day, day, 1000, catalog=catalog)
    assert len(result['stations']) == 1 and result['stations'][0]['id'] == 'a'
    assert result['stations'][0]['distance_m'] == 111
    assert len(result['stations'][0]['nearby_vehicles']) == 2
    assert result['searched_vehicles'][0]['observed_at'] == '2026-12-06T12:00:00Z'
    scoped = nearby_stations(vehicles[:1], day, day, 1000, catalog=catalog)
    assert {p['vehicle_id'] for p in scoped['stations'][0]['nearby_vehicles']} == {'one'}
    assert (vehicles, catalog) == before


@pytest.mark.parametrize('row', [vehicle(status='estimated'), vehicle(at=None), vehicle(at='2026-12-05T00:00:00Z'), vehicle(at='2026-12-06T12:00:00'), vehicle(lat=float('nan')), vehicle(lat=91), vehicle(lat=True), vehicle(lat=0, lng=0)])
def test_estimates_missing_stale_naive_and_invalid_coordinates_are_not_station_search_centers(row):
    day = date(2026, 12, 6)
    result = nearby_stations([row], day, day, 10000, catalog={'stations': [{'id': 'a', 'lat': 28.32, 'lng': 77.32}]})
    assert not result['stations'] and not result['searched_vehicles'] and len(result['excluded_vehicles']) == 1


def test_ist_period_boundary_known_zero_distance_and_larger_radius():
    day = date(2026, 12, 6)
    row = vehicle(at='2026-12-05T18:30:00Z')
    catalog = {'stations': [{'id': 'same', 'lat': 28.32, 'lng': 77.32}, {'id': 'more', 'lat': 28.42, 'lng': 77.32}]}
    small = nearby_stations([row], day, day, 5000, catalog=catalog)
    large = nearby_stations([row], day, day, 25000, catalog=catalog)
    assert small['stations'][0]['distance_m'] == 0 and len(small['stations']) == 1 and len(large['stations']) == 2


def test_earlier_retained_provider_fix_survives_later_estimated_day_without_becoming_fresh():
    row = vehicle(status='estimated');row['activity_version']='dataset-activity-v2'
    row['days']=[{'stop_samples':[{'lat':28.32,'lng':77.32,'observed_at':'2026-12-03T12:00:00Z','evidence_status':'inferred'}]}]
    result=nearby_stations([row],date(2026,12,1),date(2026,12,6),1000,catalog={'stations':[{'id':'a','lat':28.32,'lng':77.32}]})
    assert len(result['stations'])==1 and result['searched_vehicles'][0]['observed_at']=='2026-12-03T12:00:00Z'
    assert not nearby_stations([row],date(2026,12,6),date(2026,12,6),1000,catalog={'stations':[]})['searched_vehicles']


def test_bundled_catalogue_has_unique_real_provider_sources_and_explicit_dates():
    catalog = station_catalog(); rows = catalog['stations']
    assert len(rows) > 1000 and len({r['id'] for r in rows}) == len(rows)
    assert catalog['source_revision'] and catalog['published_at'] and catalog['checked_on'] and catalog['licence'] == 'CC BY 4.0'
    assert all(r['source_url'].startswith('https://openchargemap.org/site/poi/details/') and r['source'] == 'Open Charge Map' for r in rows)
    assert all(not r['access'].lower().startswith('private') for r in rows)


def test_route_reuses_authorized_dataset_scope_and_preserves_ledger(db_session):
    from fastapi import Response
    from app.routers.fleet import fleet_chargers
    from app.services import fleet_dataset
    from test_fleet_dataset import fixture
    fixture(db_session)
    actor = User(id='u', role='fleet_operator', fleet_id='mine'); day = date(2026, 12, 1)
    before = fleet_dataset.dataset_view(db_session, actor, day, day)
    response = Response(); result = fleet_chargers(day, day, response, 10000, 'v0', db_session, actor)
    assert result['success'] and response.headers['Cache-Control'] == 'no-store'
    assert fleet_dataset.dataset_view(db_session, actor, day, day) == before
    with pytest.raises(HTTPException) as denied:
        fleet_chargers(day, day, Response(), 10000, 'foreign', db_session, actor)
    assert denied.value.status_code == 404
