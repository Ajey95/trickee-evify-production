"""Written while user-requested test execution is paused."""
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.services.finance_loan_estimate import LoanTerms, calculate, default_estimate


def terms(**changes):
    return LoanTerms(ex_showroom='100000.00', insurance='0', registration_other='0',
                     accessories='0', down_payment='0', **changes)


def test_known_reducing_balance_example_and_schedule_reconcile():
    result = calculate(terms(annual_rate='12', months=12))
    assert result['emi'] == '8884.88'
    rows = result['schedule']
    assert rows[0]['interest'] == '1000.00'
    assert rows[-1]['closing'] == '0.00'
    assert sum(Decimal(r['principal']) for r in rows) == Decimal(result['principal'])
    assert sum(Decimal(r['interest']) for r in rows) == Decimal(result['total_interest'])
    assert sum(Decimal(r['payment']) for r in rows) == Decimal(result['total_repaid'])


def test_zero_interest_and_final_paise_adjustment():
    result = calculate(terms(annual_rate='0', months=3))
    assert result['emi'] == '33333.33'
    assert result['schedule'][-1]['payment'] == '33333.34'
    assert result['total_interest'] == '0.00'
    assert result['total_repaid'] == '100000.00'


def test_upfront_fees_are_not_financed_or_counted_twice():
    result = calculate(terms(annual_rate='23', months=1, upfront_fees='2000', financed_fees='1000'))
    assert result['principal'] == '101000.00'
    assert result['schedule'][0]['interest'] == '1935.83'
    assert result['total_outlay'] == '104935.83'


@pytest.mark.parametrize('changes', [
    {'annual_rate': '-1'}, {'annual_rate': 'NaN'}, {'months': 0}, {'months': 85},
    {'months': 1.5}, {'financed_fees': '-1'}, {'upfront_fees': 'Infinity'},
])
def test_invalid_terms_rejected(changes):
    with pytest.raises(ValidationError):terms(**changes)


def test_down_payment_cannot_exceed_vehicle_price():
    with pytest.raises(ValidationError):
        LoanTerms(ex_showroom='100', insurance='0', registration_other='0', accessories='0', down_payment='101')


def test_conflicting_variant_uses_an_explicit_comparable_without_resolving_identity():
    mapping = {'oem_profile': {'oem': 'piaggio', 'variant': None, 'vehicle_class': None,
                             'region': 'Delhi', 'conflicts': ['variant', 'vehicle_class'],
                             'claims': {'csv': {'variant': 'Ape E-Xtra LDX + FX', 'vehicle_class': 'Cargo'}}}}
    result = default_estimate(mapping)
    assert result['terms']['annual_rate'] == '23'
    assert result['terms']['months'] == 36
    assert result['identity_conflicts'] == ['variant', 'vehicle_class']
    assert result['candidate_model'] == 'Ape E-Xtra LDX + FX'
    assert result['provenance'] == 'declared_scenario'
    assert mapping['oem_profile']['variant'] is None
    assert default_estimate({'oem_profile': {'oem': 'unmapped'}}) is None
