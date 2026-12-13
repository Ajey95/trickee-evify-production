from copy import deepcopy
from datetime import date
import pytest
from app.models import User
from app.services.provider_signal_quality import projection,summary,odometer_coverage
from app.services.fleet_dataset import dataset_view
from test_fleet_dataset import fixture

DAY='2026-12-06'


def sample(value,**extra):
    return dict(value=value,raw_value=value,at=DAY+'T18:20:01Z',packet_at=DAY+'T18:20:02Z',reason=None,source_field='battery_temperature',source_clock='measurement_time',unit_confidence='assumed',**extra)


def source(values):
    return dict(evidence_cutoff=DAY+'T18:30:00Z',days={DAY:dict(sample_count=14,latest_samples=values,
        fields={key:dict(eligible=10,observed=10,min=-2,max=30) for key in values})})


def test_real_values_per_field_times_known_zero_and_input_immutability():
    meta=source({'temp_max':sample(24.8),'soc':sample(0),'battery_voltage':sample(82.2),'current':sample(-1.7),'soh':sample(98)})
    before=deepcopy(meta);q=projection(meta,DAY,DAY);assert meta==before
    assert q['signals']['temp_max']['value']==24.8 and q['signals']['soc']['value']==0
    assert q['signals']['battery_voltage']['value']==82.2 and q['signals']['current']['value']==-1.7
    assert q['signals']['soh']['value']==98 and q['signals']['speed']['value'] is None
    assert q['signals']['temp_max']['observed_at']==DAY+'T18:20:01Z' and q['latest_packet_at']==DAY+'T18:20:02+00:00'
    assert q['signals']['temp_max']['unit_confidence']=='assumed' and q['signals']['temp_max']['qualified_values']==10


@pytest.mark.parametrize('reason',['stale_measurement_clock','future_measurement_clock','same_time_signal_conflict','missing_or_invalid_signal','unresolved_unit_or_decoding'])
def test_latest_rejected_entry_does_not_become_a_default_or_an_earlier_good_reading(reason):
    older=sample(28);older['at']='2026-12-05T18:20:01Z';older['packet_at']='2026-12-05T18:20:02Z'
    bad=sample(31);bad['reason']=reason
    meta=source({'temp_max':bad});meta['days']['2026-12-05']=dict(sample_count=5,latest_samples={'temp_max':older},fields={})
    q=projection(meta,'2026-12-05',DAY)['signals']['temp_max']
    assert q['value'] is None and q['raw_value']==31 and q['status']=='needs_verification' and q['source_reason']==reason


def test_invalid_times_ranges_missing_values_and_zero_temperature():
    for value in [None,True,float('nan')]:
        assert projection(source({'temp_max':sample(value)}),DAY,DAY)['signals']['temp_max']['value'] is None
    assert projection(source({'temp_max':sample(0)}),DAY,DAY)['signals']['temp_max']['value']==0
    for value in [-1,101]:
        assert projection(source({'soc':sample(value)}),DAY,DAY)['signals']['soc']['value'] is None
    for stamp in ['2026-12-06T18:30:00Z','2026-12-06T18:20:00','invalid']:
        item=sample(29);item['at']=stamp
        assert projection(source({'temp_max':item}),DAY,DAY)['signals']['temp_max']['value'] is None
    missing=projection(None,DAY,DAY);assert missing['source_samples'] is None and missing['signals']['temp_max']['qualified_values'] is None
    assert projection(source({'temp_max':sample(24.8)}),'2026-12-07','2026-12-07')['signals']['temp_max']['value'] is None


def test_summary_counts_qualified_signals_and_preserves_unknown_sample_totals():
    known=projection(source({'temp_max':sample(24.8),'soc':sample(0),'battery_voltage':sample(0)}),DAY,DAY,position={'latitude':28.32})
    result=summary([dict(source_signals=known),dict(source_signals=projection(None,DAY,DAY))])
    assert result['vehicles']==2 and result['gps']==1 and result['soc']==1 and result['battery']==1
    assert result['low_soc']==1 and result['temperature']==1
    assert result['source_samples'] is None and result['known_source_samples']==14 and result['unknown_sample_vehicles']==1


def test_shared_dataset_optional_enrichment_preserves_financial_rows_and_scope(db_session):
    fixture(db_session);actor=User(id='u',role='fleet_operator',fleet_id='mine');day=date(2026,12,6)
    before=dataset_view(db_session,actor,day,day);after=dataset_view(db_session,actor,day,day,include_signals=True)
    assert after.pop('signal_quality_summary')['vehicles']==1
    for row in after['vehicles']:
        quality=row.pop('source_signals');assert quality['status']=='needs_verification' and all(s['value'] is None for s in quality['signals'].values())
    assert after==before and 'provider1' not in str(after)


def test_odometer_coverage_separates_recorded_values_flagged_counters_gaps_and_distance():
    index={'2026-12-01':dict(present=100,total=100,state='observed',min=1,max=500),
        '2026-12-02':dict(present=10,total=10,state='observed',min=100,max=110),
        '2026-12-03':dict(present=5,total=10,state='observed',min=110,max=120),
        '2026-12-05':dict(present=0,total=10,state='empty',min=None,max=None),
        DAY:dict(present=8,total=8,state='suspect',min=0,max=0)}
    meta=source({});meta['days'][DAY]['issues']=[dict(rule='odometer_stuck_during_movement',message='Counter unchanged during movement.')]
    before=deepcopy((meta,index));c=odometer_coverage(meta,'2026-12-02',DAY,index)
    assert (meta,index)==before and c['selected_days']==5 and c['days_with_readings']==3 and c['day_coverage_pct']==60
    assert c['present_samples']==23 and c['indexed_samples']==38 and c['reading_coverage_pct']==60.53
    assert c['flagged_days']==1 and c['status']=='review' and c['counter_min']==0 and c['counter_max']==120
    assert c['issues']==['Counter unchanged during movement.'] and 'GPS-derived distance is not odometer evidence' in c['note']


def test_odometer_unknown_empty_and_invalid_denominators_are_distinct():
    assert odometer_coverage(source({}),DAY,DAY,None)['day_coverage_pct'] is None
    empty=odometer_coverage(source({}),DAY,DAY,{})
    assert empty['day_coverage_pct']==0 and empty['reading_coverage_pct'] is None and empty['status']=='missing'
    bad=odometer_coverage(source({}),DAY,DAY,{DAY:dict(present=11,total=10,state='observed')})
    assert bad['day_coverage_pct'] is None and bad['reading_coverage_pct'] is None and bad['unknown_index_days']==1
    assert odometer_coverage(source({}),DAY,DAY,{DAY:None})['day_coverage_pct'] is None
    assert odometer_coverage(source({}),DAY,DAY,[])['status']=='needs_verification'


def test_odometer_fleet_counts_do_not_count_gps_distance_as_counter_evidence():
    with_counter=projection(source({}),DAY,DAY,odometer_index={DAY:dict(present=10,total=10,state='suspect',min=0,max=0)})
    gps_only=projection(source({}),DAY,DAY,position={'latitude':28.32,'longitude':77.32},odometer_index={})
    result=summary([dict(source_signals=with_counter),dict(source_signals=gps_only)])
    assert result['odometer']==1 and result['gps']==1 and result['odometer_review']==1 and result['odometer_day_coverage_pct']==50


def test_flagged_counter_needs_review_even_when_the_other_signals_are_present():
    values={key:sample(value) for key,value in dict(soc=50,temp_max=25,battery_voltage=72,current=5,soh=95,speed=20).items()}
    quality=projection(source(values),DAY,DAY,position={'latitude':28.32,'longitude':77.32},odometer_index={DAY:dict(present=8,total=8,state='suspect',min=0,max=0)})
    assert summary([dict(source_signals=quality)])['needs_review']==1
