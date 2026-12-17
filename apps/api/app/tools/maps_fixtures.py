from app.tools.maps_models import (
    ComputeRouteInput,
    ComputeRouteOutput,
    GetPlaceDetailsInput,
    GetPlaceDetailsOutput,
    NearbyAmenitiesInput,
    NearbyAmenitiesOutput,
    PlaceSummary,
    RouteMatrixEntry,
    RouteMatrixInput,
    RouteMatrixOutput,
    SearchPlacesInput,
    SearchPlacesOutput,
)


def _clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def fixture_search_places(req: SearchPlacesInput) -> SearchPlacesOutput:
    return SearchPlacesOutput(
        places=[
            PlaceSummary(
                place_id="fixture-place-1",
                name=f"{req.query} Central",
                lat=_clamp(req.lat + 0.005, -90.0, 90.0),
                lng=_clamp(req.lng + 0.005, -180.0, 180.0),
                rating=4.6,
                review_count=312,
                price_level="PRICE_LEVEL_MODERATE",
            ),
            PlaceSummary(
                place_id="fixture-place-2",
                name=f"{req.query} Heritage",
                lat=_clamp(req.lat - 0.004, -90.0, 90.0),
                lng=_clamp(req.lng + 0.003, -180.0, 180.0),
                rating=4.4,
                review_count=148,
                price_level="PRICE_LEVEL_INEXPENSIVE",
            ),
        ],
        source="fixture",
    )


def fixture_place_details(req: GetPlaceDetailsInput) -> GetPlaceDetailsOutput:
    return GetPlaceDetailsOutput(
        place_id=req.place_id,
        hours=["Monday: 9:00 AM - 6:00 PM", "Tuesday: 9:00 AM - 6:00 PM"],
        rating=4.6,
        review_count=312,
        reviews=[
            "Clean and well-located near the main promenade.",
            "Helpful staff and smooth check-in.",
            "Great local food options within walking distance.",
        ],
        website="https://example.com/place",
        source="fixture",
    )


def fixture_nearby_amenities(_req: NearbyAmenitiesInput) -> NearbyAmenitiesOutput:
    return NearbyAmenitiesOutput(
        restaurants=12,
        transit_stops=4,
        pharmacies=3,
        supermarkets=2,
        source="fixture",
    )


def fixture_route_matrix(req: RouteMatrixInput) -> RouteMatrixOutput:
    entries: list[RouteMatrixEntry] = []
    for i in range(len(req.places)):
        for j in range(len(req.places)):
            if i == j:
                entries.append(
                    RouteMatrixEntry(
                        origin_index=i,
                        destination_index=j,
                        duration_seconds=0,
                        distance_meters=0,
                    )
                )
            else:
                steps = abs(i - j)
                entries.append(
                    RouteMatrixEntry(
                        origin_index=i,
                        destination_index=j,
                        duration_seconds=600 * steps,
                        distance_meters=3200 * steps,
                    )
                )
    return RouteMatrixOutput(entries=entries, source="fixture")


def fixture_compute_route(_req: ComputeRouteInput) -> ComputeRouteOutput:
    return ComputeRouteOutput(
        duration_seconds=900,
        distance_meters=4500,
        polyline="o}~wEo~}uV_seK_seK",
        source="fixture",
    )
