import json
from typing import Any

import httpx

from app.config import settings
from app.logging_utils import trip_id_var
from app.reliability import maps_breaker, maps_trip_cap
from app.tools.cache import TTLCache
from app.tools.maps_fixtures import (
    fixture_compute_route,
    fixture_nearby_amenities,
    fixture_place_details,
    fixture_route_matrix,
    fixture_search_places,
)
from app.tools.maps_models import (
    ComputeRouteInput,
    ComputeRouteOutput,
    GetPlaceDetailsInput,
    GetPlaceDetailsOutput,
    LatLng,
    NearbyAmenitiesInput,
    NearbyAmenitiesOutput,
    PlaceSummary,
    RouteMatrixEntry,
    RouteMatrixInput,
    RouteMatrixOutput,
    SearchPlacesInput,
    SearchPlacesOutput,
)

_CACHE = TTLCache(ttl_seconds=300.0)
_PLACES_BASE = "https://places.googleapis.com/v1"
_ROUTES_BASE = "https://routes.googleapis.com"


class MapsToolError(RuntimeError):
    """Safe error raised when a Google Maps API call fails without leaking secrets."""


def _parse_duration_seconds(raw: str | None) -> int:
    if not raw or not raw.endswith("s"):
        return 0
    return int(float(raw[:-1]))


def _use_fixtures() -> bool:
    if settings.demo_mode or not settings.google_maps_api_key or maps_breaker.is_open():
        return True
    return not maps_trip_cap.try_consume(trip_id_var.get(), settings.maps_trip_cap)


def _request_google(
    method: str,
    url: str,
    field_mask: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any] | list[Any]:
    headers = {
        "X-Goog-Api-Key": settings.google_maps_api_key,
        "X-Goog-FieldMask": field_mask,
        "Content-Type": "application/json",
    }
    last_err: str = "Google Maps request failed"
    for attempt in range(2):
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.request(method, url, headers=headers, json=payload)
            if resp.status_code >= 500 and attempt == 0:
                continue
            if resp.status_code >= 400:
                maps_breaker.record_failure()
                raise MapsToolError(f"Google Maps API error (HTTP {resp.status_code})")
            maps_breaker.record_success()
            return resp.json()
        except MapsToolError:
            raise
        except httpx.HTTPError as exc:
            last_err = f"Google Maps network error ({type(exc).__name__})"
            if attempt == 0:
                continue
    maps_breaker.record_failure()
    raise MapsToolError(last_err)


def _cache_key(name: str, req: Any) -> str:
    return f"{name}:{json.dumps(req.model_dump(mode='json'), sort_keys=True)}"


def search_places(
    query: str,
    lat: float,
    lng: float,
    radius: float = 5000.0,
    kind: str | None = None,
) -> SearchPlacesOutput:
    req = SearchPlacesInput(query=query, lat=lat, lng=lng, radius=radius, kind=kind)
    key = _cache_key("search_places", req)
    if cached := _CACHE.get(key):
        return cached
    if _use_fixtures():
        out = fixture_search_places(req)
        _CACHE.set(key, out)
        return out

    body: dict[str, Any] = {
        "textQuery": req.query,
        "locationBias": {
            "circle": {
                "center": {"latitude": req.lat, "longitude": req.lng},
                "radius": req.radius,
            }
        },
    }
    if req.kind:
        body["includedType"] = req.kind
    data = _request_google(
        "POST",
        f"{_PLACES_BASE}/places:searchText",
        "places.id,places.displayName,places.location,places.rating,places.userRatingCount,places.priceLevel",
        body,
    )
    places_raw = data.get("places", []) if isinstance(data, dict) else []
    places = [
        PlaceSummary(
            place_id=p.get("id", ""),
            name=p.get("displayName", {}).get("text", ""),
            lat=p.get("location", {}).get("latitude", 0.0),
            lng=p.get("location", {}).get("longitude", 0.0),
            rating=p.get("rating"),
            review_count=p.get("userRatingCount", 0),
            price_level=p.get("priceLevel"),
        )
        for p in places_raw
    ]
    out = SearchPlacesOutput(places=places, source="google")
    _CACHE.set(key, out)
    return out


def get_place_details(place_id: str) -> GetPlaceDetailsOutput:
    req = GetPlaceDetailsInput(place_id=place_id)
    key = _cache_key("get_place_details", req)
    if cached := _CACHE.get(key):
        return cached
    if _use_fixtures():
        out = fixture_place_details(req)
        _CACHE.set(key, out)
        return out

    data = _request_google(
        "GET",
        f"{_PLACES_BASE}/places/{req.place_id}",
        "id,regularOpeningHours.weekdayDescriptions,rating,userRatingCount,reviews.text,websiteUri",
    )
    assert isinstance(data, dict)
    reviews = [
        r.get("text", {}).get("text", "")
        for r in (data.get("reviews") or [])[:5]
        if r.get("text", {}).get("text")
    ]
    out = GetPlaceDetailsOutput(
        place_id=data.get("id", req.place_id),
        hours=data.get("regularOpeningHours", {}).get("weekdayDescriptions", []),
        rating=data.get("rating"),
        review_count=data.get("userRatingCount", 0),
        reviews=reviews,
        website=data.get("websiteUri"),
        source="google",
    )
    _CACHE.set(key, out)
    return out


def nearby_amenities(lat: float, lng: float) -> NearbyAmenitiesOutput:
    req = NearbyAmenitiesInput(lat=lat, lng=lng)
    key = _cache_key("nearby_amenities", req)
    if cached := _CACHE.get(key):
        return cached
    if _use_fixtures():
        out = fixture_nearby_amenities(req)
        _CACHE.set(key, out)
        return out

    def count_type(included_type: str) -> int:
        data = _request_google(
            "POST",
            f"{_PLACES_BASE}/places:searchNearby",
            "places.id",
            {
                "includedTypes": [included_type],
                "maxResultCount": 20,
                "locationRestriction": {
                    "circle": {
                        "center": {"latitude": req.lat, "longitude": req.lng},
                        "radius": 800.0,
                    }
                },
            },
        )
        return len(data.get("places", [])) if isinstance(data, dict) else 0

    out = NearbyAmenitiesOutput(
        restaurants=count_type("restaurant"),
        transit_stops=count_type("transit_station"),
        pharmacies=count_type("pharmacy"),
        supermarkets=count_type("supermarket"),
        source="google",
    )
    _CACHE.set(key, out)
    return out


def route_matrix(places: list[LatLng], mode: str = "DRIVE") -> RouteMatrixOutput:
    req = RouteMatrixInput(places=places, mode=mode)  # type: ignore[arg-type]
    key = _cache_key("route_matrix", req)
    if cached := _CACHE.get(key):
        return cached
    if _use_fixtures():
        out = fixture_route_matrix(req)
        _CACHE.set(key, out)
        return out

    waypoints = [
        {"waypoint": {"location": {"latLng": {"latitude": p.lat, "longitude": p.lng}}}}
        for p in req.places
    ]
    data = _request_google(
        "POST",
        f"{_ROUTES_BASE}/distanceMatrix/v2:computeRouteMatrix",
        "originIndex,destinationIndex,status,condition,duration,distanceMeters",
        {"origins": waypoints, "destinations": waypoints, "travelMode": req.mode},
    )
    rows = data if isinstance(data, list) else []
    entries: list[RouteMatrixEntry] = []
    for r in rows:
        condition = r.get("condition")
        status_obj = r.get("status") or {}
        unavailable = condition == "ROUTE_NOT_FOUND" or bool(status_obj.get("code"))
        entries.append(
            RouteMatrixEntry(
                origin_index=r.get("originIndex", 0),
                destination_index=r.get("destinationIndex", 0),
                duration_seconds=0 if unavailable else _parse_duration_seconds(r.get("duration")),
                distance_meters=0 if unavailable else r.get("distanceMeters", 0),
                available=not unavailable,
            )
        )
    out = RouteMatrixOutput(entries=entries, source="google")
    _CACHE.set(key, out)
    return out


def compute_route(
    origin: LatLng,
    destination: LatLng,
    mode: str = "DRIVE",
) -> ComputeRouteOutput:
    req = ComputeRouteInput(origin=origin, destination=destination, mode=mode)  # type: ignore[arg-type]
    key = _cache_key("compute_route", req)
    if cached := _CACHE.get(key):
        return cached
    if _use_fixtures():
        out = fixture_compute_route(req)
        _CACHE.set(key, out)
        return out

    data = _request_google(
        "POST",
        f"{_ROUTES_BASE}/directions/v2:computeRoutes",
        "routes.duration,routes.distanceMeters,routes.polyline.encodedPolyline",
        {
            "origin": {"location": {"latLng": {"latitude": req.origin.lat, "longitude": req.origin.lng}}},
            "destination": {
                "location": {"latLng": {"latitude": req.destination.lat, "longitude": req.destination.lng}}
            },
            "travelMode": req.mode,
        },
    )
    routes = data.get("routes", []) if isinstance(data, dict) else []
    if not routes:
        raise MapsToolError("No route found between origin and destination")
    first = routes[0]
    out = ComputeRouteOutput(
        duration_seconds=_parse_duration_seconds(first.get("duration")),
        distance_meters=first.get("distanceMeters", 0),
        polyline=first.get("polyline", {}).get("encodedPolyline", ""),
        source="google",
    )
    _CACHE.set(key, out)
    return out
