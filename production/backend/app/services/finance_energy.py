"""Shared decimal prices and scoped energy integration; no internet price guesses."""

from decimal import Decimal, ROUND_HALF_UP


def dec(value):
    return Decimal(str(value))


def money(value):
    return float(dec(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def price_fare(rates, distance_km, minutes):
    gross = max(
        dec(rates["minimum_fare"]),
        dec(rates["base_fare"])
        + dec(rates["per_km"]) * dec(distance_km)
        + dec(rates["per_minute"]) * dec(minutes),
    )
    gross = dec(money(gross))
    fee = rates.get("fee_percent")
    fees = dec(money(gross * dec(fee) / 100)) if fee is not None else None
    return dict(
        gross=float(gross),
        fees=float(fees) if fees is not None else None,
        payout=money(gross - fees) if fees is not None else None,
    )


def energy_cost(net_kwh, price_per_kwh, charging_efficiency):
    if net_kwh is None or price_per_kwh is None:
        return None
    # Regeneration is already subtracted in net_kwh. Never issue a second credit.
    return money(
        max(dec(net_kwh), Decimal(0)) * dec(price_per_kwh) / dec(charging_efficiency)
    )


def reported_fare(amount, basis, fee):
    return dict(
        gross=float(amount) if basis == "gross" else None,
        fees=float(fee) if fee is not None else None,
        payout=(
            float(amount)
            if basis == "payout"
            else money(amount - fee) if fee is not None else None
        ),
    )


def integrate_energy(rows, start, end, positive_current):
    empty = dict(
        status="insufficient_data",
        net_kwh=None,
        discharge_kwh=None,
        regen_kwh=None,
        coverage_fraction=0,
        sample_count=len(rows),
    )
    if positive_current not in {"discharge", "charge"} or end <= start:
        return empty
    sign = 1 if positive_current == "discharge" else -1
    covered = discharge = regen = 0.0
    ordered = sorted(rows, key=lambda row: row["event_at"])
    for previous, current in zip(ordered, ordered[1:]):
        ta, tb = previous["event_at"], current["event_at"]
        seconds = (tb - ta).total_seconds()
        lo, hi = max(start, ta), min(end, tb)
        a, b = previous["values"], current["values"]
        if (
            not 0 < seconds <= 600
            or hi <= lo
            or any(v.get("charge_plug") is not False for v in (a, b))
        ):
            continue
        if any(
            v.get("current") is None or not v.get("battery_voltage") for v in (a, b)
        ):
            continue
        p0 = sign * float(a["current"]) * float(a["battery_voltage"])
        p1 = sign * float(b["current"]) * float(b["battery_voltage"])
        left = p0 + (p1 - p0) * (lo - ta).total_seconds() / seconds
        right = p0 + (p1 - p0) * (hi - ta).total_seconds() / seconds
        span = (hi - lo).total_seconds()
        if left * right < 0:
            split = span * abs(left) / (abs(left) + abs(right))
            pieces = [(left / 2, split), (right / 2, span - split)]
        else:
            pieces = [((left + right) / 2, span)]
        for power, duration in pieces:
            energy = power * duration / 3_600_000
            discharge += max(energy, 0)
            regen += max(-energy, 0)
        covered += span
    coverage = min(covered / (end - start).total_seconds(), 1)
    empty.update(coverage_fraction=round(coverage, 4))
    if coverage < 0.9 or len(ordered) < 5:
        return empty
    return {
        **empty,
        "status": "available",
        "net_kwh": round(discharge - regen, 6),
        "discharge_kwh": round(discharge, 6),
        "regen_kwh": round(regen, 6),
    }
