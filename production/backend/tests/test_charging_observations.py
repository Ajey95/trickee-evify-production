import copy
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace

import pytest

from app.services.charging_observations import derive_vehicle
from app.services.charging_activity import charging_projection, recorded_for_asset

BASE = datetime(2026, 12, 1, tzinfo=timezone.utc)
CUTOFF = '2026-12-07T00:00:00+00:00'


def row(seconds, value='Charging', **changes):
    at = BASE + timedelta(seconds=seconds)
    return dict(recorded_at=at, event_utc_time=at, vehicle_status=value, **changes)


def derive(rows):
    return derive_vehicle('montra', 'vehicle', rows, 'source-hash', CUTOFF)


def scoped(source, start='2026-12-01', end='2026-12-02'):
    return dict(vehicle_id='v', source_vehicle='vehicle', oem=source['oem'],
                recorded_charging=source, days=[dict(date=start, charges=[dict(reference='plan', time='14:00', duration_minutes=25, cost='150', kwh='3')])])


def test_duplicates_out_of_order_and_status_changes_are_not_row_sessions():
    rows = [row(-60, 'Idle', source_row=0), row(0, source_row=1), row(60, source_row=2),
            row(60, source_row=3), row(120, source_row=4), row(180, 'Stop', source_row=5)]
    before = copy.deepcopy(rows)
    result = derive(rows)
    assert rows == before
    assert len(result['periods']) == 1
    period = result['periods'][0]
    assert period['sample_count'] == 3 and period['raw_sample_count'] == 4
    assert period['observed_span_seconds'] == 120 and period['boundary_status'] == 'status_changes_bracketed'
    assert period['session_boundaries_confirmed'] is False
    assert result['quality']['duplicate_rows'] == 1
    reordered = derive([rows[i] for i in [5, 2, 0, 4, 3, 1]])
    assert reordered['periods'] == result['periods']
    assert reordered['quality']['out_of_order_rows'] > 0


def test_gap_threshold_is_based_on_full_vehicle_cadence_and_excessive_gaps_split():
    rows = [row(n, 'Idle') for n in range(-600, 0, 60)]
    rows += [row(0), row(60), row(240), row(421)]
    result = derive(rows)
    assert result['median_cadence_seconds'] == 60 and result['max_gap_seconds'] == 180
    assert [p['sample_count'] for p in result['periods']] == [3, 1]
    assert result['periods'][0]['end_boundary']['reason'] == 'excessive_gap'
    assert result['periods'][1]['observed_span_seconds'] == 0


def test_unknown_and_conflicting_statuses_break_periods_without_majority_vote():
    result = derive([row(0), row(60), row(60, 'Idle'), row(120), row(180, '-'), row(240)])
    assert [p['sample_count'] for p in result['periods']] == [1, 1, 1]
    assert result['quality']['conflicting_instants'] == 1
    assert all(p['session_boundaries_confirmed'] is False for p in result['periods'])


def test_invalid_missing_stale_future_and_unplaced_clocks_cannot_extend_charging():
    rows = [row(n, 'Idle') for n in range(-600, 0, 60)] + [row(0)]
    rows += [dict(recorded_at=BASE + timedelta(seconds=60), event_utc_time=None, vehicle_status='Charging'), row(120)]
    rows += [dict(recorded_at=None, event_utc_time=None, vehicle_status='Charging'), row(180)]
    rows += [dict(recorded_at=BASE + timedelta(seconds=240), event_utc_time=BASE + timedelta(seconds=800), vehicle_status='Charging')]
    rows += [dict(recorded_at=BASE + timedelta(seconds=300), event_utc_time=BASE, vehicle_status='Charging'), row(360)]
    result = derive(rows)
    assert all(p['sample_count'] == 1 for p in result['periods'])
    assert result['quality']['invalid_clock_rows'] == 2
    assert result['quality']['future_clock_rows'] == 1 and result['quality']['stale_clock_rows'] == 1
    assert result['quality']['unplaced_clock_gaps'] == 1


def test_midnight_is_kolkata_and_date_filters_do_not_restart_or_double_count_periods():
    at = datetime(2026, 12, 1, 18, 29, tzinfo=timezone.utc)
    rows = [dict(recorded_at=at + timedelta(minutes=i), event_utc_time=at + timedelta(minutes=i), vehicle_status='Charging') for i in range(3)]
    source = derive(rows)
    assert source['periods'][0]['count_date'] == '2026-12-01'
    vehicle = scoped(source)
    whole = charging_projection([vehicle], '2026-12-01', '2026-12-02')
    first = charging_projection([vehicle], '2026-12-01', '2026-12-01')
    second = charging_projection([vehicle], '2026-12-02', '2026-12-02')
    assert whole['totals']['recorded_periods'] == first['totals']['recorded_periods'] == 1
    assert second['totals']['recorded_periods'] == 0
    assert second['series'][0]['charging_observations'] == 2
    assert len(second['recorded_periods']) == 1 and not second['recorded_periods'][0]['counted_in_range']
    assert second['series'][0]['continuing_ids'] == [source['periods'][0]['id']]


def test_piaggio_false_is_no_charging_observed_but_missing_dates_are_unavailable():
    rows = [dict(recorded_at=BASE + timedelta(minutes=i), can_timestamp=BASE + timedelta(minutes=i), battery_charging=False) for i in range(3)]
    source = derive_vehicle('piaggio', 'vehicle', rows, 'hash', CUTOFF)
    result = charging_projection([scoped(source)], '2026-12-01', '2026-12-02')
    assert result['totals']['recorded_periods'] == 0
    assert result['vehicles'][0]['status'] == 'no_charging_observed'
    assert result['series'][0]['recorded_periods'] == 0
    assert result['series'][1]['recorded_periods'] is None
    assert result['totals']['estimated_sessions'] == 1


@pytest.mark.parametrize('oem,field,value', [('jsa', 'battery_state', 1), ('bajaj', 'ESS_BMS_iOvercharge_St_B_signal', 1), ('euler', 'vehicle_mode', 1)])
def test_undocumented_codes_and_protection_flags_are_never_mapped_as_charging(oem, field, value):
    source = derive_vehicle(oem, 'vehicle', [{'recorded_at': BASE, field: value}], 'hash', CUTOFF)
    result = charging_projection([scoped(source)], '2026-12-01', '2026-12-01')
    assert result['totals']['recorded_periods'] is None
    assert result['series'][0]['recorded_periods'] is None and source['periods'] == []
    assert result['totals']['estimated_sessions'] == 1


def test_cutoff_is_evidence_time_and_a_single_reading_has_no_invented_duration():
    source = derive_vehicle('montra', 'vehicle', [row(0), row(60)], 'hash', BASE.isoformat())
    assert source['quality']['after_cutoff_rows'] == 1
    assert source['periods'][0]['sample_count'] == 1 and source['periods'][0]['observed_span_seconds'] == 0
    assert source['periods'][0]['end_boundary']['status'] == 'incomplete'


def test_recorded_rows_do_not_acquire_cash_energy_charger_or_compliance_claims():
    vehicle = scoped(derive([row(0), row(60)]))
    before = copy.deepcopy(vehicle)
    result = charging_projection([vehicle], '2026-12-01', '2026-12-01')
    assert vehicle == before
    recorded = result['recorded_periods'][0]
    for forbidden in ['cost', 'payment', 'energy_kwh', 'kwh_delivered', 'charger_type', 'recommendation_followed']:
        assert forbidden not in recorded
    assert result['totals']['recorded_periods'] == 1 and result['totals']['estimated_sessions'] == 1
    assert 'actual_total' not in result['totals'] and not result['decision_authorized']


def test_source_fingerprint_and_dataset_binding_isolate_identical_codes(monkeypatch):
    from app.services import charging_activity as service
    source = derive([row(0), row(60)])
    data = dict(source_fingerprint='expected', projection_fingerprint='projection', dataset_version='dataset', vehicles={'vehicle': source})
    monkeypatch.setattr(service, 'catalogue', lambda: data)
    mapping = dict(dealer_profile={'work_alignment': {'activity_source_fingerprint': 'expected'}},
                   oem_history={'dataset_version': 'dataset'}, oem_profile={'oem': 'montra'})
    asset = SimpleNamespace(external_asset_id='vehicle', mapping=mapping)
    assert recorded_for_asset(asset, BASE.date(), BASE.date())['supported']
    for key in ['activity_source_fingerprint']:
        changed = copy.deepcopy(mapping); changed['dealer_profile']['work_alignment'][key] = 'other-source'
        assert not recorded_for_asset(SimpleNamespace(external_asset_id='vehicle', mapping=changed), BASE.date(), BASE.date())['supported']
    assert not recorded_for_asset(SimpleNamespace(external_asset_id='vehicle', mapping={}), BASE.date(), BASE.date())['supported']


def test_supplied_catalogue_counts_and_financial_modelled_sessions_are_independent():
    from app.services.charging_activity import catalogue
    data = catalogue()
    assert data and len(data['vehicles']) == 20
    for oem, positive in [('montra', 11494), ('mahindra', 78597)]:
        source = [v for v in data['vehicles'].values() if v['oem'] == oem]
        assert sum(v['quality'].get('raw_charging_rows', 0) for v in source) == positive
        assert sum(len(v['periods']) for v in source) < positive
    assert all(not v['periods'] for v in data['vehicles'].values() if v['oem'] == 'piaggio')


def test_unreadable_or_changed_catalogue_stays_unavailable_without_losing_estimates(tmp_path,monkeypatch):
    from app.services import charging_activity as service
    target=tmp_path/'catalogue.json'
    monkeypatch.setattr(service,'CATALOGUE',target)
    try:
        for content in ['[]','{broken',json.dumps({'version':service.VERSION,'vehicles':{},'projection_fingerprint':'wrong'})]:
            target.write_text(content);service.catalogue.cache_clear()
            assert service.catalogue() is None
        source=recorded_for_asset(SimpleNamespace(mapping={},external_asset_id='v'),BASE.date(),BASE.date())
        result=charging_projection([scoped(dict(source,oem='montra'))],'2026-12-01','2026-12-01')
        assert result['totals']['recorded_periods'] is None
        assert result['totals']['estimated_sessions']==1
    finally:
        service.catalogue.cache_clear()


def test_duplicate_estimated_references_remain_separate_and_bad_times_are_unknown():
    vehicle=scoped(derive([row(0)]))
    vehicle['days'][0]['charges']=[dict(reference='same',time='bad',duration_minutes=-1)]*2
    result=charging_projection([vehicle],'2026-12-01','2026-12-01')
    assert result['totals']['estimated_sessions']==2
    assert len({r['id'] for r in result['estimated_sessions']})==2
    assert all(r['estimated_start'] is None and r['estimated_duration_minutes'] is None for r in result['estimated_sessions'])
