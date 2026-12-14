from copy import deepcopy
from datetime import date,datetime,timedelta,timezone
from app.services.soc_history import history_for_day

DAY=date(2026,12,6)
START=datetime(2026,12,6,5,tzinfo=timezone.utc)
def sample(minutes,value,**evidence):
 at=(START+timedelta(minutes=minutes)).isoformat()
 return dict(time=at,value=value,evidence=dict(at=at,source_field='soc',source_clock='measurement_at',**evidence))
def context(points,periods=()):return dict(points=points,source=dict(evidence_cutoff='2026-12-06T18:30:00Z',continuity_seconds=600),charging=dict(supported=True,periods=list(periods)))

def test_original_soc_is_unchanged_and_sustained_rise_is_inferred_not_recorded():
 c=context([sample(0,40),sample(3,41),sample(6,43),sample(9,42)])
 before=deepcopy(c);r=history_for_day(DAY,c)
 assert c==before and [p['soc'] for p in r['points']]==[40,41,43,42]
 assert len(r['inferred_charging'])==1 and not r['recorded_charging']
 assert r['inferred_charging'][0]['sample_count']==3
 assert r['points'][0]['charging']=='inferred' and r['points'][-1]['charging'] is None

def test_oem_periods_have_priority_and_do_not_become_duplicate_inferences():
 c=context([sample(0,40),sample(3,41),sample(6,43)],
  [dict(id='oem-1',first_observation=START.isoformat(),last_observation=(START+timedelta(minutes=6)).isoformat(),source_field='state',source_values=['CHARGING'],sample_count=20)])
 r=history_for_day(DAY,c)
 assert len(r['recorded_charging'])==1 and not r['inferred_charging']
 assert all(p['charging']=='recorded' for p in r['points'])

def test_gaps_are_dashed_connections_not_readings_or_charging_evidence():
 r=history_for_day(DAY,context([sample(0,20),sample(60,60),sample(120,90)]))
 assert len(r['connections'])==2 and not r['inferred_charging']
 assert len(r['points'])==3 and len(r['curve'])==5
 assert r['curve'][1]['recorded_line'] is None and r['curve'][1]['connection_line']==40
 assert r['curve'][1]['evidence_status']=='interpolated'

def test_duplicates_conflicts_invalid_clocks_and_zero_are_not_invented_or_smoothed():
 rows=[sample(0,0),sample(0,0),sample(3,10),sample(3,11),sample(6,20),sample(9,21),sample(12,22),sample(15,80,reason='stale_measurement_clock')]
 r=history_for_day(DAY,context(list(reversed(rows))))
 assert [p['soc'] for p in r['points']]==[0,20,21,22]
 assert r['excluded']['duplicate_samples']==1 and r['excluded']['conflicting_or_invalid_instant']==2
 assert len(r['connections'])==1
 assert len(r['inferred_charging'])==1 and r['inferred_charging'][0]['first_observation']==sample(6,20)['time']

def test_single_reset_jump_is_not_labelled_charging_and_missing_soc_is_not_zero():
 r=history_for_day(DAY,context([sample(0,20),sample(1,80),sample(2,80)]))
 assert not r['inferred_charging'] and r['connections'][0]['reason']=='SOC transition needs verification'
 assert not history_for_day(DAY,context([sample(0,20),sample(1,24),sample(2,24)]))['inferred_charging']
 empty=history_for_day(DAY,context([sample(0,None)]))
 assert empty['status']=='no_readings' and not empty['curve']

def test_ist_dates_cutoff_and_incomplete_physical_boundaries_are_preserved():
 c=context([dict(time='2026-12-05T18:30:00Z',value=0),dict(time='2026-12-06T18:29:59Z',value=10),dict(time='2026-12-06T18:30:00Z',value=50)])
 r=history_for_day(DAY,c)
 assert [p['soc'] for p in r['points']]==[0,10]
 assert r['end_time']-r['start_time']==86400000
 assert not r['inferred_charging']


def test_stale_and_future_measurement_clocks_do_not_become_recorded_points():
 r=history_for_day(DAY,context([sample(0,20,packet_at=(START+timedelta(minutes=20)).isoformat()),sample(3,21,packet_at=START.isoformat()),sample(6,0,packet_at=(START+timedelta(minutes=6)).isoformat())]))
 assert [p['soc'] for p in r['points']]==[0]
 assert r['excluded']['stale_measurement_clock']==1 and r['excluded']['future_measurement_clock']==1


def test_legacy_inventory_points_are_not_substituted_for_missing_bound_source_history():
 source=context([sample(0,30),sample(3,32),sample(6,34)])
 source['history_points']=[]
 result=history_for_day(DAY,source)
 assert result['status']=='no_readings' and result['points']==[] and result['curve']==[]
 assert not result['inferred_charging']
