from copy import deepcopy
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal as D
from app.services.day_soc_forecast import DayForecastInput,forecast_from_context
from app.services.fleet_week_plan import WeekTerms,build_week
from test_fleet_week_plan import source

def terms(**extra):return DayForecastInput(vehicle_id='v0',history_start=date(2026,11,1),history_end=date(2026,12,6),**extra)

def test_rolling_forecast_is_exactly_24_hours_with_no_past_activity_or_midnight_reset():
 c=source();before=deepcopy(c);now=datetime(2026,12,14,7,11,30,tzinfo=timezone.utc)
 r=forecast_from_context(c,terms(opening_soc='30'),now)
 assert c==before and r['points'][-1]['time']-r['points'][0]['time']==86400000
 assert r['points'][0]['soc']==30 and all(0<=p['soc']<=100 for p in r['points'])
 assert all(datetime.fromisoformat(a['start'])>=datetime.fromisoformat(r['issued_at']) and datetime.fromisoformat(a['end'])<=datetime.fromisoformat(r['target_at']) for a in r['activities'])
 assert sum((D(a['used_kwh']) for a in r['activities']),D(0))>0
 assert sum((datetime.fromisoformat(a['end'])-datetime.fromisoformat(a['start'])).total_seconds() for a in r['activities'])==86400
 assert any(a['kind']=='charging' for a in r['activities'])
 assert any(b['soc']>a['soc'] for a,b in zip(r['points'],r['points'][1:]))
 assert any(b['soc']<a['soc'] for a,b in zip(r['points'],r['points'][1:]))
 last=D('8.4')*D('30')/100+sum((D(a['added_kwh'])-D(a['used_kwh']) for a in r['activities']),D(0))
 assert abs(last/D('8.4')*100-D(str(r['closing_soc'])))<D('.011')

def test_inputs_change_the_forecast_and_no_charging_is_invented_when_disabled():
 now=datetime(2026,12,14,4,tzinfo=timezone.utc)
 a=forecast_from_context(source(),terms(opening_soc='80',charging_enabled=False),now)
 b=forecast_from_context(source(),terms(opening_soc='25',charging_enabled=False),now)
 assert a['points']!=b['points']
 assert not any(x['kind']=='charging' for x in a['activities']+b['activities'])
 assert a['minimum_soc']>=0 and b['minimum_soc']>=0

def test_late_night_window_and_default_week_contract_still_work():
 now=datetime(2026,12,14,18,29,tzinfo=timezone.utc)
 r=forecast_from_context(source(),terms(opening_soc='50'),now)
 assert r['points'][0]['soc']==50 and r['points'][-1]['time']-r['points'][0]['time']==86400000
 week=WeekTerms(vehicle_id='v0',start_date=date(2026,12,14))
 normal=build_week(source(),week,now);explicit=build_week(source(),week,now,start_minute=0,day_count=7)
 assert normal==explicit and len(normal['days'])==7
 assert all(sum(d['activity_minutes'].values())==1440 for d in normal['days'])


def test_forecast_uses_own_weekday_work_pattern_and_preserves_zero_work():
 c=source()
 for r in c['history']:r['km']='80'
 sunday=datetime(2026,12,13,4,tzinfo=timezone.utc)
 r=forecast_from_context(c,terms(opening_soc='80'),sunday)
 assert any(a['kind']=='driving' for a in r['activities'])
 for day in c['history']:day['km']='0'
 quiet=forecast_from_context(c,terms(opening_soc='80'),sunday)
 assert not any(a['kind']=='driving' for a in quiet['activities'])
 assert not any(a['kind']=='charging' for a in quiet['activities'])


def test_optional_work_breaks_create_energy_backed_dips_and_rises_without_extra_time():
 c=source()
 for day in c['history']:day['km']='45'
 before=deepcopy(c);now=datetime(2026,12,15,2,tzinfo=timezone.utc)
 r=forecast_from_context(c,terms(opening_soc='80'),now)
 assert c==before and r['charging_breaks']['enabled']
 charges=[a for a in r['activities'] if a['kind']=='charging' and a['note'].startswith('Planned charging break')]
 assert len(charges)==2
 durations=[int((datetime.fromisoformat(a['end'])-datetime.fromisoformat(a['start'])).total_seconds()/60) for a in charges]
 assert durations==[30,20]
 assert all(D(0)<D(a['added_kwh'])<=D('2.2')*D(minutes)/60*D('.9') for a,minutes in zip(charges,durations))
 for a in charges:
  first=next(p for p in r['points'] if p['time']==int(datetime.fromisoformat(a['start']).timestamp()*1000))
  last=next(p for p in r['points'] if p['time']==int(datetime.fromisoformat(a['end']).timestamp()*1000))
  assert last['soc']>first['soc'] and last['soc']<=80
  assert abs(D(str(last['soc']-first['soc']))-D(a['added_kwh'])/D('8.4')*100)<D('.011')
  assert any(e['kind']=='driving' and e['start']>=a['end'] for e in r['activities'])
 assert all(a['end']==b['start'] for a,b in zip(r['activities'],r['activities'][1:]))
 assert sum((datetime.fromisoformat(a['end'])-datetime.fromisoformat(a['start'])).total_seconds() for a in r['activities'])==86400
 closing=D('8.4')*D('.8')+sum((D(a['added_kwh'])-D(a['used_kwh']) for a in r['activities']),D(0))
 assert abs(closing/D('8.4')*100-D(str(r['closing_soc'])))<D('.011')
 old=forecast_from_context(c,terms(opening_soc='80',charge_during_breaks=False),now)
 assert old['points']!=r['points'] and not old['charging_breaks']['enabled']
 assert not any(a['note'].startswith('Planned charging break') for a in old['activities'])


def test_break_charging_respects_power_headroom_zero_work_and_disabled_access():
 c=source();now=datetime(2026,12,15,2,tzinfo=timezone.utc)
 for day in c['history']:day['km']='45'
 low=forecast_from_context(c,terms(opening_soc='80',charger_kw='.2'),now)
 high=forecast_from_context(c,terms(opening_soc='80',charger_kw='150'),now)
 low_charges=[a for a in low['activities'] if a['note'].startswith('Planned charging break')]
 high_charges=[a for a in high['activities'] if a['note'].startswith('Planned charging break')]
 assert sum(D(a['added_kwh']) for a in low_charges)<sum(D(a['added_kwh']) for a in high_charges)
 assert all(0<=p['soc']<=100 for p in low['points']+high['points'])
 disabled=forecast_from_context(c,terms(opening_soc='80',charging_enabled=False),now)
 assert not disabled['charging_breaks']['enabled'] and not any(a['kind']=='charging' for a in disabled['activities'])
 for day in c['history']:day['km']='5'
 full=forecast_from_context(c,terms(opening_soc='100'),now)
 assert not any(a['kind']=='charging' for a in full['activities'])
 assert all(b['soc']<=a['soc'] for a,b in zip(full['points'],full['points'][1:]))


def test_read_only_scope_and_financial_rows_are_preserved(db_session):
 import json
 import pytest
 from fastapi import HTTPException
 from app.services.day_soc_forecast import forecast
 from app.models import ToolCallLog
 from app.models.finance import FinanceRideEarnings
 from test_fleet_week_plan import fixture
 db=db_session;user=fixture(db);user.access_mode='read_only';db.commit()
 before=[json.dumps(r.raw_payload,sort_keys=True) for r in db.query(FinanceRideEarnings).order_by(FinanceRideEarnings.id)]
 r=forecast(db,user,terms(),datetime(2026,12,14,10,tzinfo=timezone.utc))
 assert r['vehicle']['id']=='v0' and r['opening_basis']['needs_current_reading']
 assert before==[json.dumps(r.raw_payload,sort_keys=True) for r in db.query(FinanceRideEarnings).order_by(FinanceRideEarnings.id)]
 assert not db.new and not db.dirty and db.query(ToolCallLog).count()==0
 with pytest.raises(HTTPException) as denied:forecast(db,user,terms().model_copy(update={'vehicle_id':'v1'}))
 assert denied.value.status_code==404


def test_forecast_opening_uses_the_same_clock_qualification_as_history(db_session,monkeypatch):
 from app.services import day_soc_forecast as service
 from test_fleet_week_plan import fixture
 user=fixture(db_session)
 source=dict(closing_observations={'good':dict(at='2026-12-05T12:00:00Z',packet_at='2026-12-05T12:00:00Z',value=35),'stale':dict(at='2026-12-06T10:00:00Z',packet_at='2026-12-06T12:00:00Z',value=90)})
 monkeypatch.setattr(service,'recorded_stationary',lambda *a,**kw:source)
 result=service.forecast(db_session,user,terms(),datetime(2026,12,14,4,tzinfo=timezone.utc))
 assert result['points'][0]['soc']==35 and result['opening_basis']['observed_at']=='2026-12-05T12:00:00Z'


def test_day_preview_get_validation_and_authentication(db_session):
 from fastapi.testclient import TestClient
 from app.main import app
 from app.database import get_db
 from app.services.auth import get_current_user
 from test_fleet_week_plan import fixture
 user=fixture(db_session);user.access_mode='read_only';db_session.commit();db_session.refresh(user)
 query='/api/v1/fleet/planning/day/preview?vehicle_id=v0&history_start=2026-11-01&history_end=2026-12-06'
 with TestClient(app) as client:assert client.get(query).status_code==401
 app.dependency_overrides[get_db]=lambda:db_session
 app.dependency_overrides[get_current_user]=lambda:user
 try:
  with TestClient(app) as client:
   r=client.get(query);assert r.status_code==200 and r.headers['cache-control']=='no-store'
   assert client.get(query+'&opening_soc=101').status_code==422
   assert client.get(query+'&charger_kw=nan').status_code==422
   assert client.get(query.replace('vehicle_id=v0','vehicle_id=v1')).status_code==404
 finally:app.dependency_overrides.clear()
