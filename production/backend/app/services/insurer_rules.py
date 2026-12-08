"""Save-time and runtime semantics for supplied insurer rules."""

from decimal import Decimal, ROUND_HALF_UP
from math import isfinite
from app.services.finance_metrics import SLOTS

FINANCE_METRICS = set(SLOTS) - {
    "battery_risk",
    "archetype",
    "archetype_confidence",
    "last_location",
}
DRIVING_METRICS = {"harsh_events_per_moving_hour"}


def normalized(rules):
    from app.routers.finance import InsurerRules

    try:
        return InsurerRules.model_validate(rules).model_dump(mode="python")
    except (ValueError, TypeError):
        return None


def supported(rules, purpose):
    from app.routers.finance import InsurerRules
    from pydantic import ValidationError

    try:
        r = InsurerRules.model_validate(rules)
    except (ValueError, TypeError, ValidationError):
        return False
    allowed = DRIVING_METRICS if purpose == "driving_behaviour" else FINANCE_METRICS
    return (
        r.purpose == purpose
        and all(c.metric in allowed and isfinite(c.threshold) for c in r.conditions)
        and (
            purpose != "driving_behaviour"
            or (r.require_verified_driver and r.min_moving_seconds >= 60)
        )
    )


def quote(premium, multiplier):
    return (Decimal(str(premium)) * Decimal(str(multiplier))).quantize(
        Decimal(".01"), rounding=ROUND_HALF_UP
    )
