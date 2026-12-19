import asyncio
from datetime import datetime, timedelta, timezone
import logging

import pytest

from app.config import settings
from app.providers import aggregator
from app.providers.aggregator import search_all
from app.providers.cache import ProviderCache
from app.providers.mock import MockSearchProvider
from app.providers.models import SearchQuery, Vertical
from app.providers.redirects import REDIRECT_TEMPLATES, build_redirect_cards
from app.providers.registry import PROVIDERS, get_enabled_providers, register_provider


class FakeFastProvider:
    name = "fast_live"
    display_name = "Fast Live"
    capabilities: set[Vertical] = {"flights", "hotels"}
    is_live = True

    def __init__(self) -> None:
        self.calls = 0

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict]:
        self.calls += 1
        return [
            {
                "id": "live-1",
                "title": f"Live {vertical} to {query.destination}",
                "price": {"amount": "4900.00", "currency": "INR"},
                "availability": "available",
                "booking_url": "https://example.com/book/live-1",
                "is_live": True,
            }
        ]

    def health(self) -> dict:
        return {"ok": True}


class FakeTimeoutProvider:
    name = "slow_prov"
    display_name = "Slow Prov"
    capabilities: set[Vertical] = {"flights"}
    is_live = True

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict]:
        await asyncio.sleep(1.0)
        return []

    def health(self) -> dict:
        return {"ok": False}


class FakeKeyLeakProvider:
    name = "leaky"
    display_name = "Leaky"
    capabilities: set[Vertical] = {"flights"}
    is_live = True

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict]:
        raise RuntimeError("Upstream failed api_key=SUPER_SECRET_KEY_123")

    def health(self) -> dict:
        return {"ok": False}


class FakeInvalidOffersProvider:
    name = "bad_offers"
    display_name = "Bad Offers"
    capabilities: set[Vertical] = {"flights"}
    is_live = True

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict]:
        now = datetime.now(timezone.utc)
        return [
            {"id": "bad-price", "price": {"amount": "0", "currency": "INR"}},
            {"id": "bad-currency", "price": {"amount": "1000", "currency": "ZZZ"}},
            {
                "id": "bad-times",
                "price": {"amount": "1000", "currency": "INR"},
                "depart_at": now,
                "arrive_at": now - timedelta(hours=1),
            },
            {
                "id": "good-1",
                "title": "Valid Flight",
                "price": {"amount": "3500", "currency": "INR"},
                "availability": "available",
            },
        ]

    def health(self) -> dict:
        return {"ok": True}


def test_partial_timeout_returns_partial_results_and_error_note() -> None:
    aggregator._PROVIDER_BREAKERS.clear()
    cache = ProviderCache()
    fast = FakeFastProvider()
    slow = FakeTimeoutProvider()
    res = asyncio.run(
        search_all(
            "flights",
            SearchQuery(origin="DEL", destination="Goa"),
            providers=[fast, slow],
            cache=cache,
            timeout_seconds=0.05,
        )
    )
    assert len(res.offers) == 1
    assert res.offers[0].id == "live-1"
    assert len(res.provider_errors) == 1
    assert res.provider_errors[0].provider == "slow_prov"
    assert "Timed out" in res.provider_errors[0].message


def test_all_fail_returns_redirect_cards_and_redacts_keys(caplog: pytest.LogCaptureFixture) -> None:
    aggregator._PROVIDER_BREAKERS.clear()
    cache = ProviderCache()
    leaky = FakeKeyLeakProvider()
    with caplog.at_level(logging.INFO):
        res = asyncio.run(
            search_all(
                "flights",
                SearchQuery(origin="Delhi", destination="Manali", depart_date="2026-12-20"),
                providers=[leaky],
                cache=cache,
                timeout_seconds=0.5,
            )
        )
    assert res.offers == []
    assert len(res.provider_errors) == 1
    assert "SUPER_SECRET_KEY_123" not in res.provider_errors[0].message
    assert "SUPER_SECRET_KEY_123" not in caplog.text
    assert len(res.redirect_cards) >= 1
    assert res.redirect_cards[0].title == "Check price on Google Flights"
    assert "Manali" in res.redirect_cards[0].url


def test_invalid_offers_dropped_counted_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    aggregator._PROVIDER_BREAKERS.clear()
    cache = ProviderCache()
    with caplog.at_level(logging.WARNING):
        res = asyncio.run(
            search_all(
                "flights",
                SearchQuery(origin="DEL", destination="GOI"),
                providers=[FakeInvalidOffersProvider()],
                cache=cache,
            )
        )
    assert res.dropped_invalid == 3
    assert len(res.offers) == 1
    assert res.offers[0].id == "good-1"
    assert "Dropped 3 invalid offers" in caplog.text


def test_cache_hit_and_refresh_bypass_and_stale() -> None:
    aggregator._PROVIDER_BREAKERS.clear()
    cache = ProviderCache(ttl_seconds=300.0)
    fast = FakeFastProvider()
    q = SearchQuery(origin="DEL", destination="Goa")

    r1 = asyncio.run(search_all("flights", q, providers=[fast], cache=cache))
    assert fast.calls == 1
    assert r1.cache_hit is False

    r2 = asyncio.run(search_all("flights", q, providers=[fast], cache=cache))
    assert fast.calls == 1
    assert r2.cache_hit is True
    assert r2.stale is False

    r3 = asyncio.run(
        search_all("flights", q.model_copy(update={"refresh": True}), providers=[fast], cache=cache)
    )
    assert fast.calls == 2
    assert r3.cache_hit is False

    # Stale marking when fetched_at is older than TTL
    key = next(iter(cache._store))
    stored_at, cached_res = cache._store[key]
    cache._store[key] = (
        stored_at,
        cached_res.model_copy(update={"fetched_at": datetime.now(timezone.utc) - timedelta(minutes=10)}),
    )
    r4 = asyncio.run(search_all("flights", q, providers=[fast], cache=cache))
    assert r4.cache_hit is True
    assert r4.stale is True


def test_mock_provider_gating_and_redirect_templates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "demo_mode", False)
    monkeypatch.setattr(settings, "enabled_providers", "")
    assert all(p.name != "mock" for p in get_enabled_providers("flights"))

    monkeypatch.setattr(settings, "demo_mode", True)
    mock_provs = get_enabled_providers("flights")
    assert any(p.name == "mock" and p.is_live is False for p in mock_provs)

    res = asyncio.run(
        search_all("buses", SearchQuery(origin="Delhi", destination="Manali"), providers=[MockSearchProvider()], cache=ProviderCache())
    )
    assert len(res.offers) == 1
    assert res.offers[0].is_live is False
    assert res.offers[0].booking_url is None

    # Unverified redirect templates remain disabled
    assert REDIRECT_TEMPLATES["makemytrip"]["verified"] is False
    assert build_redirect_cards("buses", SearchQuery(destination="Manali")) == []

    # One-line registry addition
    custom = FakeFastProvider()
    register_provider(custom)
    try:
        assert "fast_live" in PROVIDERS
    finally:
        PROVIDERS.pop("fast_live", None)
