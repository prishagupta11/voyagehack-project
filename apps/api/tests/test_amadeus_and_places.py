import asyncio
import json

import httpx
import pytest

from app.config import settings
from app.providers import aggregator
from app.providers.aggregator import search_all
from app.providers.amadeus import AmadeusProvider
from app.providers.cache import ProviderCache
from app.providers.currency import convert_to_inr
from app.providers.models import Offer, Price, SearchQuery
from app.providers.places_stays import GooglePlacesStaysProvider
from app.providers.registry import get_enabled_providers
from app.tools import maps
from app.tools.maps_models import GetPlaceDetailsOutput, PlaceSummary, SearchPlacesOutput

RECORDED_FLIGHT_RESPONSE = {
    "data": [
        {
            "id": "1",
            "itineraries": [
                {
                    "duration": "PT2H15M",
                    "segments": [
                        {
                            "departure": {"iataCode": "DEL", "at": "2026-12-20T06:00:00"},
                            "arrival": {"iataCode": "BOM", "at": "2026-12-20T08:15:00"},
                            "carrierCode": "AI",
                            "number": "887",
                        }
                    ],
                }
            ],
            "price": {"currency": "INR", "total": "5420.00", "grandTotal": "5420.00"},
        }
    ]
}

RECORDED_HOTEL_LIST = {"data": [{"hotelId": "HSGOI001", "name": "Beachside Resort"}]}
RECORDED_HOTEL_OFFERS = {
    "data": [
        {
            "available": True,
            "hotel": {"hotelId": "HSGOI001", "name": "Beachside Resort", "cityCode": "GOI"},
            "offers": [{"id": "OFF-1", "price": {"currency": "EUR", "total": "110.00"}}],
        }
    ]
}


def test_amadeus_missing_key_disables_provider_without_crash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "amadeus_client_id", "")
    monkeypatch.setattr(settings, "amadeus_client_secret", "")
    prov = AmadeusProvider()
    assert prov.health()["ok"] is False
    assert prov.health()["reason"] == "missing_credentials"
    assert all(p.name != "amadeus" for p in get_enabled_providers("flights"))
    assert asyncio.run(prov.search("flights", SearchQuery(origin="DEL", destination="BOM"))) == []


def test_amadeus_token_refresh_and_recorded_test_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "amadeus_client_id", "test-id")
    monkeypatch.setattr(settings, "amadeus_client_secret", "test-secret")
    monkeypatch.setattr(settings, "amadeus_env", "test")

    token_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls
        if request.url.path == "/v1/security/oauth2/token":
            token_calls += 1
            return httpx.Response(200, json={"access_token": f"tok-{token_calls}", "expires_in": 1800})
        if request.url.path == "/v2/shopping/flight-offers":
            return httpx.Response(200, json=RECORDED_FLIGHT_RESPONSE)
        if request.url.path == "/v1/reference-data/locations/hotels/by-city":
            return httpx.Response(200, json=RECORDED_HOTEL_LIST)
        if request.url.path == "/v3/shopping/hotel-offers":
            return httpx.Response(200, json=RECORDED_HOTEL_OFFERS)
        return httpx.Response(404)

    prov = AmadeusProvider(transport=httpx.MockTransport(handler))
    aggregator._PROVIDER_BREAKERS.clear()
    cache = ProviderCache()

    # First call fetches token
    r1 = asyncio.run(
        search_all("flights", SearchQuery(origin="DEL", destination="BOM"), providers=[prov], cache=cache)
    )
    assert token_calls == 1
    assert len(r1.offers) == 1
    assert r1.offers[0].is_live is False
    assert r1.offers[0].is_test_data is True
    assert r1.offers[0].duration_minutes == 135

    # Second call reuses cached token
    asyncio.run(
        search_all("hotels", SearchQuery(destination="GOI"), providers=[prov], cache=cache)
    )
    assert token_calls == 1

    # Expired token triggers refresh
    prov._token_expires_at = 0.0
    asyncio.run(
        search_all("flights", SearchQuery(origin="DEL", destination="GOI"), providers=[prov], cache=cache)
    )
    assert token_calls == 2


def test_amadeus_429_maps_to_provider_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "amadeus_client_id", "test-id")
    monkeypatch.setattr(settings, "amadeus_client_secret", "test-secret")
    monkeypatch.setattr(settings, "amadeus_env", "test")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/security/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok-1", "expires_in": 1800})
        return httpx.Response(429, json={"errors": [{"detail": "Too many requests"}]})

    prov = AmadeusProvider(transport=httpx.MockTransport(handler))
    aggregator._PROVIDER_BREAKERS.clear()
    res = asyncio.run(
        search_all("flights", SearchQuery(origin="DEL", destination="BOM"), providers=[prov], cache=ProviderCache())
    )
    assert res.offers == []
    assert len(res.provider_errors) == 1
    assert "429" in res.provider_errors[0].message


def test_google_places_stays_listing_without_price(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "google_maps_api_key", "fake-maps-key")
    monkeypatch.setattr(
        maps,
        "search_places",
        lambda *a, **kw: SearchPlacesOutput(
            places=[PlaceSummary(place_id="p1", name="Taj Fort Aguada", lat=15.5, lng=73.7, rating=4.8, review_count=1200)],
            source="google",
        ),
    )
    monkeypatch.setattr(
        maps,
        "get_place_details",
        lambda pid: GetPlaceDetailsOutput(place_id=pid, rating=4.8, review_count=1200, website="https://tajhotels.com/goa"),
    )

    prov = GooglePlacesStaysProvider()
    aggregator._PROVIDER_BREAKERS.clear()
    res = asyncio.run(
        search_all("hotels", SearchQuery(destination="Goa"), providers=[prov], cache=ProviderCache())
    )
    assert len(res.offers) == 1
    offer = res.offers[0]
    assert offer.kind == "listing"
    assert offer.price is None
    assert offer.rating == 4.8
    assert offer.details["review_count"] == 1200

    # kind="offer" without price must still be rejected
    with pytest.raises(ValueError, match="price is required"):
        Offer(id="x", vertical="hotels", provider="p", kind="offer", price=None)


def test_currency_conversion_only_with_rate_and_timestamp(monkeypatch: pytest.MonkeyPatch) -> None:
    eur = Price(amount="100.00", currency="EUR")
    monkeypatch.setattr(settings, "fx_rates_json", "")
    monkeypatch.setattr(settings, "fx_updated_at", "")
    p1, meta1 = convert_to_inr(eur)
    assert p1 == eur
    assert meta1 == {}

    monkeypatch.setattr(settings, "fx_rates_json", json.dumps({"EUR": "90.0"}))
    monkeypatch.setattr(settings, "fx_updated_at", "2026-12-19T12:00:00Z")
    p2, meta2 = convert_to_inr(eur)
    assert p2 is not None and p2.currency == "INR" and str(p2.amount) == "9000.00"
    assert meta2["original_currency"] == "EUR"
