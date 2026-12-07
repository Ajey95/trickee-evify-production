import time
from unittest.mock import Mock

import httpx
import pytest

from app.config import Settings
from app.services import charging_price_lookup
from app.services.external_context import ExternalContextService


LAT = 9.99
LNG = 76.30
PLACE_ID = "ExampleStation1"
NAME = "Example Charge Hub"
ADDRESS = "7 Lake Road, Kochi"


def place(*, place_id=PLACE_ID, latitude=LAT, name=NAME):
    return {
        "id": place_id,
        "displayName": {"text": name},
        "formattedAddress": ADDRESS,
        "location": {"latitude": latitude, "longitude": LNG},
        "types": ["electric_vehicle_charging_station"],
        "priceLevel": "PRICE_LEVEL_INEXPENSIVE",
        "priceRange": {"startPrice": {"currencyCode": "INR", "units": "18"}},
    }


@pytest.fixture
def google(monkeypatch):
    settings = Settings(
        charging_google_search_enabled=True,
        google_maps_api_key=None,
        google_places_api_key="test-places",
        gemini_api_key="test-gemini",
        external_context_redis_cache_enabled=False,
    )
    service = ExternalContextService()
    service.settings = settings
    monkeypatch.setattr(charging_price_lookup, "external_context", service)
    places = [place()]
    requests = []
    options = {}

    def send(request):
        requests.append(request)
        if request.url.host != "places.googleapis.com":
            pytest.fail(f"Unexpected external request to {request.url.host}")
        if options.get("timeout"):
            raise httpx.ReadTimeout("private-provider-body")
        if options.get("oversized"):
            return httpx.Response(200, content=b" " * 70_000)
        return httpx.Response(200, json={"places": places})

    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(send), **kwargs))
    return service, places, requests, options


def lookup(**overrides):
    return charging_price_lookup.lookup_charging_price(**{
        "latitude": LAT,
        "longitude": LNG,
        **overrides,
    })


def assert_unavailable(result):
    assert result["status"] == "unavailable"
    assert result["source"] == "google_search"
    assert result["ledger_eligible"] is False
    assert result["reason"]
    for field in ("unit_price_per_kwh", "session_fee", "currency", "source_url",
                  "source_checked_on", "source_quote", "google_search_html"):
        assert result[field] is None


def test_verified_selection_returns_location_without_a_price_or_search_request(google):
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert "reviewed tariff" in result["reason"]
    assert result["location"] == {
        "latitude": LAT,
        "longitude": LNG,
        "area": ADDRESS,
        "station_name": NAME,
        "place_id": PLACE_ID,
        "maps_url": "https://www.google.com/maps/search/?api=1&query=9.99%2C76.3&query_place_id=ExampleStation1",
    }
    request, = google[2]
    assert "places.id" in request.headers["X-Goog-FieldMask"]
    assert "places.formattedAddress" in request.headers["X-Goog-FieldMask"]
    assert "price" not in request.headers["X-Goog-FieldMask"].lower()


def test_missing_gemini_key_does_not_prevent_station_discovery(google):
    google[0].settings.gemini_api_key = None
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert result["location"]["place_id"] == PLACE_ID
    assert len(google[2]) == 1


def test_disabled_discovery_does_not_contact_any_provider(google):
    google[0].settings.charging_google_search_enabled = False
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert "disabled" in result["reason"]
    assert not google[2]


def test_missing_places_key_returns_unavailable_without_networking(google):
    google[0].settings.google_places_api_key = None
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert "Places" in result["reason"]
    assert not google[2]


def test_gps_alone_cannot_identify_a_home_charge_next_to_a_public_charger(google):
    google[1][:] = [place(latitude=LAT + 0.00009)]
    result = lookup()
    assert_unavailable(result)
    assert result["location"]["place_id"] is None
    assert not google[2]


def test_exact_driver_provided_name_can_identify_one_station(google):
    result = lookup(station_name="  example charge hub ")
    assert_unavailable(result)
    assert result["location"]["place_id"] == PLACE_ID


def test_two_stations_with_same_name_require_an_explicit_place_id(google):
    google[1].append(place(place_id="ExampleStation2", latitude=LAT + 0.00018))
    assert lookup(station_name=NAME)["location"]["place_id"] is None
    assert lookup(station_place_id=PLACE_ID, station_name=NAME)["location"]["place_id"] == PLACE_ID


@pytest.mark.parametrize("identity", [
    {"station_place_id": "UnknownPlace"},
    {"station_name": "Example Charge"},
    {"station_place_id": PLACE_ID, "station_name": "Other Charge Hub"},
])
def test_unknown_or_conflicting_station_evidence_does_not_fall_back_to_nearest(google, identity):
    result = lookup(**identity)
    assert_unavailable(result)
    assert result["location"]["place_id"] is None


def test_selected_station_outside_the_search_radius_is_not_verified(google):
    google[1][:] = [place(latitude=LAT + 0.002)]
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert result["location"]["place_id"] is None


def test_places_without_display_name_keep_it_missing_for_investigation(google):
    google[1][0].pop("displayName")
    assert google[0].nearest_chargers(LAT, LNG)[0]["name"] == "EV charging station"
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert result["location"]["station_name"] is None
    assert result["location"]["place_id"] == PLACE_ID
    assert result["location"]["maps_url"]


def test_legacy_or_synthetic_discovery_cannot_verify_a_station(google, monkeypatch):
    def fallback(*args, **kwargs):
        common = {"name": NAME, "place_id": PLACE_ID, "lat": LAT, "lng": LNG}
        return [{**common, "source": "fallback"}, {**common, "source": "google_places"}]

    monkeypatch.setattr(google[0], "nearest_chargers", fallback)
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert result["location"]["place_id"] is None
    assert not google[2]


@pytest.fixture
def short_uptime(monkeypatch):
    clock = Mock(wraps=time)
    clock.monotonic.return_value = 10.0
    monkeypatch.setattr("app.services.external_context.time", clock)
    return clock


def test_nearest_chargers_fetches_on_cache_miss_early_in_host_uptime(google, short_uptime):
    service, _, requests, _ = google
    assert service.nearest_chargers(LAT, LNG)[0]["name"] == NAME
    assert len(requests) == 1


def test_nearest_chargers_reuses_a_cached_empty_result(google, short_uptime, monkeypatch):
    service = google[0]
    fetch = Mock(return_value=[])
    monkeypatch.setattr(service, "_fetch_chargers", fetch)
    assert service.nearest_chargers(LAT, LNG) == []
    short_uptime.monotonic.return_value = 20.0
    assert service.nearest_chargers(LAT, LNG) == []
    fetch.assert_called_once_with(LAT, LNG, 500)


def test_station_lookup_ignores_existing_places_cache(google):
    service, places, requests, _ = google
    assert service.nearest_chargers(LAT, LNG, radius_m=150)
    places.clear()
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert result["location"]["place_id"] is None
    assert [request.url.host for request in requests] == ["places.googleapis.com", "places.googleapis.com"]


def test_station_lookup_uses_existing_google_quota(google):
    google[0].settings.google_external_daily_limit = 1
    assert lookup(station_place_id=PLACE_ID)["location"]["place_id"] == PLACE_ID
    assert lookup(station_place_id=PLACE_ID)["location"]["place_id"] is None
    assert len(google[2]) == 1


@pytest.mark.parametrize("options", ["timeout", "oversized"])
def test_places_failures_return_safe_reasons(google, caplog, options):
    google[3][options] = True
    result = lookup(station_place_id=PLACE_ID)
    assert_unavailable(result)
    assert result["location"]["place_id"] is None
    assert "timed out" in result["reason"] if options == "timeout" else "unavailable" in result["reason"]
    assert "private-provider-body" not in str(result)
    assert "private-provider-body" not in caplog.text
