from datetime import datetime, timezone
from decimal import Decimal
import pytest
from app.services.soc_energy_planning import calculate_plan

NOW=datetime(2026,12,11,10,tzinfo=timezone.utc)
CONTEXT=dict(capacity_kwh='8.4',wh_per_km='60',consumption_source='Estimated work ledger',consumption_start='2026-11-20',consumption_end='2026-12-05',baseline_soc=40,baseline_at='2026-12-10T18:29:00+00:00',baseline_source='seeded_inventory')
def evidence(lead=None,shadow=None,mode='archived_replay'):
 return dict(mode=mode,forecasts=[dict(forecast_id='same-snapshot',mode=mode,issued_at='2026-12-06T05:00:00+00:00',target_at='2026-12-06T05:05:00+00:00',lead=lead or dict(status='ok',predicted_soc=60,interval_low=58),shadow=shadow)],measurements=[dict(event_time='2026-12-06T04:59:00+00:00',available_at='2026-12-06T05:00:00+00:00',soc=61)])
def test_model_range_and_charging_are_same_source_and_replay_time():
 p=calculate_plan(CONTEXT,evidence(),70,15,NOW)
 assert p['source']=='soc_ensemble' and p['mode']=='archived_replay' and p['as_of']=='2026-12-06T05:05:00+00:00'
 assert p['planning_soc']=='58.00' and p['range_km']=='52.34'
 assert p['charge']['action']=='charge_before_trip' and Decimal(p['charge']['wall_kwh'])>0
 assert p['decision_authorized'] is False and p['charge']['command_sent'] is False
 assert Decimal(p['charge']['target_soc'])<=95

def test_guarded_is_explicit_compatible_fallback_not_averaged():
 p=calculate_plan(CONTEXT,evidence(dict(status='model_failure'),dict(status='ok',predicted_soc=55)),20,15,NOW)
 assert p['source']=='soc_guarded' and p['planning_soc']=='55.00' and p['fallback_used']

def test_invalid_models_use_only_measured_soc_available_by_target():
 e=evidence(dict(status='model_failure'));e['measurements'].append(dict(event_time='2026-12-06T05:04:00+00:00',available_at='2026-12-06T05:06:00+00:00',soc=99))
 p=calculate_plan(CONTEXT,e,10,15,NOW)
 assert p['source']=='measured_bms' and p['planning_soc']=='61.00'

def test_stale_live_forecast_cannot_become_current_model_guidance():
 p=calculate_plan(CONTEXT,evidence(mode='live'),20,15,NOW)
 assert p['source']=='seeded_inventory' and p['planning_soc']=='40.00' and p['mode']=='estimated_scenario'
 assert any('old' in x.lower() for x in p['reasons'])

def test_missing_and_zero_are_distinct_and_excess_route_is_not_promised():
 c={**CONTEXT,'baseline_soc':None};p=calculate_plan(c,{},10,15,NOW)
 assert p['status']=='unavailable' and p['range_km'] is None and p['planning_soc'] is None
 p=calculate_plan({**CONTEXT,'baseline_soc':0},{},200,15,NOW)
 assert p['planning_soc']=='0.00' and p['range_km']=='0.00' and p['charge']['action']=='split_trip'

def test_missing_consumption_or_future_baseline_never_produces_range():
 for c in [{**CONTEXT,'wh_per_km':None},{**CONTEXT,'baseline_at':'2026-12-12T00:00:00+00:00'}]:
  p=calculate_plan(c,{},10,15,NOW);assert p['status']=='unavailable' and p['range_km'] is None

def test_short_route_needs_no_charging_purchase_or_invented_cost():
 p=calculate_plan(CONTEXT,evidence(),5,15,NOW)
 assert p['charge']['action']=='enough_for_trip' and p['charge']['wall_kwh']=='0.00' and p['charge']['estimated_cost']=='0.00'


@pytest.mark.parametrize('broken',[[],{'forecasts':['invalid']},{'forecasts':[{'lead':[]}]}])
def test_malformed_model_evidence_gracefully_uses_explicit_inventory(broken):
 p=calculate_plan(CONTEXT,broken,10,15,NOW)
 assert p['source']=='seeded_inventory' and p['fallback_used']


def test_verified_live_five_minute_outlook_uses_target_time_without_claiming_measurement():
 e=evidence(mode='live');e['profile']={'live_verified':True};e['forecasts'][0].update(issued_at='2026-12-11T10:00:00+00:00',target_at='2026-12-11T10:05:00+00:00')
 p=calculate_plan(CONTEXT,e,10,15,NOW)
 assert p['source']=='soc_ensemble' and p['as_of']=='2026-12-11T10:05:00+00:00' and not p['decision_authorized']

def test_unverified_live_profile_and_future_issuance_are_not_used():
 e=evidence(mode='live');e['forecasts'][0].update(issued_at='2026-12-11T10:00:00+00:00',target_at='2026-12-11T10:05:00+00:00')
 assert calculate_plan(CONTEXT,e,10,15,NOW)['source']=='seeded_inventory'
 e['profile']={'live_verified':True};e['forecasts'][0].update(issued_at='2026-12-11T10:01:00+00:00',target_at='2026-12-11T10:06:00+00:00')
 assert calculate_plan(CONTEXT,e,10,15,NOW)['source']=='seeded_inventory'


def test_model_timeout_uses_explicit_stock_without_writing_records(db_session,monkeypatch):
 from app.models import Fleet,Vehicle
 from app.models.finance import FinancePartner,FinanceAsset,FinanceRideEarnings
 from app.services.finance_access import FinanceScope
 from app.services.soc_energy_planning import asset_plan
 from app.config import get_settings
 from datetime import datetime
 import httpx
 db_session.add_all([Fleet(id='fleet',name='Test',city='Kochi'),FinancePartner(id='dealer-finance-demo',name='Trickee Finance Demo')]);db_session.flush();db_session.add(Vehicle(id='vehicle',fleet_id='fleet',vehicle_code='Test'));db_session.flush();db_session.add(FinanceAsset(id='asset',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='test',operational_vehicle_id='vehicle',mapping={}));db_session.flush()
 db_session.add(FinanceRideEarnings(partner_id='dealer-finance-demo',asset_id='asset',source='dealer-demo-v1',ride_id='day',revision=1,payload_hash='hash',completed_at=datetime(2026,12,10,18,29),created_at=datetime(2026,12,10,18,30),currency='INR',gross=100,fees=10,payout=90,evidence_level='demo_scenario',source_reference='Synthetic test',raw_payload={'breakdown':{'date':'2026-12-10','totals':{'km':'20'},'battery_ledger':{'usable_kwh':'8.4','closing_kwh':'4','net_consumed_kwh':'1'},'charging':[]}}));db_session.commit()
 settings=get_settings();monkeypatch.setattr(settings,'soc5_enabled',True);monkeypatch.setattr(settings,'soc5_service_url','https://model.test');monkeypatch.setattr(settings,'soc5_internal_key','test-only')
 def timeout(*args,**kwargs):raise httpx.ReadTimeout('Test timeout')
 monkeypatch.setattr(httpx.Client,'get',timeout)
 p=asset_plan(db_session,FinanceScope('u','dealer-finance-demo'),'asset',10,15,now=NOW)
 assert p['source']=='seeded_inventory' and p['status']=='available' and not p['decision_authorized']
 assert not db_session.new and not db_session.dirty and db_session.query(FinanceRideEarnings).count()==1
 assert any('unavailable' in reason.lower() for reason in p['reasons'])


@pytest.mark.parametrize('start,expected,action', [
    ('15.62', '11.11', 'enough_for_trip'),
    ('17.57', '13.06', 'enough_for_trip'),
    ('14.51', '10.00', 'enough_for_trip'),
    ('14.50', '9.99', 'charge_before_trip'),
])
def test_no_wait_arrival_threshold(start, expected, action):
    context = dict(CONTEXT, capacity_kwh='11.5', wh_per_km='100', baseline_soc=start)
    plan = calculate_plan(context, {}, '4.51', 10, NOW)
    assert plan['arrival_soc'] == expected
    assert plan['charge']['action'] == action
    assert (Decimal(plan['charge']['wall_kwh']) > 0) == (action == 'charge_before_trip')
