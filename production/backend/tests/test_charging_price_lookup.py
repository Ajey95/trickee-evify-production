import json
from datetime import datetime, timezone

import httpx
import pytest

from app.config import Settings
from app.services import charging_price_lookup
from app.services.external_context import ExternalContextService


LAT = 9.99
LNG = 76.30
QUOTE = "Example Charge Hub, 7 Lake Road, Kochi: ₹18.50 per kWh and INR 5 per session."
SOURCE = "https://example.org/kochi/charge-hub/rates"
SUGGESTIONS = '<div><a href="https://www.google.com/search?q=charge+hub">Google Search</a></div>'


def place(*, place_id="ExampleStation1", latitude=LAT, name="Example Charge Hub"):
    return {
        "id": place_id,
        "displayName": {"text": name},
        "formattedAddress": "7 Lake Road, Kochi",
        "location": {"latitude": latitude, "longitude": LNG},
        "types": ["electric_vehicle_charging_station"],
        "priceLevel": "PRICE_LEVEL_INEXPENSIVE",
    }


def candidate(quote=QUOTE, *, source=SOURCE, suggestions=SUGGESTIONS):
    return {
        "finishReason": "STOP",
        "content": {"parts": [{"text": quote}]},
        "groundingMetadata": {
            "webSearchQueries": ["Example Charge Hub Kochi current tariff"],
            "searchEntryPoint": {"renderedContent": suggestions},
            "groundingChunks": [{"web": {"uri": source, "title": "example.org"}}],
            "groundingSupports": [{
                "segment": {"endIndex": len(quote.encode()), "text": quote},
                "groundingChunkIndices": [0],
            }],
        },
    }


@pytest.fixture
def google(monkeypatch):
    settings = Settings(
        google_maps_api_key=None,
        google_places_api_key="test-places",
        gemini_api_key="test-gemini",
        external_context_redis_cache_enabled=False,
    )
    service = ExternalContextService()
    service.settings = settings
    places = [place()]
    content = {"candidate": candidate()}
    requests = []

    def send(request):
        requests.append(request)
        if request.url.host == "places.googleapis.com":
            return httpx.Response(200, json={"places": places})
        assert request.url.host == "generativelanguage.googleapis.com"
        if content.get("timeout"):
            raise httpx.ReadTimeout("private-provider-body")
        return httpx.Response(200, json={"candidates": [content["candidate"]]})

    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(send), **kwargs))
    return settings, service, places, content, requests


def lookup(google, monkeypatch, **overrides):
    settings, service, *_ = google
    settings.charging_google_search_enabled = overrides.pop("enabled", True)
    monkeypatch.setattr(charging_price_lookup, "external_context", service)
    return charging_price_lookup.lookup_charging_price(**{"latitude": LAT, "longitude": LNG, **overrides})


def test_grounded_site_quote_establishes_exact_rate_fee_source_and_location(google, monkeypatch):
    result = lookup(google, monkeypatch)
    assert result == {
        "status": "available",
        "source": "google_search",
        "ledger_eligible": True,
        "unit_price_per_kwh": 18.50,
        "session_fee": 5,
        "currency": "INR",
        "source_url": SOURCE,
        "source_checked_on": datetime.now(timezone.utc).date().isoformat(),
        "source_quote": QUOTE,
        "reason": None,
        "location": {
            "latitude": LAT,
            "longitude": LNG,
            "area": "7 Lake Road, Kochi",
            "station_name": "Example Charge Hub",
            "place_id": "ExampleStation1",
            "maps_url": "https://www.google.com/maps/search/?api=1&query=9.99%2C76.3&query_place_id=ExampleStation1",
        },
        "google_search_html": SUGGESTIONS,
    }
    places_request, search_request = google[-1]
    assert "places.id" in places_request.headers["X-Goog-FieldMask"]
    assert "places.formattedAddress" in places_request.headers["X-Goog-FieldMask"]
    assert search_request.headers["X-Goog-Api-Key"] == "test-gemini"
    assert "test-gemini" not in str(search_request.url)
    payload = json.loads(search_request.content)
    assert payload["tools"] == [{"googleSearch": {}}]
    assert payload["generationConfig"] == {"maxOutputTokens": 1024}
    station_data = json.loads(payload["contents"][0]["parts"][0]["text"])
    assert station_data["station"] == "Example Charge Hub"
    assert "latitude" not in station_data and "longitude" not in station_data


def test_reported_zero_is_available(google, monkeypatch):
    google[3]["candidate"] = candidate("Example Charge Hub, 7 Lake Road, Kochi: INR 0/kWh. No session fee.")
    result = lookup(google, monkeypatch)
    assert (result["status"], result["unit_price_per_kwh"], result["session_fee"]) == ("available", 0, 0)


@pytest.mark.parametrize(("setting", "reason"), [
    ("google_places_api_key", "Places"),
    ("gemini_api_key", "Search"),
])
def test_missing_credentials_disable_discovery(google, monkeypatch, setting, reason):
    setattr(google[0], setting, None)
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert result["unit_price_per_kwh"] is None
    assert reason in result["reason"]
    assert google[-1] == []


def test_search_integration_requires_explicit_enablement(google, monkeypatch):
    result = lookup(google, monkeypatch, enabled=False)
    assert result["status"] == "unavailable"
    assert result["ledger_eligible"] is False
    assert "disabled" in result["reason"]
    assert google[-1] == []


def test_a_public_station_near_home_does_not_supply_a_rate(google, monkeypatch):
    google[2][:] = [place(latitude=LAT + 0.0005)]
    assert lookup(google, monkeypatch)["status"] == "unavailable"
    assert len(google[-1]) == 1


def test_ambiguous_locations_require_a_matching_explicit_place(google, monkeypatch):
    google[2].append(place(place_id="ExampleStation2", latitude=LAT + 0.00018, name="Other Charging Hub"))
    assert lookup(google, monkeypatch)["status"] == "unavailable"
    assert lookup(google, monkeypatch, station_place_id="ExampleStation1")["status"] == "available"


def test_unknown_explicit_station_cannot_fall_through_to_nearest_result(google, monkeypatch):
    result = lookup(google, monkeypatch, station_place_id="UnknownPlace")
    assert result["status"] == "unavailable"
    assert len(google[-1]) == 1


def test_fallback_charger_never_supplies_a_tariff(google, monkeypatch):
    def fallback(*args, **kwargs):
        return [{"name": "Synthetic", "lat": LAT, "lng": LNG, "source": "fallback"}]

    monkeypatch.setattr(google[1], "nearest_chargers", fallback)
    assert lookup(google, monkeypatch)["status"] == "unavailable"
    assert google[-1] == []


@pytest.mark.parametrize("suffix", [
    "₹18.50 per kW and INR 5 per session.",
    "₹18.50 per minute and INR 5 per session.",
    "$18.50 per kWh and USD 5 per session.",
    "₹18.50 per kWh and USD 5 per session.",
    "₹18–20 per kWh and INR 5 per session.",
    "18–₹20 per kWh and INR 5 per session.",
    "from ₹18.50 per kWh and INR 5 per session.",
    "₹18.50 per kWh plus GST and INR 5 per session.",
    "₹18.50 per kWh excludes tax and has INR 5 per session.",
    "₹18.50 per kWh and an unknown session fee.",
    "₹18.50 per kWh and no session fee, plus INR 15 per hour parking.",
    "₹18.50 per kWh with INR 5 per session and an idle fee.",
    "₹999999999 per kWh and INR 5 per session.",
    "₹-18.50 per kWh and INR 5 per session.",
    "₹18.50 per kWh or ₹16 per kWh for members, and INR 5 per session.",
])
def test_rejects_ambiguous_or_unsupported_tariff_evidence(google, monkeypatch, suffix):
    google[3]["candidate"] = candidate(f"Example Charge Hub, 7 Lake Road, Kochi: {suffix}")
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert result["session_fee"] is None


@pytest.mark.parametrize("quote", [
    "Other Charge Hub, 7 Lake Road, Kochi: ₹18.50 per kWh and INR 5 per session.",
    "Example Charge Hub, 72 Lake Road, Kochi: ₹18.50 per kWh and INR 5 per session.",
])
def test_rejects_evidence_about_another_station(google, monkeypatch, quote):
    google[3]["candidate"] = candidate(quote)
    assert lookup(google, monkeypatch)["status"] == "unavailable"


@pytest.mark.parametrize("alter", [
    lambda metadata: metadata.pop("groundingSupports"),
    lambda metadata: metadata["groundingSupports"][0].update({"groundingChunkIndices": [1]}),
    lambda metadata: metadata["groundingSupports"][0]["segment"].update({"text": QUOTE.replace("18.50", "98.50")}),
    lambda metadata: metadata["groundingSupports"][0]["segment"].update({"endIndex": QUOTE.index("₹")}),
    lambda metadata: metadata.pop("webSearchQueries"),
    lambda metadata: metadata.update({"webSearchQueries": "not-a-list"}),
    lambda metadata: metadata["groundingSupports"][0].update({"groundingChunkIndices": {"0": 0}}),
    lambda metadata: metadata.pop("searchEntryPoint"),
])
def test_rejects_missing_grounding_source_and_quote_mismatches(google, monkeypatch, alter):
    alter(google[3]["candidate"]["groundingMetadata"])
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert result["source_url"] is None


@pytest.mark.parametrize("source", [
    "javascript:alert(1)",
    "https://example.org@127.0.0.1/tariff",
    "https://localhost.local/tariff",
    "https://127.0.0.1.nip.io/tariff\\@example.org",
])
def test_rejects_unsafe_source_links(google, monkeypatch, source):
    google[3]["candidate"] = candidate(source=source)
    assert lookup(google, monkeypatch)["status"] == "unavailable"


@pytest.mark.parametrize("html", [
    "<script>alert(document.domain)</script>",
    '<a href="javascript:alert(1)">Search</a>',
    '<img src="https://example.org/track" onerror="alert(1)">',
    SUGGESTIONS + '<style>.container{background-image:image("https://example.org/track")}</style>',
    SUGGESTIONS + "x" * 200_000,
    SUGGESTIONS + "x" * 500_000,
], ids=["script", "javascript-link", "tracking-image", "css-image", "oversized-html", "oversized-response"])
def test_rejects_active_or_unbounded_attribution_html(google, monkeypatch, html):
    google[3]["candidate"] = candidate(suggestions=html)
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert result["google_search_html"] is None


def test_google_quota_is_shared_by_places_and_search(google, monkeypatch):
    google[0].google_external_daily_limit = 1
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert "quota" in result["reason"]
    assert len(google[-1]) == 1


def test_fresh_finance_discovery_ignores_existing_places_cache(google, monkeypatch):
    _, service, places, _, requests = google
    assert service.nearest_chargers(LAT, LNG, radius_m=150)
    places.clear()
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert result["ledger_eligible"] is False
    assert [request.url.host for request in requests] == ["places.googleapis.com", "places.googleapis.com"]


def test_search_timeout_returns_a_safe_reason(google, monkeypatch, caplog):
    google[3]["timeout"] = True
    result = lookup(google, monkeypatch)
    assert result["status"] == "unavailable"
    assert "timed out" in result["reason"]
    assert "private-provider-body" not in str(result)
    assert "private-provider-body" not in caplog.text
