from copy import deepcopy
from datetime import date,datetime,timedelta
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from app.services.inferred_trip_replay import build,qualified_points,preview,ingest,FEATURE
from app.services.vehicle_activity import instant

DAY=date(2026,12,6)
def at(minutes):return (datetime.fromisoformat('2026-12-06T00:00:00+05:30')+timedelta(minutes=minutes)).isoformat()
def point(i,**extra):return dict(id=str(i),at=at(i),location_at=at(i),packet_at=at(i),latitude=28.6+i*.0001,longitude=77.4,coordinates_valid=True,source_sha256='hash',source_row=i,**extra)
def evidence():return dict(route_source=dict(evidence_cutoff=at(1440),continuity_seconds=180,revision='original'),route_observations=[point(i) for i in range(1,11)],route_journeys=[dict(id='j1',start=at(1),end=at(5),distance_km=1.23,source='odometer'),dict(id='j2',start=at(8),end=at(10),distance_km=.5,source='gps_partial')])
def history():return dict(points=[dict(time=instant(at(1)).timestamp()*1000,soc=80),dict(time=instant(at(5)).timestamp()*1000,soc=75)],intervals=[dict(kind='charging',start=at(6),end=at(7),duration_minutes=1,evidence_status='recorded',label='Charging · OEM observed')])
def run(e=None,h=None):return build(dict(id='v',code='code'),DAY,e or evidence(),h or history(),catalog=dict(stations=[]))


def test_only_own_dataset_points_define_endpoints_and_continuous_trace():
 e=evidence();before=deepcopy(e);r=run(e)
 assert e==before and r==run(e)
 assert len(r['trips'])==2 and r['total_distance_km']==1.73
 for trip in r['trips']:
  trace=r['traces'][trip['id']]
  assert trip['origin']==trace['path'][0] and trip['destination']==trace['path'][-1]
  assert all(any(p['latitude']==q['lat'] and p['longitude']==q['lng'] for p in e['route_observations']) for q in trace['path'])
  assert not trip['boundaries_confirmed'] and trip['evidence_status']=='inferred'
  assert trip['payout'] is None and trip['kwh_used'] is None
 assert r['charging_stops'][0]['duration_minutes']==1 and r['charging_stops'][0]['station'] is None
 assert instant(at(6))<=instant(r['charging_stops'][0]['location']['observed_at'])<=instant(at(7))


def test_missing_gps_never_receives_other_locations_but_keeps_movement():
 e=evidence();e['route_observations']=[];r=run(e)
 assert len(r['trips'])==2 and r['unmapped_trips']==2 and r['qualified_points']==0
 assert all(t['origin'] is None and t['destination'] is None for t in r['trips'])
 assert r['charging_stops'][0]['location'] is None and not r['station_candidates']


def test_qualification_rejects_conflicts_stale_invalid_future_and_sorts_duplicates():
 rows=[point(2),point(1),point(2),point(3),{**point(3),'latitude':10},point(4,invalid_location=True),{**point(5),'packet_at':at(11)},point(1500)]
 points,counts=qualified_points(rows,instant(at(1440)))
 assert [instant(p['observed_at']) for p in points]==[instant(at(1)),instant(at(2))]
 assert counts['duplicate_locations']==1 and counts['conflicting_locations']==2 and counts['unqualified_locations']==3


def test_gaps_retained_in_source_and_no_midnight_or_cutoff_extension():
 e=evidence();e['route_observations']=[point(1),point(10)];e['route_journeys']=[dict(id='gap',start=at(1),end=at(10),distance_km=2,source='odometer'),dict(id='midnight',start=at(1430),end=at(1450),distance_km=2)]
 r=run(e);assert len(r['trips'])==1
 assert next(iter(r['traces'].values()))['gaps'][0]['seconds']==540
 e['route_source']['evidence_cutoff']=at(9);assert not run(e)['trips']


def test_charging_location_requires_contemporaneous_stationary_cluster():
 e=evidence();e['route_observations']=[point(1),point(10)];assert run(e)['charging_stops'][0]['location'] is None
 e=evidence();e['route_observations'][6]['latitude']=30
 assert run(e)['charging_stops'][0]['location'] is not None # impossible jump is removed, not adopted
 h=history();h['intervals']=[];assert not run(h=h)['charging_stops']


def test_preview_is_scoped_readonly_and_ingestion_is_idempotent(db_session,monkeypatch):
 from test_fleet_dataset import fixture
 from app.models import User,ToolCallLog
 from app.models.finance import FinanceAsset,FinanceRideEarnings
 from app.services import inferred_trip_replay as service
 fixture(db_session)
 asset=db_session.get(FinanceAsset,'a0');asset.external_asset_id='ckiv000001493'
 user=User(id='actor',email='review@example.test',role='fleet_operator',fleet_id='mine',full_name='Reviewer')
 db_session.add(user);db_session.commit()
 before=[(r.id,deepcopy(r.raw_payload)) for r in db_session.query(FinanceRideEarnings)]
 monkeypatch.setattr(service,'recorded_stationary',lambda *a,**kw:evidence())
 monkeypatch.setattr(service,'vehicle_provider_context',lambda *a,**kw:{})
 monkeypatch.setattr(service,'timeline',lambda *a,**kw:history())
 monkeypatch.setattr(service,'station_catalog',lambda:dict(stations=[]))
 r=preview(db_session,user,'v0',DAY)
 assert not r['persisted'] and db_session.query(ToolCallLog).count()==0 and not db_session.dirty
 one=ingest(db_session,user,'v0',DAY);two=ingest(db_session,user,'v0',DAY)
 assert one==two and one['persisted'] and db_session.query(ToolCallLog).filter_by(feature=FEATURE).count()==1
 assert before==[(r.id,r.raw_payload) for r in db_session.query(FinanceRideEarnings)]
 for actor,vehicle in [(user,'v1'),(User(role='driver'),'v0'),(User(role='fleet_operator',fleet_id='other'),'v0')]:
  with pytest.raises(HTTPException):preview(db_session,actor,vehicle,DAY)
 user.access_mode='read_only'
 with pytest.raises(HTTPException):ingest(db_session,user,'v0',DAY)

def test_charges_only_attach_to_the_containing_trip_and_preserve_day_history():
    h=history()
    h['intervals'].append({**h['intervals'][0], 'start':at(2), 'end':at(4), 'duration_minutes':2})
    h['points'].extend(dict(time=instant(at(i)).timestamp()*1000,soc=soc) for i,soc in [(2,20),(4,40)])
    h['points'].sort(key=lambda p:p['time'])
    result=run(h=h)
    first, second=result['trips']
    between, during=result['charging_stops']
    assert between['scope']=='between_trips' and between['trip_id'] is None
    assert during['scope']=='trip' and during['trip_id']==first['id']
    assert (during['soc_start'],during['soc_end'])==(20,40)
    assert result['traces'][first['id']]['charging_stops']==[during]
    assert result['traces'][second['id']]['charging_stops']==[]
