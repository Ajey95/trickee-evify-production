from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from urllib.parse import urlencode

import httpx

from app.services.external_context import external_context
from app.services.geo import haversine_km


_STATION_SEARCH_RADIUS_M = 150
_PLACE_ID = re.compile(r"[A-Za-z0-9_-]{1,256}\Z")
_REVIEWED_TARIFF_REASON = "Google Places cannot verify a current operator tariff. Use a reviewed tariff or enter the amount."


def _text(value: object, limit: int) -> str | None:
    if not isinstance(value, str) or len(value) > limit:
        return None
    value = value.strip()
    if not value or any(unicodedata.category(char)[0] == "C" or char in "<>" for char in value):
        return None
    return value


def _coordinates(latitude: object, longitude: object) -> tuple[float, float]:
    if any(isinstance(value, bool) or not isinstance(value, (int, float, Decimal)) for value in (latitude, longitude)):
        raise ValueError("Invalid GPS coordinates")
    lat, lng = float(latitude), float(longitude)
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValueError("Invalid GPS coordinates")
    return lat, lng


def _matching_station(
    chargers: list[dict], latitude: float, longitude: float, place_id: str | None, station_name: str | None,
) -> dict | None:
    matches = []
    for charger in chargers:
        candidate_id = charger.get("place_id")
        if charger.get("source") != "google_places_new" or not isinstance(candidate_id, str):
            continue
        if not _PLACE_ID.fullmatch(candidate_id) or (place_id and candidate_id != place_id):
            continue
        name = _text(charger.get("name"), 160)
        if station_name and (not name or name.casefold() != station_name.casefold()):
            continue
        try:
            lat, lng = _coordinates(charger.get("lat"), charger.get("lng"))
        except (TypeError, ValueError, OverflowError):
            continue
        if haversine_km(latitude, longitude, lat, lng) * 1_000 <= _STATION_SEARCH_RADIUS_M:
            matches.append(charger)
    return matches[0] if len(matches) == 1 else None


def lookup_charging_price(*, latitude, longitude, station_place_id=None, station_name=None) -> dict:
    """Resolve an explicitly selected public station for source investigation."""
    result = {
        "status": "unavailable",
        "source": "google_search",
        "ledger_eligible": False,
        "unit_price_per_kwh": None,
        "session_fee": None,
        "currency": None,
        "source_url": None,
        "source_checked_on": None,
        "source_quote": None,
        "reason": _REVIEWED_TARIFF_REASON,
        "location": {
            "latitude": None,
            "longitude": None,
            "area": None,
            "station_name": None,
            "place_id": None,
            "maps_url": None,
        },
        "google_search_html": None,
    }
    try:
        lat, lng = _coordinates(latitude, longitude)
    except (TypeError, ValueError, OverflowError):
        return {**result, "reason": "Charging location is missing or invalid."}
    result["location"].update(latitude=lat, longitude=lng)
    settings = external_context.settings
    if not settings.charging_google_search_enabled:
        return {**result, "reason": "Google station discovery is disabled. Use a reviewed tariff or enter the amount."}
    if station_place_id is None and station_name is None:
        return {**result, "reason": "Select the charging station explicitly or use a reviewed tariff."}
    if station_place_id is not None and (not isinstance(station_place_id, str) or not _PLACE_ID.fullmatch(station_place_id)):
        return {**result, "reason": "The selected charging station has an invalid place ID."}
    selected_name = _text(station_name, 160)
    if station_name is not None and selected_name is None:
        return {**result, "reason": "The selected charging station has an invalid name."}
    if not (settings.google_places_api_key or settings.google_maps_api_key):
        return {**result, "reason": "Google Places station discovery is unconfigured. Use a reviewed tariff or enter the amount."}

    try:
        chargers = external_context.nearest_chargers(
            lat, lng, radius_m=_STATION_SEARCH_RADIUS_M, verified_for_pricing=True,
        )
        station = _matching_station(chargers, lat, lng, station_place_id, selected_name)
    except httpx.TimeoutException:
        return {**result, "reason": "Google Places station discovery timed out."}
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, OverflowError, RecursionError):
        return {**result, "reason": "Google Places station discovery is temporarily unavailable."}
    if station is None:
        return {**result, "reason": "Google Places could not verify the selected station. Use a reviewed tariff or enter the amount."}

    place_id = station["place_id"]
    map_query = urlencode({"api": 1, "query": f"{lat},{lng}", "query_place_id": place_id})
    result["location"].update(
        area=_text(station.get("address"), 240),
        station_name=_text(station.get("name"), 160),
        place_id=place_id,
        maps_url=f"https://www.google.com/maps/search/?{map_query}",
    )
    return result
