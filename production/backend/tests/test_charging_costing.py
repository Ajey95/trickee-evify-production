from datetime import datetime
from decimal import Decimal
import pytest
from pydantic import ValidationError
from app.services.charging_costing import EnergyInputs, energy_breakdown, estimate_price, CostInputs, cost_snapshot


def test_measured_net_is_not_adjusted_or_credited_again():
    result=energy_breakdown(EnergyInputs(distance_km=100,measured_net_kwh=6,driving_style='aggressive',regen_fraction='.2'))
    assert result['net_battery_kwh']=='6.000000'
    assert result['basis']=='measured_net' and result['adjustments']==[]
    assert Decimal(result['wall_equivalent_kwh'])==(Decimal(6)/Decimal('.9')).quantize(Decimal('.000001'))


def test_declared_components_reconcile_and_regen_cannot_recover_accessories():
    result=energy_breakdown(EnergyInputs(distance_km=100,baseline_wh_per_km=50,driving_style='aggressive',traffic='heavy',load_fraction='.5',terrain='hilly',weather='wet',tyres='low',auxiliary_kw='.2',duration_minutes=120,regen_fraction='.1'))
    gross=Decimal(result['gross_traction_kwh']);regen=Decimal(result['regen_kwh']);aux=Decimal(result['auxiliary_kwh'])
    assert aux==Decimal('.4') and regen==(gross*Decimal('.1')).quantize(Decimal('.000001'))
    assert Decimal(result['net_battery_kwh'])==gross-regen+aux
    assert len(result['adjustments'])==6 and gross>Decimal('5')
    assert Decimal(result['wall_equivalent_kwh'])>Decimal(result['net_battery_kwh'])
    with pytest.raises(ValidationError):EnergyInputs(distance_km=1,charging_efficiency=0)


def test_time_of_day_price_uses_operator_geography_and_includes_service_once():
    solar=estimate_price(latitude=9.9973,longitude=76.3005,operator='ANERT',charger_type='AC',started_at=datetime.fromisoformat('2026-12-09T11:15:00+05:30'),duration_minutes=30,kwh=Decimal(5))
    night=estimate_price(latitude=10.0253,longitude=76.3076,operator='ANERT',charger_type='DC',started_at=datetime.fromisoformat('2026-12-09T17:15:00+05:30'),duration_minutes=30,kwh=Decimal(5))
    assert solar['energy_charge']=='40.00' and night['energy_charge']=='90.00'
    assert solar['source_url'].startswith('https://www.anert.gov.in/') and solar['duty_service_included']
    with pytest.raises(ValueError):estimate_price(latitude=28.6,longitude=77.2,operator='ANERT',charger_type='AC',started_at=datetime.fromisoformat('2026-12-09T11:15:00+05:30'),duration_minutes=30,kwh=Decimal(5))


def test_meter_kwh_does_not_get_loss_adjusted_twice_and_reported_amount_is_separate():
    command=CostInputs(latitude=9.9973,longitude=76.3005,operator='ANERT',charger_type='AC',started_at='2026-12-09T11:15:00+05:30',duration_minutes=30,meter_kwh=5,energy=EnergyInputs(distance_km=100),parking_fee=5,idle_minutes=12,idle_grace_minutes=10,idle_fee_per_minute=2)
    result=cost_snapshot(command)
    assert result['wall_kwh']=='5.000000' and result['amount']=='49.00'
    report=cost_snapshot(command.model_copy(update={'source_kind':'driver_reported','reported_amount':Decimal('52')}))
    assert report['amount']=='52.00' and report['reference_estimate']['amount']=='49.00'
    assert report['verification']=='driver_reported_unverified'


def test_time_band_boundary_splits_energy_and_fee_arithmetic():
    result=estimate_price(latitude=9.9973,longitude=76.3005,operator='ANERT',charger_type='AC',started_at=datetime.fromisoformat('2026-12-09T15:50:00+05:30'),duration_minutes=20,kwh=Decimal(4))
    assert [part['kwh'] for part in result['segments']]==['2.000000','2.000000']
    assert result['energy_charge']=='42.00'
    with pytest.raises(ValidationError):EnergyInputs(distance_km=10,measured_net_kwh=1,measured_discharge_kwh=2,measured_regen_kwh=1)
    with pytest.raises(ValidationError):EnergyInputs(distance_km='NaN')


def test_neighbouring_state_cannot_use_kerala_reference_but_manual_report_can():
    args=dict(latitude=11.0168,longitude=76.9558,operator='ANERT',charger_type='AC',started_at='2026-12-09T11:15:00+05:30',duration_minutes=30,meter_kwh=5,energy=EnergyInputs(distance_km=100))
    with pytest.raises(ValueError):cost_snapshot(CostInputs(**args))
    report=cost_snapshot(CostInputs(**args,source_kind='driver_reported',reported_amount='50'))
    assert report['amount']=='50.00' and report['reference_estimate'] is None


def test_reviewed_price_catalogue_covers_both_supported_cities_without_cross_state_match():
    from app.services.charging_costing import price_catalogue
    catalogue=price_catalogue()
    assert {a['key'] for a in catalogue['areas']}=={'kochi','thiruvananthapuram'}
    result=estimate_price(latitude=8.5241,longitude=76.9366,operator='ANERT',charger_type='DC',started_at=datetime.fromisoformat('2026-12-09T17:15:00+05:30'),duration_minutes=30,kwh=Decimal(5))
    assert result['energy_charge']=='90.00' and 'Thiruvananthapuram' in result['reference_area']
    assert catalogue['rates']['AC']['solar']=='8' and 'lsgkerala.gov.in' in catalogue['areas'][1]['location_source_url']
