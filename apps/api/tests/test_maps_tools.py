import httpx
import pytest

from app.config import settings
from app.tools import maps
from app.tools.maps_models import LatLng


def test_maps_tools_offline_fixtures() -> None:
    maps._CACHE.clear()
    orig_key = settings.google_maps_api_key
    settings.google_maps_api_key = ""
    try:
        places = maps.search_places("beach", 15.49, 73.82)
        assert places.source == "fixture"
        assert len(places.places) == 2

        details = maps.get_place_details("fixture-place-1")
        assert details.source == "fixture"
        assert len(details.reviews) <= 5

        amenities = maps.nearby_amenities(15.49, 73.82)
        assert amenities.source == "fixture"
        assert amenities.restaurants > 0

        matrix = maps.route_matrix([LatLng(lat=15.49, lng=73.82), LatLng(lat=15.55, lng=73.75)])
        assert matrix.source == "fixture"
        assert len(matrix.entries) == 4

        route = maps.compute_route(LatLng(lat=15.49, lng=73.82), LatLng(lat=15.55, lng=73.75))
        assert route.source == "fixture"
        assert route.polyline
    finally:
        settings.google_maps_api_key = orig_key
        maps._CACHE.clear()


def test_google_error_never_leaks_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    maps._CACHE.clear()
    secret = "AIzaSy-SECRET-KEY-TEST"
    monkeypatch.setattr(settings, "google_maps_api_key", secret)

    calls = 0

    class FakeClient:
        def __init__(self, **_kwargs: object) -> None:
            pass

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, *_args: object) -> None:
            pass

        def request(self, *_args: object, **_kwargs: object) -> httpx.Response:
            nonlocal calls
            calls += 1
            raise httpx.ConnectTimeout(f"timeout with {secret}")

    monkeypatch.setattr(httpx, "Client", FakeClient)

    with pytest.raises(maps.MapsToolError) as exc_info:
        maps.get_place_details("place-123")

    assert calls == 2  # initial attempt + 1 retry
    assert secret not in str(exc_info.value)
    maps._CACHE.clear()
