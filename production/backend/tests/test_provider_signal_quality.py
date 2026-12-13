from copy import deepcopy
from datetime import date
import pytest
from app.models import User
from app.services.provider_signal_quality import projection,summary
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
