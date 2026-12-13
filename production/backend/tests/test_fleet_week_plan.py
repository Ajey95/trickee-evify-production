from copy import deepcopy
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal as D
from types import SimpleNamespace
import json
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app.services.fleet_week_plan import WeekTerms,DayTerms,build_week
from app.services import fleet_week_data as service
from app.models import Fleet,Vehicle,User,ToolCallLog
from app.models.finance import FinancePartner,FinanceAsset,FinanceRideEarnings

NOW=datetime(2026,12,12,10,tzinfo=timezone.utc)

def source():
 return dict(vehicle=dict(id='v0',code='CK-0',model='Vehicle model',label='Vehicle model · CK-0',model_evidence='Assumed'),inventory=dict(capacity_kwh='8.4',wh_per_km='90',baseline_soc='25',baseline_at='2026-12-06T18:29:00+00:00'),history=[dict(date=str(date(2026,11,1)+timedelta(days=i)),km='80' if i%7 else '0') for i in range(35)],locations=[dict(lat=10.,lng=76.,label='Estimated A'),dict(lat=10.03,lng=76.03,label='Estimated B')],typical_leg_km='5',speed_kmh='23',tariff_per_kwh='12.5',tariff_basis='Estimated ledger rate',source=dict(history_start='2026-11-01',history_end='2026-12-06',inventory_as_of='2026-12-06T18:29:00Z',evidence_through='2026-12-06',activity_revision='preserved',digest='sha',work_days=35,geography='unconfirmed'))

def terms(**kw):return WeekTerms(vehicle_id='v0',start_date=date(2026,12,12),**kw)

def test_full_day_carry_conservation_loss_and_cost():
 plan=build_week(source(),terms(),NOW);previous=None
 assert len(plan['days'])==7 and plan['decision_authorized'] is False
 for day in plan['days']:
  events=day['activities'];assert events[0]['start_minute']==0 and events[-1]['end_minute']==1440
  assert all(a['end_minute']==b['start_minute'] for a,b in zip(events,events[1:]))
  opening=D(day['opening_kwh']);closing=D(day['closing_kwh'])
  assert previous is None or opening==previous
  assert opening+D(day['added_kwh'])-D(day['used_kwh'])==closing
  assert sum(D(a['used_kwh']) for a in events)==D(day['used_kwh'])
  assert sum(D(a['added_kwh']) for a in events)==D(day['added_kwh'])
  assert sum(D(a['distance_km']) for a in events)==D(day['distance_km'])
  assert abs(D(day['wall_kwh'])*D('.90')-D(day['added_kwh']))<D('.000001')
  assert abs(D(day['charging_cost'])-D(day['wall_kwh'])*D('12.5'))<=D('.00501')
  assert all(0<=D(a['closing_kwh'])<=D('8.4') for a in events)
  assert day['hours'][0]['soc']==day['opening_soc'] and day['hours'][-1]['soc']==day['closing_soc']
  assert len(day['hours'])==25;previous=closing
  if D(day['minimum_soc'])<D(15):assert day['status']=='needs_review'
 assert plan['assumptions']['planning_wh_per_km']=='103.50'
 assert D(plan['summary']['charging_cost'])==sum(D(d['charging_cost']) for d in plan['days'])

def test_zero_days_and_missing_inputs():
 c=source();c['history']=[dict(date='2026-11-01',km='0')]
 p=build_week(c,terms(),NOW)
 assert all(d['distance_km']=='0.00' and D(d['used_kwh'])>0 and d['charging_cost']=='0.00' and d['status']=='rest_day' for d in p['days'])
 c['history']=[]
 with pytest.raises(ValueError,match='history'):build_week(c,terms(),NOW)
 c=source();c['inventory']['capacity_kwh']=None
 with pytest.raises(ValueError,match='capacity'):build_week(c,terms(),NOW)

def test_varied_day_profiles_and_complete_activity_accounting():
 p=build_week(source(),terms(),NOW);stops=[];legs=[]
 assert p['version']=='fleet-week-plan-v2'
 for d in p['days']:
  assert sum(d['activity_minutes'].values())==1440
  assert d['activity_minutes']['driving']==d['driving_minutes']
  assert d['activity_minutes']['parked']>0
  if D(d['requested_km'])>0:assert d['activity_minutes']['break']+d['rest_during_charging_minutes']>=35
  assert d['rest_during_charging_minutes']==sum(a.get('rest_overlap_minutes',0) for a in d['activities'])
  assert len(d['soc_timeline'])>=25
  assert d['soc_timeline'][0]['soc']==d['opening_soc'] and d['soc_timeline'][-1]['soc']==d['closing_soc']
  assert all(0<=a['start_minute']<a['end_minute']<=1440 for a in d['activities'])
  assert sum(D(a['distance_km']) for a in d['activities'])==D(d['distance_km'])
  for a in d['activities']:
   if a['kind']=='work_stop':stops.append(a['end_minute']-a['start_minute'])
   if a['kind']=='driving':legs.append(a['distance_km'])
  for a,b in zip(d['soc_timeline'],d['soc_timeline'][1:]):
   if D(b['soc'])>D(a['soc']):assert a['activity']=='charging'
 assert len(set(stops))>2 and min(stops)>=4 and max(stops)<=16
 assert len(set(legs))>2
 assert sum(d['activity_minutes']['waiting'] for d in p['days'])>0
 assert any(a['kind']=='driving' and a['start_minute']>=15*60 for d in p['days'] for a in d['activities'])
 assert sum(p['summary']['activity_minutes'].values())==7*1440

def test_charger_cap_taper_and_phases_are_not_extra_sessions():
 from app.services.fleet_week_plan import charging_steps
 steps=charging_steps(D('6'),D('1.98'),D('8.4'),D(150),D('.9'))
 assert len(steps)==2 and steps[0][2]==D('4.2') and steps[1][2]==D('2.1')
 p=build_week(source(),terms(charger_kw=150),NOW)
 for d in p['days']:
  charges=[a for a in d['activities'] if a['kind']=='charging']
  assert all(D(a['wall_kw'])<=D('4.201') for a in charges)
  assert abs(sum(D(a['wall_kwh']) for a in charges)-D(d['wall_kwh']))<D('.00001')
  expected=sum(a['kind']=='charging' and (i==0 or d['activities'][i-1]['kind']!='charging') for i,a in enumerate(d['activities']))
  assert expected==d['charging_sessions']

def test_disabled_mid_shift_charging_and_rest_days_do_not_gain_fictional_work():
 p=build_week(source(),terms(mid_shift_charging=False),NOW)
 for d in p['days']:
  assert not any(a['kind']=='charging' and a['start_minute']<19*60 and a['end_minute']>9*60 for a in d['activities'])
  if not d['working']:assert d['distance_km']=='0.00' and d['driving_minutes']==0
 p=build_week(source(),terms(opening_soc=0,charging_enabled=False),NOW)
 assert p['summary']['added_kwh']=='0.000000'
 assert all(0<=D(a['closing_kwh']) for d in p['days'] for a in d['activities'])

def test_time_energy_and_single_leg_shortfalls():
 p=build_week(source(),terms(charging_enabled=False),NOW)
 assert p['summary']['review_days']>0 and D(p['summary']['unserved_km'])>0
 p=build_week(source(),terms(leg_km=200),NOW)
 assert p['days'][0]['status']=='needs_review' and 'single-charge' in p['days'][0]['reasons'][0]
 p=build_week(source(),terms(days=[DayTerms(date=date(2026,12,12),start='09:00',end='10:00',distance_km=100)]),NOW)
 assert D(p['days'][0]['unserved_km'])>0

def test_ist_midnight_and_validation():
 p=build_week(source(),terms(),datetime(2026,12,11,19,tzinfo=timezone.utc))
 assert datetime.fromtimestamp(p['days'][0]['hours'][0]['time']/1000,timezone.utc).isoformat()=='2026-12-11T18:30:00+00:00'
 with pytest.raises(ValueError):build_week(source(),terms(),NOW+timedelta(days=1))
 for changes in [dict(reserve_pct=51),dict(charger_kw=0),dict(opening_soc='NaN'),dict(use_planning_coordinates=True),dict(days=[DayTerms(date=date(2026,12,1))])]:
  with pytest.raises(ValidationError):terms(**changes)
 with pytest.raises(ValidationError):DayTerms(date=date(2026,12,12),start='23:00',end='02:00')

def test_determinism_and_coordinate_assumption():
 c=source();p=build_week(c,terms(),NOW)
 assert p==build_week(c,terms(),NOW)
 assert p['plan_id']==build_week(c,terms(),NOW+timedelta(seconds=1))['plan_id']
 a=dict(lat=10,lng=76,label='A');b=dict(lat=10.01,lng=76.01,label='B');far=dict(lat=10.1,lng=76.1,label='Far')
 near=build_week(c,terms(origin=a,destination=b,use_planning_coordinates=True),NOW)
 away=build_week(c,terms(origin=a,destination=far,use_planning_coordinates=True),NOW)
 assert near['days'][0]['distance_km']!=away['days'][0]['distance_km'] and near['plan_id']!=away['plan_id']
 assert 'not road routing' in near['days'][0]['distance_basis']
 manual=build_week(c,terms(origin=a,destination=far,use_planning_coordinates=True,leg_km=5),NOW)
 assert manual['days'][0]['distance_basis']=='User-entered work-leg distance'

def fixture(db):
 db.add_all([Fleet(id='mine',name='Mine',city='Planning'),Fleet(id='other',name='Other',city='Planning'),FinancePartner(id='p',name='Partner',is_active=True)]);db.flush()
 user=User(id='u',email='planner@example.test',full_name='Planner',role='fleet_operator',fleet_id='mine');db.add(user)
 for i,fleet in enumerate(['mine','other']):
  db.add(Vehicle(id=f'v{i}',fleet_id=fleet,vehicle_code=f'CK-{i}',make='montra'));db.flush()
  profile=dict(loan_estimate=dict(assumed_model='Super Auto'),work_alignment=dict(rates=dict(baseline_wh_per_km='90')))
  db.add(FinanceAsset(id=f'a{i}',partner_id='p',external_asset_id=f'CK-{i}',operational_vehicle_id=f'v{i}',source='dealer-demo-history',data_tag='finance',mapping=dict(dealer_profile=profile,oem_history=dict(as_of='2026-12-06'),oem_profile=dict(oem='montra'))));db.flush()
  for n in range(3):
   when=date(2026,12,4)+timedelta(days=n)
   payload=dict(alignment=dict(observed_available=False,estimated_km='80'),breakdown=dict(date=str(when),activity_revision='old-revision',version='dataset-activity-v2',totals=dict(km='80',payout='1000',operating_net='700',charging_cash='100',work_cash_surplus='800'),battery_ledger=dict(usable_kwh='8.4',closing_kwh='2.1',net_consumed_kwh='7.2',wall_purchased_kwh='8'),trips=[dict(km='5',moving_minutes='15',origin=dict(latitude=10,longitude=76),destination=dict(latitude=10.01,longitude=76.01))],activity=dict(coordinate_samples=[dict(lat=10,lng=76,observed_at='2026-12-06T01:00:00Z')]*100)))
   db.add(FinanceRideEarnings(id=f'r{i}{n}',partner_id='p',asset_id=f'a{i}',source='dealer-demo-v1',ride_id=str(when),revision=1,payload_hash=f'h{i}{n}',completed_at=datetime(when.year,when.month,when.day,12),currency='INR',payout=1000,evidence_level='demo_scenario',source_reference='Fixture',raw_payload=payload,status='completed'))
 db.commit();return user

def test_scoped_small_projection_preserves_finance(db_session):
 db=db_session;u=fixture(db);before=[json.dumps(r.raw_payload,sort_keys=True) for r in db.query(FinanceRideEarnings).order_by(FinanceRideEarnings.id)]
 result=service.catalog(db,u,date(2026,12,4),date(2026,12,6),NOW)
 assert len(result['vehicles'])==1 and result['vehicles'][0]['catalog']['label']=='Super Auto · CK-0'
 assert len(json.dumps(result))<6000 and len(result['vehicles'][0]['days'])==1
 c=service.context(db,u,terms());assert len(c['history'])==3
 assert any(p['evidence_status']=='provider_recorded' for p in c['locations'])
 assert 'coordinate_samples' not in str(c)
 assert before==[json.dumps(r.raw_payload,sort_keys=True) for r in db.query(FinanceRideEarnings).order_by(FinanceRideEarnings.id)]
 with pytest.raises(HTTPException):service.context(db,u,WeekTerms(vehicle_id='v1',start_date=date(2026,12,12)))
 db.get(Vehicle,'v0').deleted_at=NOW.replace(tzinfo=None);db.commit()
 with pytest.raises(HTTPException):service.context(db,u,terms())

def test_partial_day_retains_inventory_and_positive_coverage_but_cannot_prove_zero_work(db_session):
 db=db_session;u=fixture(db)
 rows=db.query(FinanceRideEarnings).filter_by(asset_id='a0').order_by(FinanceRideEarnings.completed_at).all()
 for index,row in enumerate(rows):
  raw=deepcopy(row.raw_payload);raw['alignment']['version']='recorded-distance-v3';raw['alignment']['complete_day']=False
  if index==0:raw['breakdown']['totals']['km']='0'
  row.raw_payload=raw
 db.commit();before=[json.dumps(r.raw_payload,sort_keys=True) for r in rows]
 context=service.context(db,u,terms())
 assert context['inventory']['baseline_soc'] is not None
 assert context['source']['partial_history_days']==len(context['history'])==2
 assert all(D(row['km'])>0 for row in context['history'])
 p=service.preview(db,u,terms(),NOW)
 assert 'partial-day' in p['days'][0]['basis']
 assert before==[json.dumps(r.raw_payload,sort_keys=True) for r in rows]

def test_missing_gps_cancellation_and_unknown(db_session):
 db=db_session;u=fixture(db)
 for row in db.query(FinanceRideEarnings).filter_by(asset_id='a0'):
  raw=deepcopy(row.raw_payload);raw['breakdown'].pop('activity');row.raw_payload=raw
 db.commit();assert all(p['evidence_status']=='estimated' for p in service.context(db,u,terms())['locations'])
 old=db.get(FinanceRideEarnings,'r02');db.add(FinanceRideEarnings(id='cancel',partner_id=old.partner_id,asset_id=old.asset_id,source=old.source,ride_id=old.ride_id,revision=2,payload_hash='cancel',completed_at=old.completed_at,payout=0,evidence_level='demo_scenario',source_reference='Fixture',status='cancelled'));db.commit()
 r=service.catalog(db,u,date(2026,12,4),date(2026,12,6),NOW)
 assert r['vehicles'][0]['days'][0]['date']=='2026-12-05'
 empty=service.catalog(db,u,date(2026,1,1),date(2026,1,2),NOW)
 assert empty['vehicles'][0]['totals']['payout'] is None and empty['vehicles'][0]['days']==[]

def test_saved_plan_idempotence_and_authority(db_session):
 db=db_session;u=fixture(db);one=service.save(db,u,terms(),NOW);two=service.save(db,u,terms(),NOW+timedelta(seconds=1))
 assert one==two and db.query(ToolCallLog).count()==1 and db.query(FinanceRideEarnings).count()==6
 assert service.saved(db,u,one['id'])==one and len(service.saved_list(db,u,'v0'))==1
 with pytest.raises(HTTPException):service.saved(db,SimpleNamespace(id='stranger',fleet_id='mine',role='fleet_operator'),one['id'])
 u.fleet_id='other'
 with pytest.raises(HTTPException):service.saved(db,u,one['id'])
 u.fleet_id='mine';u.access_mode='read_only'
 assert service.preview(db,u,terms(),NOW)['days']
 with pytest.raises(HTTPException):service.save(db,u,terms(),NOW)

def test_v2_does_not_replace_opaque_previous_saved_snapshots(db_session):
 db=db_session;u=fixture(db)
 previous={'version':'fleet-week-plan-v1','plan_id':'prior-plan','retained_audit_field':'unchanged'}
 db.add(ToolCallLog(id='prior-snapshot',user_id=u.id,vehicle_id='v0',fleet_id='mine',feature=service.FEATURE,tool_name='fleet-week-plan-v1',input_summary=terms().model_dump(mode='json'),output_summary=previous,success=True));db.commit()
 new=service.save(db,u,terms(),NOW)
 assert new['plan']['version']=='fleet-week-plan-v2'
 assert service.saved(db,u,'prior-snapshot')['plan']==previous
 assert db.query(ToolCallLog).count()==2

def test_view_only_exception_is_only_the_pure_preview(db_session):
 from starlette.requests import Request
 from app.services.auth import create_access_token,get_current_user
 from app.config import get_settings
 u=fixture(db_session);u.access_mode='read_only';u.auth_provider='google';db_session.commit()
 token=create_access_token(dict(sub=u.id,role=u.role,auth_provider='google'))
 prefix=get_settings().api_prefix
 def request(path,method='POST'):return Request(dict(type='http',method=method,path=prefix+path,headers=[]))
 assert get_current_user(token=token,db=db_session,request=request('/fleet/planning/week/preview')).id==u.id
 for path in ['/fleet/planning/week/saved','/fleet/planning/week/preview/','/fleet/summary']:
  with pytest.raises(HTTPException) as e:get_current_user(token=token,db=db_session,request=request(path))
  assert e.value.status_code==403
