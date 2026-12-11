"""Declared vehicle insurance illustration; never writes or approves a policy."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from app.services.driving_score import driving_score

D=Decimal
Money=Annotated[D, Field(ge=0, le=10_000_000, max_digits=12, decimal_places=2)]
REFERENCE='https://static.investindia.gov.in/s3fs-public/2022-07/NL%20Circular%20signed.pdf'
RULE_VERSION='demo-own-damage-score-v1'


class InsuranceTerms(BaseModel):
    model_config=ConfigDict(extra='forbid')
    insured_value: Money=Field(gt=0)
    own_damage_rate: D=Field(ge=0, le=20, decimal_places=2)
    no_claim_discount: D=Field(default=D(0), ge=0, le=50, decimal_places=2)
    third_party: Money
    personal_accident: Money
    add_ons: Money
    tax_rate: D=Field(default=D(18), ge=0, le=30, decimal_places=2)
    effective_on: date=Field(ge=date(2000,1,1),le=date(2099,12,31))


def amount(value):
    return value.quantize(D('.01'), rounding=ROUND_HALF_UP)


def quote(terms, score, *, qualifying_trips, distinct_days):
    eligible=score.get('value') is not None and qualifying_trips>=10 and distinct_days>=3
    discount=10 if eligible and score['value']>=80 else 5 if eligible and score['value']>=60 else 0
    base=amount(terms.insured_value*terms.own_damage_rate/100)
    ncb=amount(base*terms.no_claim_discount/100)
    after_ncb=base-ncb
    driving_reduction=amount(after_ncb*discount/100)
    od=after_ncb-driving_reduction
    subtotal=od+terms.third_party+terms.personal_accident+terms.add_ons
    tax=amount(subtotal*terms.tax_rate/100)
    premium=subtotal+tax
    baseline_subtotal=after_ncb+terms.third_party+terms.personal_accident+terms.add_ons
    baseline=baseline_subtotal+amount(baseline_subtotal*terms.tax_rate/100)
    annual_end=date(terms.effective_on.year+1,terms.effective_on.month,min(terms.effective_on.day,monthrange(terms.effective_on.year+1,terms.effective_on.month)[1]))
    missing=[]
    if qualifying_trips<10:missing.append(f'{qualifying_trips} qualifying trips; at least 10 required')
    if distinct_days<3:missing.append(f'{distinct_days} driving days; at least 3 required')
    if score.get('value') is None:missing.append('driving score is not available')
    elif score['value']<60:missing.append(f"score {score['value']} is below 60")
    reason='No driving discount: '+'; '.join(missing)+'.' if missing else 'Driving score and minimum exposure meet the declared programme rule.'
    return dict(currency='INR', frequency='annual', terms=terms.model_dump(mode='json'),
                driving_score=score, qualifying_trips=qualifying_trips, distinct_days=distinct_days,
                rule_version=RULE_VERSION, score_discount_pct=discount, discount_eligible=bool(discount),
                reason=reason, base_own_damage=str(base), no_claim_reduction=str(ncb),
                own_damage_after_ncb=str(after_ncb), driving_reduction=str(driving_reduction),
                own_damage_after_driving=str(od), subtotal=str(subtotal), tax=str(tax),
                baseline_annual=str(baseline), annual_premium=str(premium), annual_saving=str(baseline-premium),
                monthly_equivalent=str(amount(premium/12)), renewal_on=str(annual_end),
                provenance='declared_scenario', status='Illustrative; insurer approval required',
                programme=dict(status='Eligible for review' if discount else 'Not yet eligible', minimum_trips=10, minimum_days=3, minimum_moving_seconds=3600,
                               tiers=[dict(min_score=80, discount_pct=10), dict(min_score=60, discount_pct=5), dict(min_score=0, discount_pct=0)],
                               benefit='Own-damage premium review; no cash or reward has been awarded'),
                reference_url=REFERENCE, reference_checked_on='2026-12-10',
                reference_note='IRDAI permits Pay How You Drive add-ons for own-damage cover. This does not establish an approved product, discount or tariff for these commercial vehicles.',
                assumptions='Declared annual policy example: insured value is assumed at 90% of the vehicle base price, own-damage rate 3%, no-claim discount 0% without claim-history evidence. Third-party, personal-accident, add-on and tax amounts are editable allowances, not insurer or statutory quotes. The 10%/5% score tiers are demonstration rules.',
                cost_scope='This annual estimate is not an additional daily operating expense. Purchase-time insurance already included in the EMI on-road amount must not be added again. A renewal reserve is budgeting, not a premium paid or a confirmed monthly instalment.')


def demo_insurance(profile, loan, *, today):
    evidence=(profile.get('scenario') or {}).get('insurance') or {}
    if not evidence or not loan:return None
    aligned=profile.get('work_alignment',{}).get('exposure')
    exposure=aligned or evidence
    trips=int(exposure.get('eligible_trips',0))
    # shortcut: explicit demo exposure assumptions; replace with qualified attributed trips for live policies.
    moving=aligned['moving_seconds'] if aligned else trips*12*60
    score=driving_score(exposure.get('braking_events',0), exposure.get('acceleration_events',0), moving, trips,
                        qualified=True, provenance='declared_scenario')
    score['reason']='Declared programme example: 12 moving minutes per qualifying trip over 3 days; not imported vehicle history.'
    if aligned:score['reason']=aligned['basis']
    distinct=aligned['distinct_days'] if aligned else 3 if trips else 0
    base=D(loan['terms']['ex_showroom'])
    cargo=loan['assumed_model'] in {'Bajaj Maxima XL Cargo E-TEC 12.0','Mahindra Zor Grand','Piaggio Ape E-Xtra FX Max','Euler HiLoad DV'}
    terms=InsuranceTerms(insured_value=amount(base*D('.9')), own_damage_rate='3', third_party='6500' if cargo else '4500',
                         personal_accident='1000', add_ons='1200' if cargo else '800', effective_on=loan['assumed_on'])
    result=quote(terms, score, qualifying_trips=trips, distinct_days=distinct)
    result.update(assumed_model=loan['assumed_model'],city=loan['city'],price_reference_url=loan['source_url'],
                  price_reference_note=loan['source_note'],assumed_on=loan['assumed_on'],as_of=str(today),
                  expiry_on=str(date.fromisoformat(result['renewal_on'])-timedelta(days=1)))
    return result
