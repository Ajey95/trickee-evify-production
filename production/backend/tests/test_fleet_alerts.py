from copy import deepcopy
from datetime import date

from app.models import User
from app.services.fleet_alerts import ordered, project
from app.services.fleet_dataset import dataset_view
from test_fleet_dataset import fixture

START=END=date(2026,12,6)


def vehicle():
    return dict(vehicle_id='v',source_vehicle='provider',oem='montra',provider_period={'end':'2026-12-06T18:29:59Z'},
                days=[dict(date='2026-12-06',battery_ledger=dict(usable_kwh='8',closing_kwh='0'))])


def source():
    return dict(revision='immutable',known_at='2026-12-12T11:39:19Z',source_period={'end':'2026-12-06T18:29:59Z'},
                alert_days={'2026-12-06':dict(covered_seconds=3600,issues=[])},closing_observations={})


def test_low_soc_uses_latest_source_time_not_processing_or_six_pm():
    s=source();s['closing_observations']={'2026-12-06':dict(value=0,at='2026-12-06T18:20:15Z',source_field='soc',raw_value=0,source_clock='event_utc_time')}
    rows=project(vehicle(),s,START,END);low=next(r for r in rows if r['alert_type']=='low_soc')
    assert low['source_time']=='2026-12-06T18:20:15Z' and low['created_at'] is None
    assert low['known_at']=='2026-12-12T11:39:19Z' and low['metrics']['soc_pct']==0
    assert low['source_value']==0 and '0.00%' in low['message']
    assert all(r['alert_type']!='battery_plan' for r in rows)
    assert low['driver_id'] is None and 'nearest_charger' not in low


def test_latest_valid_observation_wins_and_midnight_uses_ist():
    s=source();s['closing_observations']={'a':dict(value=10,at='2026-12-05T20:00:01Z'),'b':dict(value=40,at='2026-12-06T18:00:01Z')}
    assert not any(r['alert_type']=='low_soc' for r in project(vehicle(),s,START,END))
    s['closing_observations'].pop('b')
    assert any(r['source_time']=='2026-12-05T20:00:01Z' for r in project(vehicle(),s,START,END) if r['alert_type']=='low_soc')
    s['closing_observations']['a']['at']='2026-12-06T18:30:00Z'
    assert not any(r['alert_type']=='low_soc' for r in project(vehicle(),s,START,END))


def test_missing_and_invalid_soc_never_become_zero_observations():
    for value in [None,-1,101,'nan',True]:
        s=source();s['closing_observations']={'x':dict(value=value,at='2026-12-06T15:13:11Z')}
        assert not any(r['alert_type']=='low_soc' for r in project(vehicle(),s,START,END))
    s=source();v=vehicle();v['days'][0]['battery_ledger']['closing_kwh']=None
    assert not any(r['alert_type']=='battery_plan' for r in project(v,s,START,END))


def test_estimated_inventory_has_only_a_planning_date_and_known_zero():
    rows=project(vehicle(),source(),START,END);plan=next(r for r in rows if r['alert_type']=='battery_plan')
    assert plan['metrics']['estimated_soc_pct']==0 and plan['planning_date']=='2026-12-06'
    assert plan['created_at'] is None and 'source_time' not in plan
    assert plan['evidence_type']=='estimated' and plan['resolution_kind']=='session_dismissal'
    assert 'completed charging' in plan['limitations'][0]


def test_quality_groups_deduplicate_and_keep_original_windows_values_and_unknown_times():
    s=source();issue=dict(id='a',rule='odometer_reset_or_rollover',field='odometer_km',count=2,start='2026-12-06T02:07:49Z',end='2026-12-06T05:13:09Z',severity='red',message='Counter reversal excluded.',guidance='Check counter resets.',affected_metrics=['distance','earnings'],calculation={'delta_km':-2.0,'seconds':12})
    unknown=dict(id='b',rule='missing_or_unresolved_soh',count=1,start=None,end=None)
    s['alert_days']['2026-12-06']['issues']=[issue,deepcopy(issue),unknown]
    rows=project(vehicle(),s,START,END);quality=[r for r in rows if r['alert_type']=='source_quality']
    assert len(quality)==2
    timed=next(r for r in quality if r.get('source_time'))
    assert timed['metrics']['flagged_checks']==2 and timed['first_observation']==issue['start'].replace('Z','+00:00')
    assert timed['last_observation']==issue['end'].replace('Z','+00:00') and timed['severity']=='high'
    assert timed['calculation_examples'][0]['values']['delta_km']==-2
    assert timed['suggested_action']=='Check counter resets.'
    assert next(r for r in quality if r['rule']==unknown['rule'])['source_time'] is None


def test_invalid_reversed_and_outside_quality_windows_are_not_alert_events():
    s=source();s['alert_days']['2026-12-06']['issues']=[dict(id=str(i),rule='same_time_conflict',start=a,end=b) for i,(a,b) in enumerate([
        ('invalid',None),('2026-12-06T05:00:00Z','2026-12-06T04:00:00Z'),('2026-12-07T05:00:00Z',None),('2026-12-04T05:00:00Z',None)])]
    assert not any(r['alert_type']=='source_quality' for r in project(vehicle(),s,START,END))


def test_partial_coverage_unavailable_bundle_and_outside_period_are_distinct():
    rows=project(vehicle(),source(),START,END);coverage=next(r for r in rows if r['alert_type']=='source_coverage')
    assert coverage['metrics']['covered_minutes']==60 and coverage['metrics']['coverage_pct']==4.17
    assert coverage['created_at'] is None and coverage['time_basis']=='source_period'
    s=source();s['alert_days']={};rows=project(vehicle(),s,START,END)
    assert any(r['title']=='No provider records in the selected period' for r in rows)
    unavailable=project(vehicle(),dict(reason='Digest mismatch'),START,END)
    assert len(unavailable)==1 and unavailable[0]['evidence_type']=='unavailable' and unavailable[0]['source_error']=='Digest mismatch'
    assert 'Digest' not in unavailable[0]['reason'] and 'restore the matching source records' in unavailable[0]['suggested_action']


def test_projection_is_deterministic_read_only_and_ordered_without_random_times():
    v=vehicle();s=source();before=deepcopy((v,s));first=project(v,s,START,END)
    assert first==project(v,s,START,END) and before==(v,s)
    assert ordered(first)==ordered(list(reversed(first)))
    assert all(r['created_at'] is None for r in first)


def test_no_gps_is_an_explicit_missing_position_review_without_an_invented_location():
    s=source();s['alert_days']['2026-12-06']['has_qualified_location']=False
    row=next(r for r in project(vehicle(),s,START,END) if r['title']=='No qualified vehicle position')
    assert row['evidence_type']=='unavailable' and row['created_at'] is None
    assert 'lat' not in row and 'lng' not in row
    assert 'nearby charging access cannot be established' in row['message']


def test_ordering_compares_instants_across_offsets_not_timestamp_strings():
    rows=[dict(id='earlier',source_time='2026-12-06T18:00:00+05:30'),dict(id='later',source_time='2026-12-06T14:00:00Z'),dict(id='untimed',source_time=None)]
    assert [r['id'] for r in ordered(rows)]==['later','earlier','untimed']


def test_dataset_alerts_scope_preserve_financial_records_and_other_fleets(db_session):
    fixture(db_session);user=User(id='u',role='fleet_operator',fleet_id='mine')
    before=dataset_view(db_session,user,START,END)
    after=dataset_view(db_session,user,START,END,include_alerts=True)
    assert after.pop('alerts')[0]['vehicle_id']=='v0'
    assert after==before and 'provider1' not in str(after)
    assert dataset_view(db_session,User(id='z',role='fleet_operator',fleet_id='absent'),START,END,include_alerts=True)['alerts']==[]
