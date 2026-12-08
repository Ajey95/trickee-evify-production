"""Signed tailpipe comparator minus estimated grid generation, in kgCO2."""

from decimal import Decimal, InvalidOperation
from functools import lru_cache
from importlib.resources import files
import json


@lru_cache
def catalogue():
    return json.loads(
        files("app")
        .joinpath("pilot-public-sources.json")
        .read_text(encoding="utf-8-sig"),
        parse_float=Decimal,
    )


def avoided(distance, energy, boundary, fuel, km_per_litre, efficiency):
    facts = catalogue()
    info = dict(
        method="tailpipe-grid-v1",
        factors=facts["version"],
        unit="kgCO2",
        boundary=boundary,
        fuel=fuel,
        baseline_km_per_litre=str(km_per_litre),
        charging_efficiency=str(efficiency),
        state="unavailable",
    )
    try:
        km, kwh, kmpl = (Decimal(str(x)) for x in (distance, energy, km_per_litre))
        if (
            not all(x.is_finite() for x in (km, kwh, kmpl))
            or km <= 0
            or kwh < 0
            or kmpl <= 0
        ):
            return info
        if fuel not in {"petrol", "diesel"} or boundary not in {"battery", "wall"}:
            return info
        f = facts["emissions"]["fuel"]
        wall = kwh
        if boundary == "battery":
            efficiency = Decimal(str(efficiency))
            if not efficiency.is_finite() or not 0 < efficiency <= 1:
                return info
            wall = kwh / efficiency
        factor = f[
            "gasoline_kg_co2_per_us_gallon"
            if fuel == "petrol"
            else "diesel_kg_co2_per_us_gallon"
        ]
        tailpipe = km / kmpl * factor / f["litres_per_us_gallon"]
        grid = wall * facts["emissions"]["grid"]["value_kg_co2_per_kwh"]
        quant = lambda v: format(v.quantize(Decimal(".000001")), "f")
        return info | dict(
            state="available",
            distance_km=str(km),
            wall_kwh=quant(wall),
            fuel_kg_co2=quant(tailpipe),
            grid_kg_co2=quant(grid),
            avoided_kg_co2=quant(tailpipe - grid),
        )
    except (InvalidOperation, TypeError, ValueError):
        return info
