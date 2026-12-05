from datetime import datetime, timedelta
import importlib.util
import pytest


def module():
    assert (
        importlib.util.find_spec("app.services.finance_energy") is not None
    ), "Shared finance energy/pricing calculator is missing"
    from app.services import finance_energy

    return finance_energy


def samples(currents, step=600, charging=False):
    start = datetime(2026, 12, 4, 8)
    return start, [
        dict(
            event_at=start + timedelta(seconds=i * step),
            values=dict(current=current, battery_voltage=100, charge_plug=charging),
        )
        for i, current in enumerate(currents)
    ]


def test_local_price_rounds_once_and_separates_driver_payout():
    card = dict(
        base_fare="25", per_km="10", per_minute="1", minimum_fare="50", fee_percent="10"
    )
    result = module().price_fare(card, "12", "24")
    assert result == dict(gross=169.0, fees=16.9, payout=152.1)
    card["fee_percent"] = None
    assert module().price_fare(card, "12", "24")["payout"] is None


def test_signed_power_energy_uses_time_and_vehicle_voltage():
    start, rows = samples([10] * 7)
    result = module().integrate_energy(
        rows, start, start + timedelta(hours=1), "discharge"
    )
    assert result["net_kwh"] == pytest.approx(1)
    assert result["regen_kwh"] == 0
    assert result["coverage_fraction"] == 1
    assert result["status"] == "available"


def test_regen_is_already_in_net_energy_and_handles_sign_crossing():
    start, rows = samples([10, 10, -10, -10, -10], step=300)
    result = module().integrate_energy(
        rows, start, start + timedelta(minutes=20), "discharge"
    )
    assert result["discharge_kwh"] == pytest.approx(0.104167, abs=1e-6)
    assert result["regen_kwh"] == pytest.approx(0.1875)
    assert result["net_kwh"] == pytest.approx(-0.083333, abs=1e-6)


def test_current_sign_is_explicit_and_charging_is_not_regeneration():
    start, rows = samples([-10] * 7)
    assert (
        module().integrate_energy(rows, start, start + timedelta(hours=1), "charge")[
            "net_kwh"
        ]
        == 1
    )
    assert (
        module().integrate_energy(rows, start, start + timedelta(hours=1), "unknown")[
            "net_kwh"
        ]
        is None
    )
    for row in rows:
        row["values"]["charge_plug"] = True
    result = module().integrate_energy(
        rows, start, start + timedelta(hours=1), "charge"
    )
    assert result["net_kwh"] is None and result["coverage_fraction"] == 0


def test_sparse_gaps_do_not_become_a_full_day_of_energy():
    start, rows = samples([10, 10, 10, 10, 10], step=900)
    result = module().integrate_energy(
        rows, start, start + timedelta(hours=1), "discharge"
    )
    assert result["status"] == "insufficient_data" and result["net_kwh"] is None


def test_energy_cost_never_pays_a_driver_for_net_battery_charging():
    assert module().energy_cost("-0.1", "10", "0.9") == 0
    assert module().energy_cost("1", "10", "0.9") == 11.11
    assert module().energy_cost(None, "10", "0.9") is None
