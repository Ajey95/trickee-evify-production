"""Regression cases authored while the user-requested test pause is active."""
from decimal import Decimal
import pytest
from pydantic import ValidationError
from app.services.driving_score import driving_score
from app.services.finance_insurance_estimate import InsuranceTerms, quote


def score(braking=1, acceleration=1, seconds=3600, qualified=True):
    return driving_score(braking,acceleration,seconds,10,qualified=qualified,provenance='declared_scenario')


def terms(**changes):
    values=dict(insured_value='100000',own_damage_rate='3',third_party='5000',
                personal_accident='1000',add_ons='500',effective_on='2026-12-10')
    values.update(changes)
    return InsuranceTerms(**values)


def test_score_normalises_for_exposure_has_explainable_penalties_and_bounds():
    result=score()
    assert result['value']==80 and result['style']=='Smooth'
    assert [c['penalty'] for c in result['components']]==['12.00','8.00']
    assert score(2,2,7200)['value']==result['value']
    assert score(2,1)['style']=='Normal'
    assert score(4,2)['style']=='Harsh'
    assert score(10000,10000)['value']==0


@pytest.mark.parametrize('changes',[dict(qualified=False),dict(seconds=3599),dict(braking=-1),dict(seconds=float('nan'))])
def test_missing_or_invalid_exposure_never_gets_a_fabricated_score(changes):
    assert score(**changes)['value'] is None


def test_driving_discount_only_changes_own_damage_and_corresponding_tax():
    result=quote(terms(),score(),qualifying_trips=10,distinct_days=3)
    assert result['score_discount_pct']==10
    assert result['base_own_damage']=='3000.00'
    assert result['driving_reduction']=='300.00'
    assert result['terms']['third_party']=='5000'
    assert result['annual_premium']=='10856.00'
    assert result['annual_saving']=='354.00'
    assert Decimal(result['subtotal'])+Decimal(result['tax'])==Decimal(result['annual_premium'])
    assert result['programme']['status']=='Eligible for review'


def test_no_claim_discount_and_driving_discount_are_sequential_not_double_counted():
    result=quote(terms(no_claim_discount='20'),score(),qualifying_trips=10,distinct_days=3)
    assert result['no_claim_reduction']=='600.00'
    assert result['driving_reduction']=='240.00'
    assert result['annual_premium']=='10218.80'


@pytest.mark.parametrize('trips,days,driving',[(9,3,score()),(10,2,score()),(10,3,score(4,2)),(10,3,score(qualified=False))])
def test_discount_requires_score_and_programme_evidence(trips,days,driving):
    result=quote(terms(),driving,qualifying_trips=trips,distinct_days=days)
    assert result['score_discount_pct']==0
    assert result['annual_premium']==result['baseline_annual']
    assert result['programme']['status']=='Not yet eligible'


def test_policy_dates_and_untrusted_fields_are_validated():
    assert quote(terms(effective_on='2024-02-29'),score(),qualifying_trips=10,distinct_days=3)['renewal_on']=='2025-02-28'
    for changes in [dict(effective_on='9999-01-01'),dict(insured_value='0'),dict(tax_rate='NaN'),dict(driving_score=100)]:
        with pytest.raises(ValidationError):terms(**changes)


@pytest.mark.parametrize('pending,tracked,good',[(1,True,10),(0,False,10),(0,True,7)])
def test_programme_score_does_not_ignore_pending_history_or_coverage(pending,tracked,good):
    from datetime import date,datetime
    from app.services.programme_views import monthly_result
    _,safety=monthly_result(month=date(2026,12,1),at=datetime(2026,12,10),eligible=10,missing=0,
        km=Decimal(100),fuel=Decimal(0),grid=Decimal(0),avoided=Decimal(0),good=good,
        moving=3600,braking=1,accel=1,evidence_digest='example',pending=pending,source_through=None,tracked=tracked)
    assert safety['driving_score']['value'] is None
