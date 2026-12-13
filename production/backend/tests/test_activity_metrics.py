from datetime import date, datetime
import copy
import pytest
from app.models import Fleet, Driver, Vehicle, User, MobileChargingSession, MobileWaitEvent
from app.services.activity_metrics import duration_metrics, qualify, dataset_metrics, application_intervals, UNSUPPORTED
from app.services.daily_impact_report import build_daily_impact_report

DAY='2026-12-06'
def interval(a,b,**kw):
    return dict(id=kw.pop('id','one'),vehicle_id=kw.pop('vehicle_id','v'),source='fixture',source_status=kw.pop('source_status','driver_reported'),start=f'{DAY}T{a}:00+05:30' if a else None,end=f'{DAY}T{b}:00+05:30' if b else None,**kw)


def test_charging_waiting_overlap_are_three_distinct_durations():
    c=interval('14:10','14:50');w=interval('14:00','14:30')
    result=duration_metrics(DAY,DAY,charging=[c],waiting=[w],selected=1)
    assert result['recorded_charging_minutes']['value']==40
    assert result['recorded_waiting_minutes']['value']==30
    assert result['charging_during_recorded_waiting_minutes']['value']==20
    for key in UNSUPPORTED:assert result[key]['value'] is None
    assert result['recorded_charging_minutes']['source_status']==['driver_reported']


@pytest.mark.parametrize('charging,waiting,charge,wait,overlap',[
    ([interval('14:00','14:30')],[],30,None,None),
    ([],[interval('14:00','14:30')],None,30,None),
    ([interval('14:00','14:30')],[interval('15:00','15:30')],30,30,0),
    ([interval('14:00','14:30')],[interval('14:00','14:30',vehicle_id='another')],30,30,None)])
def test_missing_and_nonoverlap_are_distinct(charging,waiting,charge,wait,overlap):
    r=duration_metrics(DAY,DAY,charging=charging,waiting=waiting,selected=2)
    assert r['recorded_charging_minutes']['value']==charge
    assert r['recorded_waiting_minutes']['value']==wait
    assert r['charging_during_recorded_waiting_minutes']['value']==overlap


def test_union_duplicates_and_cross_midnight_clipping():
    a=interval('14:00','14:30');b=interval('14:10','14:50',id='duplicate-overlap')
    r=duration_metrics(DAY,DAY,charging=[a,a,b],waiting=[interval('14:00','15:00')])
    assert r['recorded_charging_minutes']['value']==50
    assert r['charging_during_recorded_waiting_minutes']['value']==50
    midnight={**a,'start':'2026-12-05T23:50:00+05:30','end':'2026-12-06T00:20:00+05:30'}
    r=duration_metrics(DAY,DAY,charging=[midnight]);assert r['recorded_charging_minutes']['value']==20
    assert r['recorded_charging_sessions']['value'] is None
    assert r['recorded_charging_minutes']['records'][0]['original_start'].endswith('18:20:00+00:00')


@pytest.mark.parametrize('row',[
    interval(None,'14:30'),interval('14:00',None),interval('14:30','14:00'),interval('14:00','14:00'),
    {**interval('14:00','14:30'),'start':'not a date'},
    {**interval('14:00','14:30'),'start':'2026-12-06T14:00:00'},
    interval('14:00','14:30',status='cancelled'),interval('14:00','14:30',status='superseded')])
def test_invalid_incomplete_and_cancelled_are_unavailable(row):
    r=duration_metrics(DAY,DAY,charging=[row]);assert r['recorded_charging_minutes']['value'] is None
    assert r['recorded_charging_minutes']['exclusions']


def test_latest_revision_conflicts_and_historical_cutoff():
    a=interval('14:00','14:30',known_at='2026-12-06T15:00:00+05:30')
    b={**a,'end':'2026-12-06T14:20:00+05:30','known_at':'2026-12-06T16:00:00+05:30'}
    r=duration_metrics(DAY,DAY,charging=[a,b],as_of='2026-12-06T15:30:00+05:30')
    assert r['recorded_charging_minutes']['value']==30
    assert duration_metrics(DAY,DAY,charging=[a,b])['recorded_charging_minutes']['value']==20
    conflict={**b,'end':'2026-12-06T14:10:00+05:30'}
    assert duration_metrics(DAY,DAY,charging=[b,conflict])['recorded_charging_minutes']['value'] is None
    accepted,excluded=qualify([b],DAY,DAY,as_of='2026-12-06T15:30:00+05:30')
    assert not accepted and excluded


def test_modelled_stationary_and_unknown_purpose_do_not_become_benefits():
    row=interval('14:00','14:30',source_status='provider_recorded')
    r=duration_metrics(DAY,DAY,charging=[row],stationary=[interval('14:10','14:20')],modelled=[interval('15:00','16:00')],turnaround=300)
    assert r['modelled_charging_minutes']['value']==60
    assert r['charging_during_inferred_stationary_minutes']['value']==10
    assert r['charging_during_recorded_waiting_minutes']['value'] is None
    assert r['assumed_turnaround_minutes']['value']==300
    assert r['time_saved_min']['value'] is None
    assert 'purpose unknown' in r['inferred_stationary_minutes']['label']


def test_known_zero_is_qualified_source_coverage_not_missingness():
    r=duration_metrics(DAY,DAY,recorded_available=1,stationary_available=1,modelled_available=1,selected=2,turnaround=0)
    assert r['recorded_charging_minutes']['value']==0
    assert r['modelled_charging_minutes']['value']==0
    assert r['recorded_charging_minutes']['coverage']['partial']
    assert r['recorded_waiting_minutes']['value'] is None
    assert r['assumed_turnaround_minutes']['value']==0
    r=duration_metrics(DAY,DAY)
    assert r['recorded_charging_minutes']['value'] is None


def test_long_recording_gap_is_not_stationary_or_turnaround(db_session):
    from test_decision_history import history_fixture
    from app.services.fleet_dataset import dataset_view
    user=history_fixture(db_session)
    data=dataset_view(db_session,user,date(2026,12,1),date(2026,12,1),include_history=True,include_charging=True,vehicle_id='v0')
    before=copy.deepcopy(data)
    r=dataset_metrics(data['vehicles'],'2026-12-01','2026-12-01')
    assert r['inferred_stationary_minutes']['value']==20
    assert r['recorded_waiting_minutes']['value'] is None
    assert r['assumed_turnaround_minutes']['value']==0
    assert r['time_saved_min']['value'] is None
    assert data==before


def test_application_sources_scope_driver_and_preserve_financial_records(db_session):
    db=db_session;db.add_all([Fleet(id='mine',name='mine',city='x'),Fleet(id='other',name='other',city='x')]);db.flush()
    db.add_all([Driver(id='d',fleet_id='mine',driver_code='d',full_name='d'),Driver(id='secret',fleet_id='other',driver_code='secret',full_name='secret'),Vehicle(id='v',fleet_id='mine',vehicle_code='v'),Vehicle(id='private',fleet_id='other',vehicle_code='private'),User(id='actor',full_name='actor',email='actor@example.invalid',role='driver',driver_id='d')]);db.flush()
    for identity,driver,vehicle in [('charge','d','v'),('PRIVATE','secret','private'),('CROSS_DRIVER','secret','v')]:
        db.add(MobileChargingSession(id=identity,user_id='actor',driver_id=driver,vehicle_id=vehicle,started_at=datetime(2026,12,6,8,40),ended_at=datetime(2026,12,6,9,20),duration_seconds=2400))
    db.add(MobileWaitEvent(id='wait',user_id='actor',driver_id='d',vehicle_id='v',started_at=datetime(2026,12,6,8,30),ended_at=datetime(2026,12,6,9),duration_seconds=1800));db.commit()
    user=type('Actor',(),dict(role='fleet_operator',fleet_id='mine',driver_id=None))()
    report=build_daily_impact_report(db,user,date(2026,12,6));m=report['metric_evidence']
    assert m['recorded_charging_minutes']['value']==40
    assert m['charging_during_recorded_waiting_minutes']['value']==20
    assert report['summary']['low_soc_risks_avoided'] is None
    assert 'PRIVATE' not in str(report)
    assert application_intervals(db,[],'2026-12-06','2026-12-06')=={'charging':[],'waiting':[]}
    assert db.query(MobileChargingSession).count()==3
    assert {r['id'] for r in application_intervals(db,['v'],DAY,DAY)['charging']}=={'charge'}


def test_daily_projection_missing_inputs_do_not_crash_or_become_zero():
    from app.services.activity_ledger_views import impact_projection
    day=dict(date=DAY,operating_net=None,charging_cash=None,aligned_km=None,trips=[],charges=[],calculated={'travel_minutes':0},activity={'coordinate_count':None})
    report=impact_projection([dict(vehicle_id='v',source_vehicle='v',oem='jsa',days=[day])],DAY)
    assert report['summary']['telemetry_rows'] is None
    assert report['summary']['operating_contribution_inr'] is None
    assert report['summary']['charging_purchases_inr'] is None
    assert report['summary']['distance_km'] is None
    assert report['summary']['estimated_work_allocations']==0
    missing=impact_projection([dict(vehicle_id='v',source_vehicle='v',oem='jsa',days=[])],DAY)
    assert len(missing['driver_reports'])==1
    assert missing['driver_reports'][0]['metrics']['estimated_work_allocations'] is None
    assert missing['summary']['operating_contribution_inr'] is None
    partial=impact_projection([dict(vehicle_id='v',source_vehicle='v',oem='jsa',days=[{**day,'operating_net':'100.25'}]),dict(vehicle_id='other',source_vehicle='other',oem='jsa',days=[])],DAY)
    assert partial['summary']['operating_contribution_inr'] is None
    assert partial['partial_totals']['operating_contribution_inr']['known_subtotal']==100.25
    assert partial['partial_totals']['operating_contribution_inr']['available_vehicles']==1
    assert partial['partial_totals']['operating_contribution_inr']['selected_vehicles']==2


@pytest.mark.parametrize('location_kind',['valid','stale','future','invalid','conflict','missing','out_of_range'])
def test_revision_stationary_index_is_bound_clipped_and_never_guessed(tmp_path,monkeypatch,location_kind):
    import gzip,json
    from hashlib import sha256
    from types import SimpleNamespace
    from app.services.activity_metrics import recorded_stationary
    code='vehicle';archive=gzip.compress(b'{}');(tmp_path/'vehicle.json.gz').write_bytes(archive)
    fix=dict(latitude=28.32,longitude=77.32,coordinates_valid=True,invalid_location=False,location_reason=None,location_at=DAY+'T18:28:00Z',at=DAY+'T18:29:00Z')
    if location_kind=='stale':fix['location_at']=DAY+'T17:00:00Z'
    if location_kind=='future':fix['location_at']=DAY+'T18:29:10Z'
    if location_kind=='invalid':fix['invalid_location']=True
    if location_kind=='conflict':fix['location_reason']='same_time_conflict'
    if location_kind=='missing':fix['location_at']=None
    if location_kind=='out_of_range':fix['latitude']=91
    meta=dict(file='vehicle.json.gz',sha256=sha256(archive).hexdigest(),source_sha256='source',evidence_cutoff='2026-12-06T18:30:00+00:00',
        continuity_seconds=180,days={DAY:dict(covered_seconds=60,complete_day=False,latest_location=fix,latest_samples={'soc':{'value':0,'at':DAY+'T18:29:00+00:00','reason':None,'source_field':'soc'}})})
    manifest=dict(version='recorded-distance-v3',vehicles={code:meta});manifest['revision']=sha256(json.dumps(manifest,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    (tmp_path/'manifest.json.gz').write_bytes(gzip.compress(json.dumps(manifest).encode()))
    folder=tmp_path/'index'/code;folder.mkdir(parents=True)
    move=gzip.compress(json.dumps([dict(id='carry',start='2026-12-05T23:50:00+05:30',end='2026-12-06T00:20:00+05:30',distance_km=2)]).encode())
    (folder/'journeys-2026-12-05.json.gz').write_bytes(move)
    catalog=dict(revision=manifest['revision'],archive_sha256=meta['sha256'],stationary_by_day={'2026-12-05':[dict(id='stationary-1',start='2026-12-05T23:50:00+05:30',end='2026-12-06T00:20:00+05:30')]},kinds={'journeys':{'2026-12-05':dict(file='journeys-2026-12-05.json.gz',sha256=sha256(move).hexdigest(),last_end=DAY)}})
    (folder/'catalog.json.gz').write_bytes(gzip.compress(json.dumps(catalog).encode()))
    activation=dict(revision=manifest['revision'],vehicle=code,source_sha256='source',evidence_cutoff=meta['evidence_cutoff'],published_at='2026-12-12T00:00:00+00:00')
    asset=SimpleNamespace(external_asset_id=code,mapping={'recorded_activity':activation})
    monkeypatch.setenv('DATASET_EVIDENCE_DIR',str(tmp_path))
    result=recorded_stationary(asset,DAY,DAY,include_closing=True,include_alerts=True,include_signals=True)
    assert result['closing_observations'][DAY]['value']==0
    assert result['signal_quality']['signals']['soc']['value']==0
    assert result['signal_quality']['source_revision']==manifest['revision']
    assert result['alert_days'][DAY]['covered_seconds']==60
    assert result['alert_days'][DAY]['issues']==[]
    assert result['alert_days'][DAY]['has_qualified_location']==(location_kind=='valid')
    if location_kind=='valid':
        assert result['alert_location']['latitude']==28.32 and result['alert_location']['observed_at']==DAY+'T18:28:00+00:00'
    else:assert result['alert_location'] is None
    assert len(result['days'][DAY])==1 and result['incomplete_days']==1
    assert result['days'][DAY][0]['state']=='stationary'
    assert 'location' not in result['days'][DAY][0]
    assert recorded_stationary(asset,DAY,DAY,include_movements=True)['movements'][0]['id']=='carry'
    activation['source_sha256']='another source'
    rejected=recorded_stationary(asset,DAY,DAY,include_signals=True)
    assert rejected['days'] is None and rejected.get('signal_quality') is None
    activation['source_sha256']='source';(tmp_path/'vehicle.json.gz').write_bytes(b'corrupt')
    assert recorded_stationary(asset,DAY,DAY)['days'] is None
    monkeypatch.delenv('DATASET_EVIDENCE_DIR')
    assert 'not mounted' in recorded_stationary(asset,DAY,DAY)['reason']


def test_new_source_binding_reuses_oem_periods_without_display_code_matching(monkeypatch):
    from types import SimpleNamespace
    from app.services import charging_activity as service
    source=dict(source_sha256='source',evidence_cutoff='cutoff',oem='montra',periods=[],daily={},supported=True)
    monkeypatch.setattr(service,'catalogue',lambda:dict(source_fingerprint='old',projection_fingerprint='projection',dataset_version='old',vehicles={'vehicle':source}))
    mapping=dict(recorded_activity=dict(source_sha256='source',evidence_cutoff='cutoff'),oem_profile={'oem':'montra'})
    asset=SimpleNamespace(source='dealer-demo-history',external_asset_id='vehicle',mapping=mapping)
    assert service.recorded_for_asset(asset,date(2026,12,6),date(2026,12,6))['supported']
    mapping['recorded_activity']['source_sha256']='different'
    assert not service.recorded_for_asset(asset,date(2026,12,6),date(2026,12,6))['supported']


def test_modelled_count_remains_known_when_duration_is_unknown():
    vehicle=dict(vehicle_id='v',source_vehicle='v',oem='jsa',days=[dict(date=DAY,trips=[],charges=[dict(reference='refill',time=None,duration_minutes=None)])])
    result=dataset_metrics([vehicle],DAY,DAY)
    assert result['modelled_charging_sessions']['value']==1
    assert result['modelled_charging_minutes']['value'] is None
    assert result['recorded_charging_minutes']['value'] is None


def test_false_provider_readings_keep_recorded_zero_provenance(monkeypatch):
    from app.services import charging_activity
    def projection(*args):return dict(recorded_periods=[],estimated_sessions=[],vehicles=[dict(vehicle_id='v',vehicle='v',oem='piaggio',source_field='battery_charging',valid_observations=10,charging_observations=0,status='no_charging_observed')],totals=dict(recorded_available_vehicles=1,estimated_sessions=0))
    monkeypatch.setattr(charging_activity,'charging_projection',projection)
    metrics=dataset_metrics([dict(vehicle_id='v',source_vehicle='v',oem='piaggio',days=[dict(date=DAY,trips=[],charges=[])])],DAY,DAY)
    assert metrics['recorded_charging_minutes']['value']==0
    assert metrics['recorded_charging_minutes']['source_status']==['provider_recorded']
    assert metrics['recorded_charging_minutes']['source_coverage'][0]['source_field']=='battery_charging'
    assert metrics['observed_charging_periods']['source_status']==['provider_recorded']


def test_missing_activity_minutes_are_unavailable_in_reports_not_an_exception():
    from app.services.waiting_time import waiting_summary
    result=waiting_summary([dict(activity={'minutes':None},trips=[])])
    assert result['total_minutes'] is None
    assert result['unobserved_minutes'] is None
    assert result['count'] is None


def test_report_chart_application_metrics_are_scoped_and_not_estimated_orders(db_session,monkeypatch):
    import asyncio
    from datetime import timedelta,timezone
    from starlette.requests import Request
    from app.routers import intelligence
    db=db_session
    db.add_all([Fleet(id='mine',name='mine',city='x'),Fleet(id='other',name='other',city='x')]);db.flush()
    db.add_all([Driver(id='d',fleet_id='mine',driver_code='d',full_name='d'),Driver(id='secret',fleet_id='other',driver_code='secret',full_name='secret'),Vehicle(id='v',fleet_id='mine',vehicle_code='v'),Vehicle(id='private',fleet_id='other',vehicle_code='private'),User(id='actor',full_name='actor',email='actor@example.invalid',role='fleet_operator',fleet_id='mine')]);db.flush()
    base=datetime.now(timezone.utc).replace(tzinfo=None,second=0,microsecond=0)-timedelta(hours=2)
    for key,driver,vehicle in [('charge','d','v'),('PRIVATE','secret','private')]:db.add(MobileChargingSession(id=key,user_id='actor',driver_id=driver,vehicle_id=vehicle,started_at=base+timedelta(minutes=10),ended_at=base+timedelta(minutes=50),duration_seconds=2400))
    db.add(MobileWaitEvent(id='wait',user_id='actor',driver_id='d',vehicle_id='v',started_at=base,ended_at=base+timedelta(minutes=30),duration_seconds=1800));db.commit()
    async def no_external_limit(*args):pass
    monkeypatch.setattr(intelligence,'_limit_intelligence',no_external_limit)
    user=db.get(User,'actor');result=asyncio.run(intelligence.report_charts(Request({'type':'http','headers':[]}),days=7,vehicle_id=None,db=db,current_user=user))['data'];m=result['metric_evidence']
    assert m['recorded_charging_minutes']['value']==40
    assert m['recorded_waiting_minutes']['value']==30
    assert m['charging_during_recorded_waiting_minutes']['value']==20
    assert m['time_saved_min']['value'] is None
    assert result['summary']['avg_soc'] is None
    assert result['period']['timezone']=='Asia/Kolkata'
    assert 'PRIVATE' not in str(result)
    user.fleet_id=None
    assert intelligence._scoped_driver_ids(db,user)==[] and intelligence._scoped_vehicle_ids(db,user)==[]


def test_future_claim_is_not_recorded_charging_duration():
    row=interval('14:00','14:30',known_at='2026-12-06T13:00:00+05:30')
    assert duration_metrics(DAY,DAY,charging=[row])['recorded_charging_minutes']['value'] is None


def test_application_history_endpoint_has_no_scenario_substitution_and_isolates_fleet(db_session,monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.routers import intelligence
    db=db_session
    db.add_all([Fleet(id='mine',name='mine',city='x'),Fleet(id='other',name='other',city='x')]);db.flush()
    db.add_all([Driver(id='d',fleet_id='mine',driver_code='d',full_name='d'),Vehicle(id='v',fleet_id='mine',vehicle_code='v'),Vehicle(id='secret',fleet_id='other',vehicle_code='secret'),User(id='actor',full_name='actor',email='a@example.invalid',role='fleet_operator',fleet_id='mine')]);db.flush()
    db.add(MobileWaitEvent(id='wait',user_id='actor',driver_id='d',vehicle_id='v',started_at=datetime(2026,12,6,8,30),ended_at=datetime(2026,12,6,9),duration_seconds=1800));db.commit()
    async def unlimited(*args):pass
    monkeypatch.setattr(intelligence,'_limit_intelligence',unlimited)
    user=db.get(User,'actor')
    def read(vehicle='v',end=date(2026,12,6)):
        return asyncio.run(intelligence.application_evidence_history(Request({'type':'http','headers':[]}),start=date(2026,12,6),end=end,vehicle_id=vehicle,group=None,offset=0,limit=10,db=db,current_user=user))['data']
    result=read();groups={g['id']:g for g in result['groups']}
    assert groups['waiting_recorded']['total']==1
    assert groups['waiting_recorded']['rows'][0]['source_status']=='driver_reported'
    assert groups['allocations']['total'] is None and groups['examples']['total'] is None
    with pytest.raises(HTTPException) as denied:read('secret')
    assert denied.value.status_code in (403,404)
    with pytest.raises(HTTPException) as wide:read(end=date(2027,1,7))
    assert wide.value.status_code==422


def test_application_interval_limit_fails_explicitly_instead_of_truncating(db_session,monkeypatch):
    from app.services import activity_metrics as service
    from fastapi import HTTPException
    db=db_session;db.add(Fleet(id='f',name='f',city='x'));db.flush()
    db.add_all([Driver(id='d',fleet_id='f',driver_code='d',full_name='d'),Vehicle(id='v',fleet_id='f',vehicle_code='v'),User(id='u',full_name='u',email='u@example.invalid',role='driver',driver_id='d')]);db.flush()
    for i in range(2):db.add(MobileWaitEvent(id=str(i),user_id='u',driver_id='d',vehicle_id='v',started_at=datetime(2026,12,6,8),ended_at=datetime(2026,12,6,9)))
    db.commit();monkeypatch.setattr(service,'APPLICATION_INTERVAL_LIMIT',1)
    with pytest.raises(HTTPException) as limited:service.application_intervals(db,['v'],DAY,DAY)
    assert limited.value.status_code==422


def test_application_charge_does_not_establish_provider_status_coverage(monkeypatch):
    from app.services import charging_activity
    monkeypatch.setattr(charging_activity,'charging_projection',lambda *args:dict(recorded_periods=[],estimated_sessions=[],vehicles=[],totals=dict(recorded_available_vehicles=0,estimated_sessions=0)))
    charge={**interval('14:00','14:40'),'source':'mobile_charging_sessions'}
    metrics=dataset_metrics([dict(vehicle_id='v',source_vehicle='v',oem='jsa',days=[])],DAY,DAY,app=dict(charging=[charge],waiting=[]))
    assert metrics['recorded_charging_minutes']['value']==40
    assert metrics['recorded_charging_sessions']['value']==1
    assert metrics['observed_charging_periods']['value'] is None
