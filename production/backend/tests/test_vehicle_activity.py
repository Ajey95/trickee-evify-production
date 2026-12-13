from datetime import datetime,date,timezone,timedelta
from app.services.vehicle_activity import qualify_vehicle,infer_activity,estimate_trip_plan

UTC=timezone.utc
def row(at,lat=10,lon=76,speed=0,ignition=True,**extra):
    return dict(recorded_at=at,location_at=at,latitude=lat,longitude=lon,speed=speed,speed_at=at,ignition=ignition,**extra)

def test_fix_conflicts_duplicates_staleness_flags_and_cutoff_are_not_fresh_gps():
    t=datetime(2026,12,1,3,tzinfo=UTC)
    rows=[row(t),row(t),row(t+timedelta(minutes=1)),row(t+timedelta(minutes=1),lat=11),row(t+timedelta(minutes=2),location_at_override=t-timedelta(hours=1)),row(t+timedelta(minutes=3),invalid_location=True),row(t+timedelta(minutes=4),lat=None,lon=None),row(t+timedelta(days=1))]
    rows[4]['location_at']=rows[4].pop('location_at_override')
    data=qualify_vehicle(rows,file_hash='file',vehicle='one',oem='jsa',cutoff=t+timedelta(minutes=10))
    assert data['quality']['conflicting_fix_instants']==1
    assert data['quality']['duplicate_fixes']>=1
    assert data['quality']['stale_locations']==1
    assert data['quality']['invalid_flag_rows']==1
    assert len(data['points'])==1
    assert data['geographic_meaning']=='unconfirmed'
    assert data['points'][0]['source_reference'].startswith('file:')

def test_movement_wait_parking_and_gaps_retain_an_entire_day_without_joined_gap_path():
    t=datetime(2026,12,1,3,tzinfo=UTC)
    rows=[row(t,speed=20),row(t+timedelta(minutes=5),lat=10.001,speed=20),row(t+timedelta(minutes=10),lat=10.002,speed=0),row(t+timedelta(minutes=15),lat=10.002,speed=0),row(t+timedelta(minutes=20),lat=10.002,speed=0,ignition=False),row(t+timedelta(minutes=25),lat=10.002,speed=0,ignition=False),row(t+timedelta(hours=3),lat=10.003,speed=10)]
    result=infer_activity(qualify_vehicle(rows,file_hash='file',vehicle='one',oem='jsa',cutoff=t+timedelta(days=1)))
    day=result['days']['2026-12-01']
    assert abs(sum(day['minutes'].values())-1440)<.01
    assert day['minutes']['driving']>0 and day['minutes']['waiting']>0 and day['minutes']['parked']>0
    assert day['minutes']['unobserved']>1000
    assert all(s['evidence_status']=='inferred' for s in day['movements'])
    assert all(s['distance_km'] is None for s in day['movements'])
    assert not any(s.get('confirmed_paid_trip') for s in day['movements'])

def test_no_gps_and_no_work_are_distinct_and_estimation_is_vehicle_specific_and_repeatable():
    t=datetime(2026,12,1,3,tzinfo=UTC)
    source=infer_activity(qualify_vehicle([row(t,lat=None,lon=None,speed=0),row(t+timedelta(minutes=5),lat=None,lon=None,speed=0)],file_hash='file',vehicle='ckiv000001691',oem='mahindra',cutoff=t+timedelta(days=1)))
    assert source['points']==[]
    assert estimate_trip_plan(source,date(2026,12,1),'0.00',{'speed_kmh':20,'trip_km':12})==[]
    pattern={'speed_kmh':20,'trip_km':12,'location':{'lat':10,'lng':76}}
    first=estimate_trip_plan(source,date(2026,12,2),'80.00',pattern)
    assert first==estimate_trip_plan(source,date(2026,12,2),'80.00',pattern)
    assert round(sum(float(t['km']) for t in first),2)==80
    assert all(t['evidence_status']=='estimated' and t['origin']['evidence_status']=='estimated' for t in first)
    assert not any(t.get('recorded_path') for t in first)
    assert estimate_trip_plan(source,date(2026,12,2),'80.00',{})[0]['origin']['evidence_status']=='unknown'
    other=estimate_trip_plan({**source,'vehicle':'other'},date(2026,12,2),'80.00',{'speed_kmh':20,'trip_km':12})
    assert first!=other

def test_out_of_order_rows_and_same_time_speed_conflicts_remain_unknown():
    t=datetime(2026,12,1,3,tzinfo=UTC)
    source=qualify_vehicle([row(t+timedelta(minutes=1),speed=10),row(t,speed=10),row(t,speed=0)],file_hash='file',vehicle='one',oem='jsa',cutoff=t+timedelta(days=1))
    assert source['quality']['out_of_order_rows']==1
    assert source['events'][0]['speed'] is None
    assert source['quality']['speed_conflict_instants']==1

def test_activity_workday_reuses_inventory_and_fare_pipeline_without_claiming_local_tariff():
    from decimal import Decimal as D
    from app.services.finance_demo_alignment import aligned_workday,distance_for_day
    t=datetime(2026,12,1,3,tzinfo=UTC);day=date(2026,12,1)
    source=infer_activity(qualify_vehicle([row(t,lat=28,lon=77,speed=20),row(t+timedelta(minutes=5),lat=28.001,lon=77.001,speed=20)],file_hash='file',vehicle='one',oem='jsa',cutoff=t+timedelta(days=1)))
    plan=estimate_trip_plan(source,day,'180',{'speed_kmh':30,'trip_km':14})
    alignment=distance_for_day(day,{'distance_km':180},D(180),'qualified odometer')
    profile={'account_ref':'TF-1001','scenario':{'usable_kwh':'8.4','insurance':{'eligible_trips':10,'braking_events':3,'acceleration_events':3}}}
    work=aligned_workday(profile,day,alignment,plan=plan,activity=source['days'][str(day)])
    assert work['version']=='dataset-activity-v2'
    assert sum(D(t['km']) for t in work['trips'])==D(180)
    assert work['totals']['payout']=='3420.00'
    assert work['activity']['minutes']['unobserved']>0
    assert all(t['evidence_status']=='estimated' and not t['maps_url'] for t in work['trips'])
    assert work['charging'] and all(c['costing']['reference_estimate']['geographic_eligibility']=='unconfirmed' for c in work['charging'])
    assert not any(c['costing']['reference_estimate']['eligible'] for c in work['charging'])
    assert all(c['costing']['verification']=='assumed_not_a_receipt' for c in work['charging'])
    ledger=work['battery_ledger']
    assert D(ledger['opening_energy_value'])+D(work['totals']['charging_cash'])-D(work['totals']['consumed_energy_cost'])==D(ledger['closing_energy_value'])


def test_status_requires_matching_clock_and_unambiguous_oem_signal():
    from app.services.source_vehicle_activity import provider_signal
    from app.services.fleet_charging_stations import sample_chargers, station_catalog
    assert provider_signal('montra', {'vehicle_status': 'Charging'}) == 'charging'
    assert provider_signal('mahindra', {'state': 'DRIVING'}) == 'moving'
    assert provider_signal('jsa', {'machine_status': 'On'}) is None
    assert provider_signal('euler', {'vehicle_mode': 2}) is None
    assert provider_signal('bajaj', {'fault': True}) is None
    assert provider_signal('piaggio', {'battery_charging': False}) == 'not_charging'
    t = datetime(2026, 12, 1, 3, tzinfo=UTC)
    rows = [row(t, signal='idle'), row(t, signal='charging'), row(t+timedelta(seconds=30), signal='idle')]
    rows[-1]['speed_at'] = t
    points = qualify_vehicle(rows, file_hash='file', vehicle='one', oem='montra', cutoff=t+timedelta(minutes=1))['points']
    assert points[0]['signal'] == 'conflict'
    assert 'signal' not in points[1]
    station = station_catalog()['stations'][0]
    point = dict(lat=station['lat'], lng=station['lng'], observed_at=t.isoformat())
    assert not sample_chargers({'coordinate_samples': [point]})
    point['evidence_status'] = 'provider_recorded'
    assert sample_chargers({'coordinate_samples': [point]})[t.isoformat()]['distance_m'] == 0
