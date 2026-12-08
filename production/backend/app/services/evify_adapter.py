from __future__ import annotations



import re

import math

from datetime import datetime, timezone

from typing import Any





CAN_ALIASES = {

    "soc": ["Battery SOC", "SOC", "soc", "BatteryPercentage"],

    "soh": ["SOH", "soH", "soh"],

    "battery_voltage": ["Battery Voltage", "battVoltage", "BatteryVoltage", "battery_voltage"],

    "current": ["Battery Current", "BatteryCurrent", "battCurrent", "current"],

    "mcu_dc_current": ["MCU DC Current", "mcuDcCurrent"],

    "mcu_speed": ["MCU Speed", "mcuSpeed", "vehicle_speed"],

    "temp_max": ["Max Temperature", "maxTemp", "maximum_temperature", "MaxCellTemp"],

    "cycle_count": ["BatteryCycle", "cycleCount", "bms_chargingcycles"],

    "cell_min_mv": ["CellVoltage_Min", "minCellVoltage"],

    "cell_max_mv": ["CellVoltage_Max", "maxCellVoltage"],

    "cell_imbalance_mv": ["cellvoltage_mismatch", "cell_voltage_mismatch", "CellVoltageMismatch"],

    "wh_throughput": ["Wh Throughput", "Throughput", "battEnergy", "throughput"],

    "charge_plug": ["ChargePlugStatus", "chargePlugStatus", "charge_plug_status"],

    "charge_status": ["Battery Charge Status"],

    "regen_status": ["MCU Regen Status", "regen_status"],

    "throttle_status": ["MCU Throttle Status", "throttle_status"],

}





def parse_number(value: Any, default: float = 0.0) -> float:

    if value is None:

        return default

    if isinstance(value, bool):

        return float(value)

    if isinstance(value, int | float):

        return float(value)

    text = str(value).strip()

    if not text:

        return default

    match = re.search(r"-?\d+(?:\.\d+)?", text)

    return float(match.group(0)) if match else default





def parse_bool(value: Any) -> bool:

    if isinstance(value, bool):

        return value

    if isinstance(value, int | float):

        return bool(value)

    text = str(value).strip().lower()

    return text in {"1", "true", "yes", "on", "charging"}





def parse_time(value: Any) -> datetime:

    if isinstance(value, datetime):

        return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value

    if isinstance(value, dict):

        value = value.get("$date") or value.get("date") or value.get("value")

    if not value:

        raise ValueError("A valid source event timestamp is required")

    try:

        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

    except ValueError as exc:

        raise ValueError("Invalid source event timestamp") from exc

    return parsed.astimezone(timezone.utc).replace(tzinfo=None) if parsed.tzinfo else parsed





def observed_number(value: Any) -> float | None:

    if value is None or isinstance(value, bool):

        return None

    if isinstance(value, str):

        match = re.fullmatch(r"\s*([-+]?\d+(?:\.\d+)?)\s*(?:[A-Za-z°/%][A-Za-z0-9°/% ._-]*)?\s*", value)

        if not match:

            return None

        value = match.group(1)

    try:

        number = float(value)

    except (ValueError, TypeError, OverflowError):

        return None

    return number if math.isfinite(number) else None





def unit_number(value, allowed_units):
    if isinstance(value, str):
        match = re.fullmatch(r"\s*([-+]?\d+(?:\.\d+)?)\s*(.*?)\s*", value)
        if not match or match.group(2).lower() not in allowed_units:
            return None
    return observed_number(value)


def observed_bool(value: Any) -> bool | None:

    if value is True or value == 1 or str(value).strip().lower() in {"1", "true", "yes", "on", "charging"}:

        return True

    if value is False or value == 0 or str(value).strip().lower() in {"false", "no", "off", "0"}:

        return False

    return None





def _can_dict(payload: dict[str, Any]) -> dict[str, Any]:

    can_data = payload.get("CanData") or payload.get("canData") or []

    if isinstance(can_data, dict):

        return can_data

    can: dict[str, Any] = {}

    for item in can_data:

        if isinstance(item, dict):

            field = item.get("field") or item.get("name") or item.get("Name") or item.get("key")

            if field:

                can[str(field)] = item.get("value") if "value" in item else item.get("Value")

    return can





def _first(payload: dict[str, Any], can: dict[str, Any], aliases: list[str], default: Any = None) -> Any:

    for alias in aliases:

        if alias in payload:

            return payload[alias]

        if alias in can:

            return can[alias]

    return default





def _selected_current(payload: dict[str, Any], can: dict[str, Any]) -> float | None:

    for key in ("current", "mcu_dc_current"):

        current = unit_number(_first(payload, can, CAN_ALIASES[key]), {"", "a"})

        if current is not None and abs(current) <= 150:

            return current

    return None





def _selected_speed(payload: dict[str, Any], can: dict[str, Any]) -> float | None:

    direct = unit_number(_first(payload, can, ["Speed", "speed"]), {"", "km/h", "kmph", "kph"})

    return direct if direct is not None else unit_number(_first(payload, can, CAN_ALIASES["mcu_speed"]), {"", "km/h", "kmph", "kph"})





def _selected_temp_max(payload: dict[str, Any], can: dict[str, Any]) -> float | None:

    values = [unit_number(_first(payload, can, CAN_ALIASES["temp_max"]), {"", "c", "\u00b0c"})]

    values += [unit_number(value, {"", "c", "\u00b0c"}) for key, value in {**can, **payload}.items()

               if str(key).lower().startswith("cell_temperature")]

    valid = [value for value in values if value is not None and -60 <= value <= 150]

    return max(valid) if valid else None





def normalize_evify_payload(payload: dict[str, Any]) -> dict[str, Any]:

    """Preserve unknown signals; callers validate core fields before writes."""

    can = _can_dict(payload)

    units = {"battery_voltage": {"", "v"}, "soc": {"", "%"}, "soh": {"", "%"}}
    number = lambda key: unit_number(_first(payload, can, CAN_ALIASES[key]), units[key]) if key in units else observed_number(_first(payload, can, CAN_ALIASES[key]))

    cell_min, cell_max = number("cell_min_mv"), number("cell_max_mv")

    if cell_min is not None and 0 < cell_min < 10:

        cell_min *= 1000

    if cell_max is not None and 0 < cell_max < 10:

        cell_max *= 1000

    imbalance = number("cell_imbalance_mv")

    if imbalance is None and cell_min is not None and cell_max is not None:

        imbalance = abs(cell_max - cell_min)

    cycle_count = number("cycle_count")

    row = {

        "vehicle_code": payload.get("RegNo") or payload.get("VehicleId") or payload.get("vehicle_id") or payload.get("vehicleCode"),

        "driver_code": payload.get("driverID") or payload.get("driver_id") or payload.get("driverCode"),

        "recorded_at": parse_time(payload.get("eventTime") or payload.get("event_time") or payload.get("DateTimeOfLog") or payload.get("time")),

        "soc": number("soc"), "soh": number("soh"),

        "battery_voltage": number("battery_voltage"), "current": _selected_current(payload, can),

        "speed": _selected_speed(payload, can), "temp_max": _selected_temp_max(payload, can),

        "cycle_count": int(cycle_count) if cycle_count is not None and cycle_count >= 0 and cycle_count.is_integer() else None,

        "charge_plug": observed_bool(_first(payload, can, CAN_ALIASES["charge_plug"])),

        "ignition_on": observed_bool(_first(payload, can, ["IgnitionOn", "ignition_on"])),

        "regen_status": observed_bool(_first(payload, can, CAN_ALIASES["regen_status"])),

        "throttle_status": observed_bool(_first(payload, can, CAN_ALIASES["throttle_status"])),

        "cell_imbalance_mv": imbalance, "wh_throughput": number("wh_throughput"),

        "lat": observed_number(_first(payload, can, ["Latitude", "latitude"])),

        "lng": observed_number(_first(payload, can, ["Longitude", "longitude"])),

    }

    if row["lat"] == 0 and row["lng"] == 0:
        row["lat"], row["lng"] = None, None
    signals = [key for key in row if key not in {"vehicle_code", "driver_code", "recorded_at", "lat", "lng"}]

    bms_observed_at = None
    if payload.get("bms_observed_at") is not None:
        try:
            bms_observed_at = parse_time(payload["bms_observed_at"]).isoformat()+"Z"
        except (ValueError, TypeError):
            pass
    row["input_quality"] = {"bms_observed_at": bms_observed_at,

        "version": 1, "source": "evify",
        "current_source": "pack" if unit_number(_first(payload, can, CAN_ALIASES["current"]), {"", "a"}) is not None and abs(unit_number(_first(payload, can, CAN_ALIASES["current"]), {"", "a"})) <= 150 else "mcu_dc",
        "bms_fault_active": observed_bool(payload.get("bms_fault_active")),
        "observed_fields": [key for key in signals if row[key] is not None],

        "missing_fields": [key for key in signals if row[key] is None],

    }

    return row





def validate_core_inputs(payload: dict[str, Any]) -> dict[str, Any]:

    from fastapi import HTTPException

    try:

        row = normalize_evify_payload(payload)

    except (ValueError, TypeError) as exc:

        raise HTTPException(422, detail=str(exc)) from exc

    from app.config import get_settings
    from datetime import timedelta
    if row["recorded_at"] > datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(seconds=get_settings().supervisor_clock_skew_seconds):
        raise HTTPException(422, detail={"reason": "future_source_timestamp"})
    limits = {"soc": (0, 100), "soh": (0, 100), "battery_voltage": (0.001, 2000),

              "current": (-150, 150), "speed": (0, 180), "temp_max": (-60, 150)}

    invalid = [key for key, (low, high) in limits.items() if row[key] is None or not low <= row[key] <= high]

    if invalid:

        raise HTTPException(422, detail={"reason": "missing_or_invalid_core_signals", "fields": invalid})

    return row
