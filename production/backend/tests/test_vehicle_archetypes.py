from copy import deepcopy
from collections import Counter
from app.services.vehicle_archetypes import resolve,DATASET_STYLES,VERSION
from app.services.journey_forecast import prepare
from app.services.driving_score import driving_score
from test_fleet_week_plan import source


def test_all_twenty_retained_profiles_match_every_forecast_without_hash_reassignment():
 assert len(DATASET_STYLES)==20 and Counter(DATASET_STYLES.values())==dict(smooth=3,mixed=16,harsh=1)
 for code,expected in DATASET_STYLES.items():
  c=source();c['vehicle']['code']=code
  a=resolve({},code);b=prepare(c,{},code)['behaviour']
  assert a['style']==b['style']==expected and a['version']==b['version']==VERSION
  assert a['evidence']==b['evidence']=='estimated'
  assert a==resolve({},code)


def test_retained_exposure_precedes_seed_and_scores_are_not_recomputed_differently():
 exposure=dict(braking_events=2,acceleration_events=2,moving_seconds=36000,eligible_trips=10)
 profile=dict(work_alignment=dict(exposure=exposure),scenario=dict(insurance=dict(braking_events=100,acceleration_events=100,moving_seconds=3600,eligible_trips=1)))
 original=deepcopy(profile)
 score=driving_score(2,2,36000,10,qualified=True,provenance='declared_scenario')
 a=resolve(profile,'ckiv000001968');b=resolve(profile,'ckiv000001968',score)
 assert a==b and a['style']=='smooth' and profile==original
 assert score['style']=='Smooth' and score['value']>80


def test_normal_alias_and_missing_exposures_do_not_fabricate_driver_scores():
 profile=dict(scenario=dict(insurance=dict(braking_events=15,acceleration_events=15,moving_seconds=36000,eligible_trips=10)))
 a=resolve(profile,'unknown')
 assert a['style']=='mixed' and a['display_name']=='Mixed' and a['evidence']=='estimated'
 for bad in (None,'bad',float('nan')):
  result=resolve(dict(scenario=dict(insurance=dict(eligible_trips=bad))),'ckiv000002198')
  assert result['style']=='smooth' and result['evidence']=='estimated'
