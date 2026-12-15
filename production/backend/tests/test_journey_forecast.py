from copy import deepcopy
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal as D
import json
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app.services import journey_forecast as service
from app.services.journey_forecast import JourneyInput
from test_fleet_week_plan import source,fixture

NOW=datetime(2026,12,15,4,tzinfo=timezone.utc)

def terms(**extra):
 return JourneyInput(vehicle_id='v0',history_start=date(2026,11,1),history_end=date(2026,12,6),
  origin_lat=21.17,origin_lng=72.83,destination_lat=21.21,destination_lng=72.87,**extra)

def context():return service.prepare(source(),{},'CK-0')

def road(km=20,minutes=60):
 return dict(route_id='road1',distance_km=km,duration_min=minutes,geometry={'type':'LineString','coordinates':[[72.83,21.17],[72.87,21.21]]},evidence='calculated',basis='Provider road route')

def model(mode='live',**lead):
 return dict(profile=dict(live_verified=True),forecasts=[dict(mode=mode,forecast_id='model1',issued_at=NOW.isoformat(),target_at=(NOW+timedelta(minutes=5)).isoformat(),observed_start_soc=80,
  lead=dict(status='ok',model_version='frozen-model',checksum='checked',predicted_soc=79,**lead))])

def test_prepare_is_repeatable_preserves_originals_zero_and_source_time():
 c=source();c['inventory'].update(capacity_kwh=None,wh_per_km=None,baseline_soc=None);before=deepcopy(c)
 a=service.prepare(c,{},'A');b=service.prepare(c,{},'A')
 assert a==b and c==before and all(a['inputs'][key]['evidence']=='estimated' for key in ('capacity_kwh','wh_per_km','opening_soc'))
 assert a['inputs']['opening_soc']['observed_at'] is None and a['locations'][0]['evidence_status']=='estimated'
 qualified=dict(closing_observations={'day':dict(at='2026-12-06T12:00:00Z',value=0)})
 assert service.prepare(c,{},'A',qualified)['inputs']['opening_soc']==dict(value=0.,evidence='provider_recorded',basis='Qualified provider SOC at its original timestamp',observed_at='2026-12-06T12:00:00Z')
 variants=[service.prepare(c,{},str(i)) for i in range(20)]
 assert len({(r['inputs']['opening_soc']['value'],r['behaviour']['style']) for r in variants})>1


def test_missing_work_uses_explicit_planning_seeds_but_known_zero_days_stay_zero():
 c=source();c['history']=[]
 seeded=service.prepare(c,{},'A')
 assert seeded['source']['seeded_history_days']==7 and all(r['evidence_status']=='estimated' for r in seeded['history'])
 c['history']=[dict(date='2026-12-06',km='0')]
 known=service.prepare(c,{},'A')
 assert known['history']==c['history'] and 'seeded_history_days' not in known['source']


def test_model_read_preserves_canonical_subject_timeout_and_foreign_scope(db_session,monkeypatch):
 from test_fleet_soc5 import setup
 from app.routers import soc5
 user,_=setup(db_session,monkeypatch);calls=[]
 def read(path,params,body=None,**kwargs):calls.append((path,params,kwargs));return {}
 monkeypatch.setattr(soc5,'internal',read)
 service.model_evidence(db_session,user,'linked')
 assert calls==[('/v1/vehicle',{'tenant':'dealer-finance-demo','vehicle':'canonical','comparison':'false'},{'timeout':3})]
 user.fleet_id='other';calls.clear()
 with pytest.raises(HTTPException):service.model_evidence(db_session,user,'linked')
 assert not calls


def test_day_forecast_uses_the_same_relative_style_assumption(db_session):
 from app.services.day_soc_forecast import forecast,DayForecastInput
 user=fixture(db_session)
 def run(style):return forecast(db_session,user,DayForecastInput(vehicle_id='v0',history_start='2026-11-01',history_end='2026-12-06',style=style),NOW)
 smooth,harsh=run('smooth'),run('harsh')
 assert D(harsh['assumptions']['planning_wh_per_km'])>D(smooth['assumptions']['planning_wh_per_km'])
 assert harsh['source']['style_override']['evidence']=='user_entered'

def test_arrival_cards_curve_and_shared_formula_reconcile_with_style_and_known_zero():
 c=context();before=deepcopy(c)
 smooth=service.calculate(c,terms(opening_soc=80,style='smooth'),road(),{},NOW)
 harsh=service.calculate(c,terms(opening_soc=80,style='harsh'),road(),{},NOW)
 assert c==before and smooth['arrival_soc']>harsh['arrival_soc'] and smooth['range_km']>harsh['range_km']
 for r in (smooth,harsh):
  assert r['points'][0]['soc']==r['opening_soc']==80
  assert r['points'][-1]['soc']==r['arrival_soc']
  assert r['points'][-1]['time']==int(datetime.fromisoformat(r['arrival_at']).timestamp()*1000)
  assert all(0<=p['soc']<=100 for p in r['points'])
  predicted=80-D(r['energy_plan']['journey_energy_kwh'])/D(r['energy_plan']['capacity_kwh'])*100
  assert abs(D(str(r['arrival_soc']))-predicted)<D('.011')
 same=service.calculate(c,terms(style=c['behaviour']['style']),road(),{},NOW)
 automatic=service.calculate(c,terms(),road(),{},NOW)
 assert same['arrival_soc']==automatic['arrival_soc'] and same['behaviour']['relative_energy_factor']=='1'
 zero=service.calculate(c,terms(opening_soc=0),road(),{},NOW)
 assert zero['opening_soc']==zero['arrival_soc']==0 and zero['status']=='charge_required'

def test_qualified_model_only_changes_the_short_prefix_and_never_extends_archived_predictions():
 r=service.calculate(context(),terms(opening_soc=80),road(),model(),NOW)
 assert r['model']['applied'] and r['model']['minutes']==5
 boundary=int((NOW+timedelta(minutes=5)).timestamp()*1000)
 assert any(p['time']==boundary for p in r['points'])
 assert abs(next(p['soc'] for p in r['points'] if p['time']==boundary)-78.85)<.03
 archived=service.calculate(context(),terms(opening_soc=80),road(),model('archived_replay'),NOW)
 baseline=service.calculate(context(),terms(opening_soc=80),road(),{},NOW)
 assert not archived['model']['applied'] and archived['model']['status']=='archived_reference'
 assert archived['arrival_soc']==baseline['arrival_soc'] and archived['points']==baseline['points']
 dated=service.calculate(context(),terms(),road(),model(),NOW)
 assert not dated['model']['applied']

@pytest.mark.parametrize('change',[dict(status='fallback'),dict(checksum=''),dict(predicted_soc=81),dict(predicted_soc=float('nan'))])
def test_model_fallbacks_or_unsupported_changes_are_never_labelled_model_assisted(change):
 data=model();data['forecasts'][0]['lead'].update(change)
 r=service.calculate(context(),terms(opening_soc=80),road(),data,NOW)
 assert not r['model']['applied']

def test_model_rejects_future_issue_mismatched_start_and_delayed_departure():
 for edit in (dict(issued_at=(NOW+timedelta(minutes=1)).isoformat()),dict(observed_start_soc=50)):
  data=model();data['forecasts'][0].update(edit)
  assert not service.calculate(context(),terms(opening_soc=80),road(),data,NOW)['model']['applied']
 delayed=service.calculate(context(),terms(opening_soc=80,departure_at=NOW+timedelta(hours=1)),road(),model(),NOW)
 assert not delayed['model']['applied']
 for field in ('profile','lead'):
  broken=model()
  if field=='lead':broken['forecasts'][0]['lead']=['bad']
  else:broken['profile']=['bad']
  assert not service.calculate(context(),terms(opening_soc=80),road(),broken,NOW)['model']['applied']

def test_predeparture_charge_is_power_bounded_and_delays_arrival_once():
 r=service.calculate(context(),terms(opening_soc=15,include_charging=True),road(20,60),{},NOW)
 assert r['charging']['applied'] and r['departure_soc']>15 and r['arrival_soc']>=15
 assert (datetime.fromisoformat(r['arrival_at'])-NOW).total_seconds()==(r['charging']['minutes']+60)*60
 assert abs(D(str(r['charging']['wall_kwh']))*D('.9')-D(str(r['charging']['battery_kwh'])))<D('.01')
 assert r['points'][-1]['soc']==r['arrival_soc'] and any(b['soc']>a['soc'] for a,b in zip(r['points'],r['points'][1:]))
 assert r['departure_soc']<=95 and r['status']=='within_planning_budget'
 empty=service.calculate(context(),terms(opening_soc=0,include_charging=True),road(450,600),{},NOW)
 assert empty['arrival_soc']==0 and empty['status']=='intermediate_charge_required'

def test_route_estimates_are_explicit_and_invalid_geography_is_not_seeded(db_session,monkeypatch):
 user=fixture(db_session);monkeypatch.setattr(service,'model_evidence',lambda *a:{})
 from app.services import road_route_plan
 def missing(*a):raise HTTPException(503,'Offline')
 monkeypatch.setattr(road_route_plan,'road_routes',missing)
 r=service.preview(db_session,user,terms(),NOW)
 assert r['route']['evidence']=='estimated' and r['route']['geometry'] is None and r['arrival_soc'] is not None
 def invalid(*a):raise HTTPException(422,'Not on road')
 monkeypatch.setattr(road_route_plan,'road_routes',invalid)
 with pytest.raises(HTTPException) as error:service.preview(db_session,user,terms(),NOW)
 assert error.value.status_code==422

def test_scope_read_only_financial_isolation_and_query_contract(db_session,monkeypatch):
 from app.models.finance import FinanceRideEarnings
 from app.models import ToolCallLog
 from fastapi.testclient import TestClient
 from app.main import app
 from app.database import get_db
 from app.services.auth import get_current_user
 from app.services import road_route_plan
 user=fixture(db_session);user.access_mode='read_only';db_session.commit()
 monkeypatch.setattr(service,'model_evidence',lambda *a:{})
 monkeypatch.setattr(road_route_plan,'road_routes',lambda *a:[road()])
 before=[json.dumps(row.raw_payload,sort_keys=True) for row in db_session.query(FinanceRideEarnings).order_by(FinanceRideEarnings.id)]
 with pytest.raises(HTTPException):service.preview(db_session,user,terms().model_copy(update={'vehicle_id':'v1'}),NOW)
 query='/api/v1/fleet/planning/journey/preview?vehicle_id=v0&history_start=2026-11-01&history_end=2026-12-06&origin_lat=21.17&origin_lng=72.83&destination_lat=21.21&destination_lng=72.87'
 with TestClient(app) as client:assert client.get(query).status_code==401
 app.dependency_overrides[get_db]=lambda:db_session;app.dependency_overrides[get_current_user]=lambda:user
 try:
  with TestClient(app) as client:
   response=client.get(query);assert response.status_code==200 and response.headers['cache-control']=='no-store'
   assert client.get(query+'&style=unknown').status_code==422
   assert client.get(query+'&charger_kw=nan').status_code==422
   assert client.get(query.replace('history_end=2026-12-06','history_end=2025-12-06')).status_code==422
   assert client.get(query+'&unknown=1').status_code==422
   assert client.get(query.replace('vehicle_id=v0','vehicle_id=v1')).status_code==404
 finally:app.dependency_overrides.clear()
 assert before==[json.dumps(row.raw_payload,sort_keys=True) for row in db_session.query(FinanceRideEarnings).order_by(FinanceRideEarnings.id)]
 assert not db_session.new and not db_session.dirty and db_session.query(ToolCallLog).count()==0


def test_journey_query_keeps_pinned_fastapi_compatibility_and_validation():
 from starlette.requests import Request
 from fastapi.exceptions import RequestValidationError
 from app.routers.fleet import journey_query,_journey_parameters
 from urllib.parse import urlencode
 values=dict(vehicle_id='v',history_start='2026-12-01',history_end='2026-12-06',origin_lat=21.17,origin_lng=72.83,destination_lat=21.18,destination_lng=72.84)
 def request(data):return Request(dict(type='http',query_string=urlencode(data).encode(),headers=[]))
 result=journey_query(request(values));assert result.vehicle_id=='v'
 assert {p['name'] for p in _journey_parameters}==set(JourneyInput.model_fields)
 assert all(p['in']=='query' for p in _journey_parameters)
 for invalid in [dict(values,history_start='2027-01-01'),dict(values,opening_soc=101),dict(values,unknown='x'),dict(values,destination_lat=21.17,destination_lng=72.83)]:
  with pytest.raises(RequestValidationError) as error:journey_query(request(invalid))
  assert all(e['loc'][0]=='query' for e in error.value.errors())
