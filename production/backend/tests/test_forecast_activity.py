from copy import deepcopy
from datetime import datetime,timezone
from decimal import Decimal as D
from app.services.day_soc_forecast import forecast_from_context
from test_day_soc_forecast import terms
from test_fleet_week_plan import source

NOW=datetime(2026,12,15,2,tzinfo=timezone.utc)


def test_coloured_activity_boundaries_cover_exactly_24_hours_and_reconcile_energy():
 c=source()
 for day in c['history']:day['km']='45'
 before=deepcopy(c)
 result=forecast_from_context(c,terms(opening_soc=80,compare_archetypes=True),NOW)
 assert c==before
 assert sum(result['activity_totals'].values())==1440
 assert set(a['category'] for a in result['activities'])>={'driving','waiting','parking','charging'}
 assert all(a['start_soc']>=a['end_soc'] for a in result['activities'] if a['category'] in ('driving','waiting','parking'))
 assert all(a['end_soc']>a['start_soc'] for a in result['activities'] if a['category']=='charging')
 stock=D('8.4')*D('.8')+D(result['energy_totals']['added_kwh'])-D(result['energy_totals']['used_kwh'])
 assert abs(stock/D('8.4')*100-D(str(result['closing_soc'])))<D('.011')
 assert result['work_end']['has_driving'] and result['next_charge']['kind']=='charging'
 assert result['work_end']['soc'] in [p['soc'] for p in result['points']]
 assert result['trip_outlook'] and result['trip_outlook'][0]['evidence_status']=='estimated'
 from app.services.soc_energy_planning import calculate_plan
 for point in result['points']:
  expected=calculate_plan(dict(c['inventory'],baseline_soc=str(point['soc']),baseline_at=NOW.isoformat()),{},0,15,NOW)
  assert point['range_km']==float(expected['range_km'])
 for trip,activity in zip(result['trip_outlook'],[a for a in result['activities'] if a['kind']=='driving']):
  assert trip['arrival_soc']==activity['end_soc'] and trip['remaining_range_km']==activity['range_after_km']


def test_comparisons_share_activity_windows_and_change_only_net_driving_consumption():
 c=source()
 for day in c['history']:day['km']='45'
 result=forecast_from_context(c,terms(opening_soc=80,compare_archetypes=True),NOW)
 scenarios=result['comparisons'];assert [c['style'] for c in scenarios]==['smooth','mixed','harsh']
 reference=[(a['kind'],a['start'],a['end']) for a in result['activities']]
 for comparison in scenarios:
  assert [(a['kind'],a['start'],a['end']) for a in comparison['activities']]==reference
  assert comparison['points'][0]['soc']==80 and all(0<=p['soc']<=100 for p in comparison['points'])
  assert [p['time'] for p in comparison['points']]==[p['time'] for p in result['points']]
  balance=D('8.4')*D('.8')+sum((D(a['added_kwh'])-D(a['used_kwh']) for a in comparison['activities']),D(0))
  assert abs(balance/D('8.4')*100-D(str(comparison['closing_soc'])))<D('.011')
 for samples in zip(*(s['points'] for s in scenarios)):
  assert samples[0]['soc']>=samples[1]['soc']>=samples[2]['soc']
 assert scenarios[0]['closing_soc']>scenarios[2]['closing_soc']
 ordinary=forecast_from_context(c,terms(opening_soc=80),NOW)
 assert 'comparisons' not in ordinary


def test_zero_work_and_disabled_charging_never_get_decorative_rises():
 c=source()
 for day in c['history']:day['km']='0'
 result=forecast_from_context(c,terms(opening_soc=80,compare_archetypes=True),NOW)
 assert not result['work_end']['has_driving'] and result['next_charge'] is None
 for s in [result]+result['comparisons']:
  assert all(b['soc']<=a['soc'] for a,b in zip(s['points'],s['points'][1:]))
 for day in c['history']:day['km']='80'
 no_charge=forecast_from_context(c,terms(opening_soc=15,charging_enabled=False,compare_archetypes=True),NOW)
 assert not any(a['kind']=='charging' for a in no_charge['activities'])
 assert all(s['needs_additional_charging'] for s in no_charge['comparisons'])
