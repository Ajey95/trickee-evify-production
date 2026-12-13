from datetime import date
from decimal import Decimal as D
import copy
from app.services.waiting_categories import categorized_waiting,chart_view

DAY='2026-12-06'
def interval(identity,start,end,state='stationary',**extra):
    return dict(id=identity,start=DAY+'T'+start+':00+05:30' if start else None,end=DAY+'T'+end+':00+05:30' if end else None,state=state,**extra)
def vehicle(blocks):return dict(vehicle_id='v',source_vehicle='Vehicle 1',oem='mahindra',days=[dict(date=DAY,history_intervals=blocks,trips=[])])
EMPTY=dict(charging=[],waiting=[])
def charging(start='10:20',end='10:40'):
    return dict(recorded_periods=[dict(id='charge',vehicle_id='v',first_observation=DAY+'T'+start+':00+05:30',last_observation=DAY+'T'+end+':00+05:30')])
def read(v,app=EMPTY,charge=None):return categorized_waiting(v,DAY,DAY,application=app,charging=charge or {'recorded_periods':[]})
def categories(result):return {row['category']:row for row in result['categories']}

def test_categories_split_only_supported_charging_overlap_and_preserve_source_times():
    v=[vehicle([interval('stop','10:00','11:00'),interval('park','12:00','12:20','parked'),interval('on','13:00','13:10','waiting'),interval('gap','14:00','18:00','unobserved')])]
    before=copy.deepcopy(v);r=read(v,charge=charging());c=categories(r)
    assert c['charging']['minutes']=='20.00' and c['charging']['count']==1
    assert c['unknown']['minutes']=='40.00' and c['unknown']['count']==2
    assert c['parked']['minutes']=='20.00' and c['ignition_on']['minutes']=='10.00'
    assert r['total_minutes']=='90.00' and r['count']==5
    assert all(c[key]['count']==0 for key in ('traffic','customer','pickup'))
    assert v==before
    assert sum(D(row['duration_minutes']) for row in r['records'])==D(r['total_minutes'])
    assert sum(D(row['minutes']) for row in r['bins'])==D(r['total_minutes'])
    observed=next(row for row in r['records'] if row['category']=='charging')
    assert observed['start'].endswith('04:50:00+00:00') and observed['end'].endswith('05:10:00+00:00')
    assert observed['charging_source_ids']==['charge']

def test_driver_reported_reasons_and_conflicts_are_not_double_counted_with_stationary():
    app=dict(charging=[],waiting=[dict(id='traffic',vehicle_id='v',source='mobile_wait_events',source_status='driver_reported',wait_type='traffic',start=DAY+'T10:10:00+05:30',end=DAY+'T10:40:00+05:30'),dict(id='customer',vehicle_id='v',source='mobile_wait_events',source_status='driver_reported',wait_type='customer',start=DAY+'T10:30:00+05:30',end=DAY+'T10:50:00+05:30')])
    r=read([vehicle([interval('stop','10:00','11:00')])],app=app);c=categories(r)
    assert r['total_minutes']=='60.00' and c['traffic']['minutes']=='20.00'
    assert c['reported_conflict']['minutes']=='10.00' and c['customer']['minutes']=='10.00'
    assert c['unknown']['minutes']=='20.00'
    assert all(row['source_status']=='driver_reported' for row in r['records'] if row['history_group']=='waiting_recorded')

def test_cross_midnight_index_duplicates_clip_and_count_once_per_ist_day():
    block=dict(id='cross',start='2026-12-05T23:50:00+05:30',end='2026-12-06T00:20:00+05:30',state='stationary')
    v=vehicle([]);v['stationary_evidence']={'2026-12-05':[block],DAY:[block]}
    r=categorized_waiting([v],date(2026,12,5),date(2026,12,6),application=EMPTY,charging={'recorded_periods':[]})
    assert r['count']==2 and r['total_minutes']=='30.00'
    assert sorted(row['duration_minutes'] for row in r['records'])==['10.00','20.00']
    only=read([v]);assert only['count']==1 and only['total_minutes']=='20.00'

def test_missing_invalid_and_known_empty_sources_remain_different():
    assert read([vehicle(None)])['count'] is None
    assert read([vehicle([])])['count']==0
    assert read([vehicle([interval('bad',None,None)])])['count'] is None
    conflicting=[interval('same','10:00','10:10'),interval('same','10:00','10:20')]
    r=read([vehicle(conflicting)]);assert r['count'] is None and r['exclusions']

def test_modelled_sessions_are_not_observed_charging_categories():
    r=read([vehicle([interval('stop','10:00','11:00')])],charge=dict(recorded_periods=[],estimated_sessions=[dict(estimated_start=DAY+'T10:00:00+05:30')]))
    assert categories(r)['charging']['count']==0 and categories(r)['unknown']['minutes']=='60.00'

def test_conflicting_ignition_and_duplicate_overlaps_do_not_create_parking_or_extra_minutes():
    r=read([vehicle([interval('a','10:00','10:30','parked',ignition=True),interval('b','10:10','10:20')])])
    assert categories(r)['parked']['count']==0
    assert r['total_minutes']=='30.00'

def test_source_bound_ignition_changes_categorize_only_the_supported_portion_of_a_stop():
    v=vehicle([interval('stop','10:00','11:00')])
    v['ignition_evidence']=[{**interval('off','10:00','10:20'), 'ignition':False,'source':'qualified OEM ignition'},{**interval('on','10:30','10:50'),'ignition':True,'source':'qualified OEM ignition'}]
    r=read([v]);c=categories(r)
    assert c['parked']['minutes']=='20.00' and c['ignition_on']['minutes']=='20.00'
    assert c['unknown']['minutes']=='20.00' and r['total_minutes']=='60.00'

def test_ignition_reader_requires_boolean_agreement_short_cadence_and_valid_checksum(tmp_path):
    import gzip,json
    from hashlib import sha256
    import pytest
    from app.services.activity_metrics import _ignition_summary
    rows=[dict(id='a',at=DAY+'T10:00:00+05:30',ignition=False),dict(id='b',at=DAY+'T10:01:00+05:30',ignition=False),dict(id='c',at=DAY+'T10:02:00+05:30',ignition=False),dict(id='d',at=DAY+'T12:00:00+05:30',ignition=False),dict(id='numeric',at=DAY+'T12:01:00+05:30',ignition=0)]
    raw=gzip.compress(json.dumps(rows[::-1]).encode());p=tmp_path/'obs.json.gz';p.write_bytes(raw)
    result=_ignition_summary(str(p),len(raw),0,sha256(raw).hexdigest(),180)
    assert len(result)==1 and result[0]['ignition'] is False
    assert result[0]['start'].endswith('04:30:00+00:00') and result[0]['end'].endswith('04:32:00+00:00')
    with pytest.raises(ValueError):_ignition_summary(str(p),len(raw),0,'wrong',180)

def test_movement_history_preserves_source_boundaries_and_removes_example_clock(db_session):
    from test_decision_history import history_fixture,groups
    from app.services.fleet_dataset import dataset_view
    from app.services.decision_history import decision_history
    user=history_fixture(db_session);start=end=date(2026,12,1)
    data=dataset_view(db_session,user,start,end,include_history=True)
    data['vehicles'][0]['movement_evidence']=[dict(id='move',start='2026-12-01T04:35:00Z',end='2026-12-01T04:58:00Z',distance_km=4.5,source='odometer',method='Inferred adjacent observations; not a customer order')]
    g=groups(decision_history(db_session,data['vehicles'],start,end));r=g['movements']['rows'][0]
    assert r['timestamp']=='2026-12-01T04:35:00+00:00' and r['duration_minutes']==23 and r['distance_km']==4.5
    assert g['examples']['rows'][0]['timestamp'] is None
    assert g['examples']['rows'][0]['planning_date']=='2026-12-01'

def test_chart_preview_is_bounded_without_changing_complete_category_totals():
    blocks=[interval(str(i),f'{i//6:02d}:{i%6*10:02d}',f'{i//6:02d}:{i%6*10+5:02d}') for i in range(18)]
    r=read([vehicle(blocks)]);preview=chart_view(r)
    assert r['count']==18 and preview['count']==18 and preview['record_count']==18
    assert len(preview['records'])==10 and preview['preview_limited']
