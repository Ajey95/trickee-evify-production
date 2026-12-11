"""Illustrative purchase financing, separate from immutable lender statements."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[Decimal, Field(ge=0, le=10_000_000, max_digits=12, decimal_places=2)]
PENNY = Decimal('.01')
VERSION = 'vehicle-emi-23-v1'
CHECKED_ON = '2026-12-10'


class LoanTerms(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ex_showroom: Money
    insurance: Money
    registration_other: Money
    accessories: Money
    down_payment: Money
    financed_fees: Money = Decimal(0)
    upfront_fees: Money = Decimal(0)
    annual_rate: Decimal = Field(default=Decimal(23), ge=0, le=60, max_digits=5, decimal_places=2)
    months: int = Field(default=36, ge=1, le=84, strict=True)

    @model_validator(mode='after')
    def valid_funding(self):
        price = self.ex_showroom + self.insurance + self.registration_other + self.accessories
        if price <= 0 or self.down_payment > price:
            raise ValueError('Down payment must not exceed a positive on-road price')
        return self


def money(value):
    return str(value.quantize(PENNY, rounding=ROUND_HALF_UP))


def calculate(terms: LoanTerms):
    """Round each monthly interest charge; adjust the final payment to clear cents."""
    with localcontext() as ctx:
        ctx.prec = 40
        on_road = terms.ex_showroom + terms.insurance + terms.registration_other + terms.accessories
        principal = on_road - terms.down_payment + terms.financed_fees
        rate = terms.annual_rate / 1200
        growth = (1 + rate) ** terms.months
        raw = principal * rate * growth / (growth - 1) if rate else principal / terms.months
        emi = raw.quantize(PENNY, rounding=ROUND_HALF_UP)
        balance = principal
        schedule = []
        for month in range(1, terms.months + 1):
            interest = (balance * rate).quantize(PENNY, rounding=ROUND_HALF_UP)
            payment = balance + interest if month == terms.months else min(emi, balance + interest)
            capital = payment - interest
            balance -= capital
            schedule.append(dict(month=month, opening=money(balance + capital), payment=money(payment),
                                 principal=money(capital), interest=money(interest), closing=money(balance)))
        repaid = sum((Decimal(row['payment']) for row in schedule), Decimal(0))
        upfront = terms.down_payment + terms.upfront_fees
        return dict(currency='INR', method='monthly_reducing_balance', terms=terms.model_dump(mode='json'),
                    on_road=money(on_road), principal=money(principal), monthly_rate_percent=str(terms.annual_rate / 12),
                    emi=money(emi), total_interest=money(repaid - principal), total_repaid=money(repaid),
                    upfront=money(upfront), total_outlay=money(repaid + upfront), schedule=schedule,
                    formula='EMI = P × r × (1 + r)^n ÷ ((1 + r)^n − 1); at 0%, EMI = P ÷ n',
                    formula_source='https://www.hdfc.bank.in/car-loan/emi-calculator')


# Price references inform examples only; never treat a listing as an account's invoice.
PROFILES = {
    'bajaj_cargo': ('Bajaj Maxima XL Cargo E-TEC 12.0', 445000,
                    'https://trucks.cardekho.com/en/trucks/bajaj/maxima-xl-cargo-e-tec-12-0/price-in-pune',
                    'Public listing from ₹4.45 lakh; city and variant require a dealer quote.'),
    'bajaj_passenger': ('Bajaj GoGo P7012', 383003,
                        'https://www.bajajauto.com/three-wheelers/gogo/gogo-P70',
                        'Manufacturer lists ₹3,83,003 starting ex-showroom New Delhi.'),
    'mahindra_cargo': ('Mahindra Zor Grand', 408000,
                      'https://www.mahindradadamotors.com/new-trucks.html?type=Auto+Rickshaw%2C3+Wheeler',
                      'Dealer listing starts at ₹4.08 lakh; exact body variant is assumed.'),
    'mahindra_passenger': ('Mahindra Treo Plus', 369000,
                          'https://www.mahindradadamotors.com/new-trucks.html?type=Auto+Rickshaw%2C3+Wheeler',
                          'Dealer listing starts at ₹3.69 lakh; exact vehicle invoice is not supplied.'),
    'piaggio_cargo': ('Piaggio Ape E-Xtra FX Max', 343000,
                     'https://trucks.tractorjunction.com/en/piaggio-truck/ape-e-xtra-fx-max/price/bhagalpur',
                     'Comparable listing ₹3.43–3.49 lakh in Bhagalpur; ₹3.43 lakh assumed here.'),
    'piaggio_passenger': ('Piaggio Ape E-City FX NE Max', 346000,
                         'https://opinionexpress.in/epaper-upload/delhi-english-edition-2023-10-27.pdf',
                         'Historical 2023 Tamil Nadu launch price ₹3.46 lakh; illustrative, not a current local quote.'),
    'euler_cargo': ('Euler HiLoad DV', 420000,
                   'https://www.91trucks.com/auto-rickshaws/euler-motors/hi-load/price-in-new-delhi',
                   'Comparable DV listing ₹4.20 lakh; XR13/DV 200 exact variants are not confirmed.'),
    'euler_passenger': ('Euler NEO HiCity', 361000,
                       'https://commercialbhp.com/three-wheeler/euler',
                       'Comparable NEO HiCity listing ₹3.61–4.15 lakh; base price assumed.'),
    'montra_passenger': ('Montra Super Auto', 397000,
                        'https://www.montraelectric.com/press-release/montra-electric-launches-new-super-auto-variant-redefining-performance-and-rider-confidence-in-indias-electric-three-wheeler-segment',
                        'Manufacturer November 2026 launch ₹3.97 lakh; comparable for unspecified ePV variant.'),
    'jsa_passenger': ('JSA NV Passenger Electric', 250000,
                     'https://www.91trucks.com/auto-rickshaws/jsa/electric',
                     'Electric category listing ₹2.50 lakh; exact battery/variant price is assumed.'),
}


def default_estimate(mapping, *, assumed_on=CHECKED_ON):
    profile = mapping.get('oem_profile', {})
    claims = profile.get('claims', {})
    # Conflicting identities remain visible; CSV is only a declared choice for this example.
    candidate = profile.get('variant') or claims.get('csv', {}).get('variant', '')
    category = profile.get('vehicle_class') or claims.get('csv', {}).get('vehicle_class', '')
    key = f"{profile.get('oem')}_{'cargo' if str(category).lower() == 'cargo' else 'passenger'}"
    if key not in PROFILES:
        return None
    model, base, url, note = PROFILES[key]
    city = profile.get('region') or 'Delhi'
    cargo = key.endswith('_cargo')
    insurance = Decimal(12000 if cargo else 10000)
    other = Decimal(4000 if city == 'Kanpur' else 3000)
    accessories = Decimal(5000 if cargo else 3000)
    on_road = Decimal(base) + insurance + other + accessories
    down = (on_road * Decimal('.2')).quantize(PENNY, rounding=ROUND_HALF_UP)
    terms = LoanTerms(ex_showroom=base, insurance=insurance, registration_other=other,
                      accessories=accessories, down_payment=down,
                      upfront_fees=((on_road-down)*Decimal('.02')).quantize(PENNY, rounding=ROUND_HALF_UP))
    return {**calculate(terms), 'version': VERSION, 'provenance': 'declared_scenario',
            'assumed_on': assumed_on, 'city': city, 'city_basis': 'Recorded region used as assumed purchase city',
            'recorded_model': profile.get('variant'), 'assumed_model': model, 'candidate_model': candidate,
            'identity_conflicts': profile.get('conflicts', []), 'source_url': url,
            'source_checked_on': CHECKED_ON, 'source_note': note,
            'assumptions': 'New-purchase illustration, including refinance-labelled vehicles. Insurance, registration/other charges and accessories are allowances, not quoted tariffs. 20% down; 36 months; 2% processing allowance paid upfront. No additional subsidy deducted; listed base price includes its published tax/offer basis. No prepayment, penalty or balloon payment assumed.'}
