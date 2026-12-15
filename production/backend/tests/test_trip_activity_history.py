from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import pytest
from fastapi import HTTPException, Response
from app.services.trip_activity_history import timeline
from test_soc_history import sample, context, START, DAY


def at(minutes):return (START+timedelta(minutes=minutes)).isoformat()
def event(a,b,**extra):return dict(start=at(a),end=at(b),**extra)
def provider():
 c=context([sample(0,40),sample(3,41),sample(6,43),sample(12,42),sample(60,20)])
 c['activity']=dict(movement_intervals=[event(9,15,id='drive',source='odometer')],days={str(DAY):[event(15,30,id='stop')]},ignition_spans=[event(15,25,id='off',ignition=False),event(25,30,id='on',ignition=True)])
 return c


def test_reuses_soc_history_and_exclusive_activity_without_inventory_filling():
 c=provider();before=deepcopy(c);result=timeline(DAY,c)
 assert c==before and [p['soc'] for p in result['points']]==[40,41,43,42,20]
 assert len(result['inferred_charging'])==1 and result['soc_gaps']
 assert result['activity_minutes']['driving']==6
 assert result['activity_minutes']['parked']==10 and result['activity_minutes']['waiting']==5
 assert result['activity_minutes']['charging']==6
 assert sum(result['activity_minutes'].values())==1440
 assert all(not i['boundaries_confirmed'] for i in result['intervals'])
 assert any(i['kind']=='unknown' for i in result['intervals'])


def test_selected_trip_only_uses_existing_window_and_does_not_extrapolate_soc_to_edges():
 c=provider();trip=dict(started_at=at(2),ended_at=at(14),evidence_status='inferred')
 result=timeline(DAY,c,trip=trip,scope='trip')
 assert result['duration_minutes']==12 and result['trip_window']['evidence_status']=='inferred'
 assert [p['soc'] for p in result['points']]==[41,43,42]
 assert result['curve'][0]['time']>result['start_time'] and result['curve'][-1]['time']<result['end_time']
 assert sum(result['activity_minutes'].values())==12
 assert all(result['start_time']<=p['time']<=result['end_time'] for p in result['curve'])
 with pytest.raises(HTTPException):timeline(DAY,c,trip={},scope='trip')
 assert timeline(DAY,c,trip={},scope='day')['duration_minutes']==1440


def test_recorded_charging_overrides_inference_but_conflicting_movement_remains_unknown():
 c=provider();c['charging']['periods']=[dict(id='oem',first_observation=at(0),last_observation=at(12),source_field='state',source_values=['CHARGING'],sample_count=30)]
 result=timeline(DAY,c,trip=dict(started_at=at(0),ended_at=at(15)),scope='trip')
 assert not result['inferred_charging']
 assert result['intervals'][0]['label']=='Charging · OEM observed'
 assert any(r['label']=='Conflicting activity evidence' and r['kind']=='unknown' for r in result['intervals'])


def test_unknown_activity_soc_zero_and_missing_soc_remain_distinct():
 result=timeline(DAY,context([sample(0,0)]))
 assert result['first_soc']==0 and result['last_soc']==0 and result['soc_change_pp'] is None
 assert result['activity_minutes']['unknown']==1440
 missing=timeline(DAY,dict(provider(),history_points=[]))
 assert not missing['curve'] and missing['first_soc'] is None and missing['activity_minutes']['driving']==6
 assert not missing['inferred_charging']


def test_cancelled_scenario_or_incomplete_application_events_never_become_recorded_activity():
 c=context([])
 app=dict(waiting=[event(0,5,id='wait',vehicle_id='v',wait_type='traffic',status='completed'),event(5,10,id='cancel',vehicle_id='v',status='cancelled'),event(10,15,id='example',vehicle_id='v',invalid_reason='Scenario-tagged application record')],charging=[])
 result=timeline(DAY,c,application=app)
 assert result['activity_minutes']['waiting']==5
 assert result['intervals'][1]['label']=='Traffic wait · driver reported'
 assert result['application_exclusions']
 assert not result['recorded_charging'] and result['charging_supported']


def test_midnight_clipping_and_evidence_cutoff_do_not_extend_activity():
 c=context([]);c['source']['evidence_cutoff']=at(20)
 c['activity']=dict(movement_intervals=[event(0,60,id='move')])
 result=timeline(DAY,c)
 assert result['activity_minutes']['driving']==20
 late=dict(started_at='2026-12-06T23:50:00+05:30',ended_at='2026-12-07T00:10:00+05:30')
 assert timeline(DAY,c,trip=late,scope='trip')['duration_minutes']==10


def test_route_validates_vehicle_day_trip_and_preserves_financial_rows(db_session,monkeypatch):
 from test_fleet_dataset import fixture
 from app.models import User
 from app.models.finance import FinanceRideEarnings
 from app.routers.fleet import trip_activity_history
 from app.services import hourly_battery
 fixture(db_session)
 receipt=db_session.query(FinanceRideEarnings).filter_by(asset_id='a0',revision=2).one()
 receipt.raw_payload={**receipt.raw_payload,'breakdown':{**receipt.raw_payload['breakdown'],'trips':[dict(reference='trip-1',time='10:30:00',moving_minutes=15,km='10')]}}
 db_session.commit();before=deepcopy(receipt.raw_payload)
 user=User(id='u',role='fleet_operator',fleet_id='mine')
 monkeypatch.setattr(hourly_battery,'vehicle_provider_context',lambda *args,**kw:provider())
 response=Response();r=trip_activity_history('v0',date(2026,12,1),response,'trip-1','day',db_session,user)['data']
 assert r['vehicle_id']=='v0' and r['trip_id']=='trip-1' and response.headers['cache-control']=='no-store'
 assert receipt.raw_payload==before and not db_session.dirty and not db_session.new
 day_history=trip_activity_history('v0',date(2026,12,2),Response(),None,'day',db_session,user)['data']
 assert day_history['trip_id'] is None and day_history['scope']=='day'
 for vehicle,day,trip,actor in [('v1',date(2026,12,1),'trip-1',user),('v0',date(2026,12,2),'trip-1',user),('v0',date(2026,12,1),'foreign',user),('v0',date(2026,12,1),'trip-1',User(role='driver'))]:
  with pytest.raises(HTTPException):trip_activity_history(vehicle,day,Response(),trip,'day',db_session,actor)


def test_shared_movement_reader_preserves_original_float_accumulation(tmp_path):
 import gzip,json,hashlib
 from app.services.activity_metrics import _pace_summary,_qualified_movement_intervals
 rows=[dict(id=str(i),start=at(i),end=at(i+1),distance_km=.1,status='accepted',timing_confidence='inferred',daily_allocation='same_business_day') for i in range(10)]
 encoded=gzip.compress(json.dumps(rows).encode());path=tmp_path/'intervals.json.gz';path.write_bytes(encoded);stat=path.stat()
 args=(str(path),stat.st_size,stat.st_mtime_ns,hashlib.sha256(encoded).hexdigest(),600)
 expected=0.
 for _ in rows:expected+=.1
 assert _pace_summary(*args)==dict(km=expected,moving_seconds=600.,intervals=10)
 assert len(_qualified_movement_intervals(*args))==10
