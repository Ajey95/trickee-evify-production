"""Legacy standalone planning has no current supervisor/route authority."""

from typing import Any
from app.services.wait_time_estimator import estimate_wait_window


def choose_charging_option(
    driver: dict[str, Any], order: dict[str, Any]
) -> dict[str, Any]:
    # HTTP charging decisions use guarded_decisions. This legacy helper cannot
    # issue a route/charger action from caller SOC, GPS distance or provider ETA.
    wait_window = estimate_wait_window(
        driver["location"],
        order["restaurant_location"],
        float(order.get("restaurant_wait_min", 0.0)),
    )
    return {
        "chosen_option": "UNAVAILABLE",
        "decision_authorized": False,
        "message": "Current supervised route and charging evidence is required.",
        "selected_charger": None,
        "wait_window": wait_window,
        "delivery_range_needed_km": None,
        "customer_location": order.get(
            "customer_location", order["restaurant_location"]
        ),
        "chargers_at_destination": [],
        "chargers_near_driver": [],
    }
