"""Authored regressions; deliberately not executed during the user's test pause."""
from datetime import date,timedelta
from decimal import Decimal
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app.services.finance_forecast import EmiForecastTerms,RenewalForecastTerms,emi_outlook,renewal_outlook
from app.services.finance_insurance_estimate import InsuranceTerms,quote
from app.services.driving_score import driving_score

TODAY=date(2026,12,11)


def workdays(count=10):
    return [dict(date=str(TODAY-timedelta(days=i+1)),summary=dict(payout='1000',charging_cash='100',other_cost='100',km='50',trip_count=5)) for i in range(count)]


def bill(ref,due,amount='1000',paid='0',verification='reconciled'):
    return dict(instalment_ref=ref,due_date=due,scheduled_amount=amount,confirmed_paid=paid,verification=verification)


def account(*payments):
    return dict(currency='INR',source_ref='Declared example',source_as_of='2026-12-10',payments=list(payments))


def terms(**changes):
    return EmiForecastTerms(**(dict(reserved_funds='100',allocation_pct='50',settlement_delay_days=2,work_weekdays=list(range(7)),other_commitments='50')|changes))


def test_due_day_receipts_are_excluded_and_prior_emi_is_reserved_once():
    result=emi_outlook(account(bill('old','2026-12-09','100'),bill('next','2026-12-14')),workdays(),TODAY,terms(),detailed=True)
    assert result['planned_workdays']==3 and result['settling_workdays']==1
    assert result['projected_allocation']=='400.00'
    assert result['funds_base']=='350.00' and result['gap']=='650.00'
    assert result['rows'][-1]['base']=='350.00'
    assert result['daily_net']=='800.00'


def test_negative_funding_position_includes_earlier_deficit_in_gap():
    result=emi_outlook(account(bill('old','2026-12-09','10000'),bill('next','2026-12-12')),workdays(),TODAY,terms(reserved_funds='0'))
    assert result['funds_base']=='-10050.00' and result['gap']=='11050.00'
    assert result['extra_trips'] is None


@pytest.mark.parametrize('changes',[dict(reserved_funds=None),dict(daily_capacity_km='40')])
def test_missing_reserve_or_excess_work_capacity_withholds_funding_classification(changes):
    result=emi_outlook(account(bill('next','2027-01-05')),workdays(),TODAY,terms(**changes))
    assert result['state']=='needs_data' and result['extra_trips'] is None


def test_unreconciled_paid_amount_is_not_spendable_and_foreign_debt_is_not_zero():
    result=emi_outlook(account(bill('old','2026-12-09','500','400','pending'),bill('next','2027-01-05')),workdays(),TODAY,terms(),foreign_obligations=[bill('usd','2026-12-20')])
    assert result['state']=='needs_data' and result['earlier_instalments']=='500.00'
    assert any('Other-currency' in reason for reason in result['reasons'])


def test_missing_recent_work_and_unrecorded_target_never_get_a_fabricated_forecast():
    a=account(bill('next','2027-01-05'))
    assert emi_outlook(a,workdays(6),TODAY,terms())['state']=='needs_data'
    assert emi_outlook(a,[],TODAY,terms())['funds_base'] is None
    with pytest.raises(HTTPException):emi_outlook(a,workdays(),TODAY,terms(target_ref='another-account'))
    with pytest.raises(ValidationError):terms(allocation_pct='101')


def insurance():
    policy=InsuranceTerms(insured_value='100000',own_damage_rate='3',third_party='5000',personal_accident='1000',add_ons='500',effective_on='2026-12-10')
    score=driving_score(1,1,3600,10,qualified=True,provenance='declared_scenario')
    return quote(policy,score,qualifying_trips=10,distinct_days=3)


def test_current_pattern_keeps_score_tier_and_only_od_discount_changes_between_scenarios():
    result=renewal_outlook(insurance(),workdays(),TODAY,RenewalForecastTerms())
    steady,improved,worse=result['scenarios']
    assert steady['score']==80 and steady['discount_pct']==10
    assert improved['score']>80 and worse['score']<80 and worse['discount_pct']==5
    assert result['insured_value_at_renewal']=='90000.00'
    for item in result['scenarios']:
        c=item['calculation']
        assert c['terms']['third_party']=='5000' and c['terms']['no_claim_discount']=='0'
        assert Decimal(c['subtotal'])+Decimal(c['tax'])==Decimal(item['annual'])
    assert result['improvement_saving']=='0.00'  # Same tier: better score does not invent a saving.
    assert result['renewal_on']=='2027-12-10'


def test_renewal_requires_recent_earnings_and_qualified_exposure():
    assert renewal_outlook(insurance(),[],TODAY,RenewalForecastTerms())['state']=='needs_data'
    example=insurance();example['driving_score']['value']=None
    assert renewal_outlook(example,workdays(),TODAY,RenewalForecastTerms())['scenarios']==[]
