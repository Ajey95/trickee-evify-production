"""Explainable engineering estimates and cited operator pricing; no verified payment claims."""
from datetime import datetime, timedelta, time, date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, Annotated
from zoneinfo import ZoneInfo
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, model_validator

D = Decimal
Q = D('.000001')
Quantity = Annotated[Decimal, Field(ge=0, le=10000, allow_inf_nan=False)]
Money = Annotated[Decimal, Field(ge=0, le=10000000, decimal_places=2, allow_inf_nan=False)]
SOURCE_URL = 'https://www.anert.gov.in/assets/web_user/images/notices/291094.pdf'
SOURCE_CHECKED = date(2026, 12, 10)
ENERGY_SOURCE = 'https://fueleconomy.gov/FEG/atv-ev.shtml'
REFERENCE_AREAS = (
    dict(key='kochi',name='Central Kochi, Kerala',south=9.94,north=10.05,west=76.23,east=76.37,location_source_url=SOURCE_URL),
    dict(key='thiruvananthapuram',name='Central Thiruvananthapuram, Kerala',south=8.48,north=8.56,west=76.91,east=76.97,location_source_url='https://tmc.lsgkerala.gov.in/index.php/en/page/anert-charging-station'),
)


def price_catalogue():
    return dict(operator='ANERT',currency='INR',areas=list(REFERENCE_AREAS),source_url=SOURCE_URL,source_published_on='2025-05-28',source_checked_on=SOURCE_CHECKED.isoformat(),rates={'AC':{'solar':'8','non_solar':'13'},'DC':{'solar':'13','non_solar':'18'}},solar_hours='09:00–16:00 Asia/Kolkata',note='Published retail references only; duty/service already included. Location and operator matching does not verify station availability, access, connectors or a live quote. Other places/operators use a driver-reported total until an applicable reviewed source is added.')


def planning_cost_snapshot(*,wall_kwh,delivered_kwh,started_at,duration_minutes,charger_type,location):
    """Retain a cited rate as an assumption without pretending geography matched."""
    catalogue=price_catalogue();local=started_at.astimezone(ZoneInfo('Asia/Kolkata'))
    band='solar' if 9<=local.hour<16 else 'non_solar';rate=D(catalogue['rates'][charger_type][band]);amount=cash(D(wall_kwh)*rate)
    note='Retained published rate used only as a planning assumption; coordinate masking/shift is unconfirmed, so geographic eligibility, a station visit and a paid receipt are not established.'
    energy=energy_breakdown(EnergyInputs(distance_km=0,duration_minutes=0))
    energy.update(basis='estimated_inventory_refill',net_battery_kwh=quantity(delivered_kwh),wall_equivalent_kwh=quantity(wall_kwh),charging_loss_kwh=quantity(D(wall_kwh)-D(delivered_kwh)),assumption_note='Calculated inventory refill, not measured battery or meter evidence.')
    return dict(version='charging-cost-v1',amount=amount,currency='INR',verification='assumed_not_a_receipt',source_kind='planning_assumption',evidence_kind='assumed',provenance='declared_scenario',quantity_basis='modelled_wall_energy',confidence='assumed',location=location,reference_estimate=dict(available=False,eligible=False,planning_assumption=True,unit_price=str(rate),energy_charge=amount,source_url=SOURCE_URL,source_checked_on=SOURCE_CHECKED.isoformat(),source_published_on=catalogue['source_published_on'],charger_type=charger_type,time_band=band,geographic_eligibility='unconfirmed',area=None,note=note),energy=energy,inputs=dict(source_kind='planning_assumption',started_at=started_at.isoformat(),duration_minutes=duration_minutes,charger_type=charger_type,meter_kwh=quantity(wall_kwh),reported_amount=None),method=note)


def complete_cost_snapshot(cost):
    """Preserve the existing read shape without changing immutable ledger amounts."""
    if cost.get('source_kind')!='planning_assumption':return cost
    import copy
    result=copy.deepcopy(cost);ref=result['reference_estimate'];inputs=result['inputs'];wall=inputs['meter_kwh'];amount=result['amount'];start=datetime.fromisoformat(inputs['started_at'])
    result.update(wall_kwh=wall,reference_note=ref.get('note'),extra_fee_note='Additional session, parking and idle fees are assumed zero in this work plan; they are not verified station charges.')
    result['location'].setdefault('maps_url',None);result['location'].setdefault('operator','Unconfirmed')
    ref.update(amount=amount,session_fee='0.00',parking_fee='0.00',idle_fee='0.00',extra_tax='0.00',discount='0.00',source_title='Retained published charging-rate reference',source_note=ref.get('note'),segments=[dict(start=inputs['started_at'],end=(start+timedelta(minutes=float(inputs['duration_minutes']))).isoformat(),period='Assumed rate selected at start time',kwh=wall,unit_price=ref['unit_price'],amount=amount)])
    return result


def quantity(value):
    return str(D(value).quantize(Q, rounding=ROUND_HALF_UP))


def cash(value):
    return str(D(value).quantize(D('.01'), rounding=ROUND_HALF_UP))


class EnergyInputs(BaseModel):
    model_config = ConfigDict(extra='forbid',validate_default=True)
    distance_km: Quantity
    baseline_wh_per_km: Decimal = Field(default=D(45), gt=0, le=1000, allow_inf_nan=False)
    driving_style: Literal['smooth','mixed','aggressive'] = 'mixed'
    traffic: Literal['light','mixed','heavy'] = 'mixed'
    load_fraction: Decimal = Field(default=D('.5'), ge=0, le=1, allow_inf_nan=False)
    terrain: Literal['flat','rolling','hilly'] = 'flat'
    weather: Literal['dry','wet'] = 'dry'
    tyres: Literal['normal','low'] = 'normal'
    auxiliary_kw: Decimal = Field(default=D('.12'), ge=0, le=10, allow_inf_nan=False)
    duration_minutes: Decimal = Field(default=60, ge=0, le=1440, allow_inf_nan=False)
    regen_fraction: Decimal = Field(default=D('.1'), ge=0, le=D('.4'), allow_inf_nan=False)
    charging_efficiency: Decimal = Field(default=D('.9'), ge=D('.5'), le=1, allow_inf_nan=False)
    measured_net_kwh: Decimal | None = Field(default=None, ge=-10000, le=10000, allow_inf_nan=False)
    measured_discharge_kwh: Quantity | None = None
    measured_regen_kwh: Quantity | None = None

    @model_validator(mode='after')
    def measurement_boundary(self):
        if self.measured_net_kwh is not None and (self.measured_discharge_kwh is not None or self.measured_regen_kwh is not None):
            raise ValueError('Supply net energy or discharge/recovered energy, not both')
        if (self.measured_discharge_kwh is None) != (self.measured_regen_kwh is None):
            raise ValueError('Supply both discharge and recovered energy')
        return self


def energy_breakdown(inputs: EnergyInputs):
    adjustments = []
    auxiliary = inputs.auxiliary_kw * inputs.duration_minutes / 60
    if inputs.measured_net_kwh is not None:
        net = inputs.measured_net_kwh
        gross = regen = auxiliary = D(0)
        basis = 'measured_net'
    elif inputs.measured_discharge_kwh is not None:
        gross, regen = inputs.measured_discharge_kwh, inputs.measured_regen_kwh
        net = gross - regen
        auxiliary = D(0)
        basis = 'measured_discharge_regen'
    else:
        gross = inputs.distance_km * inputs.baseline_wh_per_km / 1000
        factors = [
            ('Driving style', {'smooth':D(1),'mixed':D('1.1'),'aggressive':D('1.25')}[inputs.driving_style]),
            ('Traffic', {'light':D(1),'mixed':D('1.08'),'heavy':D('1.15')}[inputs.traffic]),
            ('Payload', D(1) + inputs.load_fraction * D('.12')),
            ('Terrain', {'flat':D(1),'rolling':D('1.08'),'hilly':D('1.15')}[inputs.terrain]),
            ('Wet weather', D('1.05') if inputs.weather=='wet' else D(1)),
            ('Tyre condition', D('1.04') if inputs.tyres=='low' else D(1)),
        ]
        for label, factor in factors:
            change = (gross * (factor - 1)).quantize(Q)
            gross += change
            adjustments.append(dict(label=label,factor=str(factor),kwh=quantity(change)))
        regen = (gross * inputs.regen_fraction).quantize(Q)
        net = gross - regen + auxiliary
        basis = 'declared_engineering_estimate'
    net = net.quantize(Q)
    wall = max(D(0),net) / inputs.charging_efficiency
    return dict(version='energy-cost-v1',basis=basis,baseline_kwh=quantity(inputs.distance_km*inputs.baseline_wh_per_km/1000),gross_traction_kwh=quantity(gross),regen_kwh=quantity(regen),auxiliary_kwh=quantity(auxiliary),net_battery_kwh=quantity(net),wall_equivalent_kwh=quantity(wall),charging_loss_kwh=quantity(wall-max(D(0),net)),adjustments=adjustments,inputs=inputs.model_dump(mode='json'),source_url=ENERGY_SOURCE,assumption_note='Declared scenario coefficients; not a calibrated vehicle model. Measured net includes regen, driving and auxiliary effects, so these are not applied again.',method='Reference traction energy × declared factors + auxiliaries − recovered traction energy; positive net battery energy ÷ charging efficiency')


def estimate_price(*, latitude, longitude, operator, charger_type, started_at, duration_minutes, kwh):
    # Small named interior areas avoid matching neighbouring states via a Kerala rectangle.
    area=next((a for a in REFERENCE_AREAS if a['south']<=float(latitude)<=a['north'] and a['west']<=float(longitude)<=a['east']),None)
    if operator.strip().upper()!='ANERT' or not area:
        raise ValueError('The published-price catalogue supports ANERT in the listed Kochi and Thiruvananthapuram reference areas; enter a driver-reported amount for another location or operator')
    if charger_type not in {'AC','DC'} or started_at.tzinfo is None or not 0<float(duration_minutes)<=1440 or not D(0)<=D(kwh)<=10000:
        raise ValueError('Check charging type, timestamp, duration and energy')
    tz=ZoneInfo('Asia/Kolkata');start=started_at.astimezone(tz)
    if start.date()<date(2025,5,28) or start.date()>SOURCE_CHECKED+timedelta(days=90):
        raise ValueError('Review a dated published tariff for this charging date')
    end=start+timedelta(minutes=float(duration_minutes));cursor=start;parts=[];remaining=D(kwh)
    while cursor<end:
        nine=datetime.combine(cursor.date(),time(9),tz);sixteen=datetime.combine(cursor.date(),time(16),tz)
        solar=nine<=cursor<sixteen
        boundary=nine if cursor<nine else sixteen if cursor<sixteen else datetime.combine(cursor.date()+timedelta(days=1),time(9),tz)
        finish=min(end,boundary)
        energy=remaining if finish==end else (D(kwh)*D(str((finish-cursor).total_seconds()))/D(str((end-start).total_seconds()))).quantize(Q)
        remaining-=energy
        rate=D(8 if solar else 13) if charger_type=='AC' else D(13 if solar else 18)
        parts.append(dict(start=cursor.isoformat(),end=finish.isoformat(),period='Solar hours' if solar else 'Non-solar hours',kwh=quantity(energy),unit_price=str(rate),amount=cash(energy*rate)))
        cursor=finish
    total=sum((D(p['amount']) for p in parts),D(0))
    return dict(energy_charge=cash(total),unit_price=quantity(total/D(kwh)) if D(kwh)>0 else str(parts[0]['unit_price']),currency='INR',operator='ANERT',charger_type=charger_type,segments=parts,source_url=SOURCE_URL,source_title='ANERT published customer charging fee schedule',source_published_on='2025-05-28',source_checked_on=SOURCE_CHECKED.isoformat(),duty_service_included=True,match_level='operator_region_reference',reference_area=area['name'],location_source_url=area['location_source_url'],source_note=f"Published Kerala schedule used for an estimate in {area['name']}; the physical station and live operator price are not verified. Energy is split uniformly over time when a session crosses a tariff boundary.")


class CostInputs(BaseModel):
    model_config=ConfigDict(extra='forbid',validate_default=True)
    source_kind: Literal['driver_reported','location_estimate'] = 'location_estimate'
    evidence_kind: Literal['manual_entry','bill_photo'] = 'manual_entry'
    reported_amount: Money | None = None
    latitude: float = Field(ge=-90,le=90,allow_inf_nan=False)
    longitude: float = Field(ge=-180,le=180,allow_inf_nan=False)
    station_name: str = Field(default='Charging stop',min_length=1,max_length=160)
    operator: str = Field(default='ANERT',min_length=1,max_length=60)
    charger_type: Literal['AC','DC'] = 'AC'
    started_at: AwareDatetime
    duration_minutes: Decimal = Field(gt=0,le=1440,allow_inf_nan=False)
    meter_kwh: Quantity | None = None
    energy: EnergyInputs
    session_fee: Money = D(0)
    parking_fee: Money = D(0)
    idle_minutes: Decimal = Field(default=0,ge=0,le=1440,allow_inf_nan=False)
    idle_grace_minutes: Decimal = Field(default=0,ge=0,le=1440,allow_inf_nan=False)
    idle_fee_per_minute: Money = D(0)
    extra_tax_percent: Decimal = Field(default=0,ge=0,le=100,allow_inf_nan=False)
    discount_amount: Money = D(0)

    @model_validator(mode='after')
    def source_amount(self):
        if self.source_kind=='driver_reported' and self.reported_amount is None:
            raise ValueError('Enter the amount reported by the driver or shown on the bill')
        if self.source_kind=='location_estimate' and self.reported_amount is not None:
            raise ValueError('A location estimate cannot contain a reported amount')
        return self


def cost_snapshot(command: CostInputs):
    energy=energy_breakdown(command.energy)
    wall=command.meter_kwh if command.meter_kwh is not None else D(energy['wall_equivalent_kwh'])
    idle=max(D(0),command.idle_minutes-command.idle_grace_minutes)*command.idle_fee_per_minute
    fees=command.session_fee+command.parking_fee+idle
    price=None;reason=None
    try:
        price=estimate_price(latitude=command.latitude,longitude=command.longitude,operator=command.operator,charger_type=command.charger_type,started_at=command.started_at,duration_minutes=command.duration_minutes,kwh=wall)
    except ValueError as exc:
        if command.source_kind=='location_estimate':raise
        reason=str(exc)
    reference=None
    if price:
        subtotal=D(price['energy_charge'])+fees
        tax=(subtotal*command.extra_tax_percent/100).quantize(D('.01'))
        if command.discount_amount>subtotal+tax:raise ValueError('Discount exceeds the estimated charges')
        reference=dict(**price,session_fee=cash(command.session_fee),parking_fee=cash(command.parking_fee),idle_fee=cash(idle),extra_tax=cash(tax),discount=cash(command.discount_amount),amount=cash(subtotal+tax-command.discount_amount))
    amount=cash(command.reported_amount) if command.source_kind=='driver_reported' else reference['amount']
    location=dict(latitude=command.latitude,longitude=command.longitude,station_name=command.station_name,operator=command.operator,maps_url=f'https://www.google.com/maps/search/?api=1&query={command.latitude},{command.longitude}')
    return dict(version='charging-cost-v1',source_kind=command.source_kind,evidence_kind=command.evidence_kind if command.source_kind=='driver_reported' else 'published_tariff',verification='driver_reported_unverified' if command.source_kind=='driver_reported' else 'estimated_not_a_bill',amount=amount,currency='INR',wall_kwh=quantity(wall),quantity_basis='station_meter' if command.meter_kwh is not None else 'modelled_wall_energy',energy=energy,reference_estimate=reference,reference_note=reason,location=location,inputs=command.model_dump(mode='json'),extra_fee_note='Parking, idle, tax and discount values are driver-entered assumptions; the published ANERT fee already includes its stated duty and service charge.')
