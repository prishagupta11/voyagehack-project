import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from app.providers.aggregator import search_all
from app.providers.models import SearchQuery, Vertical

from app.tools.bookings_read import (
    AnswerBookingQuestionInput,
    BookingIdInput,
    TripBookingsInput,
    answer_booking_question,
    get_booking_tool,
    get_voucher_tool,
    list_bookings_tool,
)
from app.tools.cost import EstimateTripCostInput, estimate_trip_cost
from app.tools.discover import (
    AreaInsightsInput,
    CompareOptionsInput,
    RecommendDestinationsInput,
    area_insights,
    compare_options,
    recommend_destinations,
)
from app.tools.itinerary import BuildItineraryInput, build_itinerary
from app.tools.maps import (
    compute_route,
    get_place_details,
    nearby_amenities,
    route_matrix,
    search_places,
)
from app.tools.maps_models import (
    ComputeRouteInput,
    GetPlaceDetailsInput,
    NearbyAmenitiesInput,
    RouteMatrixInput,
    SearchPlacesInput,
)
from app.tools.mock_provider import MockProvider

_provider = MockProvider()


def get_default_provider() -> MockProvider:
    """Return the shared MockProvider instance used by registered tools."""
    return _provider


def _run_search(vertical: Vertical, query: SearchQuery) -> dict[str, Any]:
    res = asyncio.run(search_all(vertical, query))
    return res.model_dump(mode="json")


def _search_flights_tool(
    origin: str, destination: str, depart_date: str, travellers: int = 1, refresh: bool = False
) -> dict[str, Any]:
    return _run_search(
        "flights",
        SearchQuery(origin=origin, destination=destination, depart_date=depart_date, travellers=travellers, refresh=refresh),
    )


def _search_hotels_tool(
    destination: str, check_in: str, check_out: str, guests: int = 1, refresh: bool = False
) -> dict[str, Any]:
    return _run_search(
        "hotels",
        SearchQuery(destination=destination, check_in=check_in, check_out=check_out, travellers=guests, refresh=refresh),
    )


def _search_buses_tool(
    origin: str, destination: str, depart_date: str, travellers: int = 1, refresh: bool = False
) -> dict[str, Any]:
    return _run_search(
        "buses",
        SearchQuery(origin=origin, destination=destination, depart_date=depart_date, travellers=travellers, refresh=refresh),
    )


def _search_trains_tool(
    origin: str, destination: str, depart_date: str, travellers: int = 1, refresh: bool = False
) -> dict[str, Any]:
    return _run_search(
        "trains",
        SearchQuery(origin=origin, destination=destination, depart_date=depart_date, travellers=travellers, refresh=refresh),
    )


class SearchFlightsInput(BaseModel):
    origin: str = Field(min_length=2, max_length=60)
    destination: str = Field(min_length=1)
    depart_date: str
    travellers: int = Field(default=1, gt=0)
    refresh: bool = False


class SearchHotelsInput(BaseModel):
    destination: str = Field(min_length=1)
    check_in: str
    check_out: str
    guests: int = Field(default=1, gt=0)
    refresh: bool = False


class SearchBusesInput(BaseModel):
    origin: str = Field(min_length=2, max_length=60)
    destination: str = Field(min_length=1)
    depart_date: str
    travellers: int = Field(default=1, gt=0)
    refresh: bool = False


class SearchTrainsInput(BaseModel):
    origin: str = Field(min_length=2, max_length=60)
    destination: str = Field(min_length=1)
    depart_date: str
    travellers: int = Field(default=1, gt=0)
    refresh: bool = False


class SearchTransfersInput(BaseModel):
    destination: str = Field(min_length=1)
    kind: str | None = None


class SearchActivitiesInput(BaseModel):
    destination: str = Field(min_length=1)
    interest: str | None = None


class QuoteInput(BaseModel):
    offer_id: str = Field(min_length=1)


class BookingRefInput(BaseModel):
    ref: str = Field(min_length=1)


@dataclass(frozen=True)
class ToolSpec:
    fn: Callable[..., Any]
    input_model: type[BaseModel]
    description: str


TOOLS: dict[str, ToolSpec] = {
    "search_places": ToolSpec(
        fn=search_places,
        input_model=SearchPlacesInput,
        description="Search places near coordinates using Google Places API or offline fixtures.",
    ),
    "get_place_details": ToolSpec(
        fn=get_place_details,
        input_model=GetPlaceDetailsInput,
        description="Get opening hours, rating, review excerpts, and website for a place_id.",
    ),
    "nearby_amenities": ToolSpec(
        fn=nearby_amenities,
        input_model=NearbyAmenitiesInput,
        description="Count restaurants, transit stops, pharmacies, and supermarkets within 800m.",
    ),
    "route_matrix": ToolSpec(
        fn=route_matrix,
        input_model=RouteMatrixInput,
        description="Compute travel time and distance between every pair of coordinates.",
    ),
    "compute_route": ToolSpec(
        fn=compute_route,
        input_model=ComputeRouteInput,
        description="Compute route duration, distance, and encoded polyline between two coordinates.",
    ),
    "search_flights": ToolSpec(
        fn=_search_flights_tool,
        input_model=SearchFlightsInput,
        description="Search flight offers across enabled providers (or external redirect links).",
    ),
    "search_hotels": ToolSpec(
        fn=_search_hotels_tool,
        input_model=SearchHotelsInput,
        description="Search hotel offers across enabled providers (or external redirect links).",
    ),
    "search_buses": ToolSpec(
        fn=_search_buses_tool,
        input_model=SearchBusesInput,
        description="Search bus offers across enabled providers (or external redirect links).",
    ),
    "search_trains": ToolSpec(
        fn=_search_trains_tool,
        input_model=SearchTrainsInput,
        description="Search train offers across enabled providers (or external redirect links).",
    ),
    "search_transfers": ToolSpec(
        fn=_provider.search_transfers,
        input_model=SearchTransfersInput,
        description="Search simulated airport/local transfer offers at a destination.",
    ),
    "search_activities": ToolSpec(
        fn=_provider.search_activities,
        input_model=SearchActivitiesInput,
        description="Search simulated tours and activity offers at a destination.",
    ),
    "get_quote": ToolSpec(
        fn=_provider.get_quote,
        input_model=QuoteInput,
        description="Re-validate live price and availability for an offer_id.",
    ),
    "get_disruptions": ToolSpec(
        fn=_provider.get_disruptions,
        input_model=BookingRefInput,
        description="Check simulated disruption alerts for an existing booking reference.",
    ),
    "estimate_trip_cost": ToolSpec(
        fn=estimate_trip_cost,
        input_model=EstimateTripCostInput,
        description="Estimate per-category trip cost, 10% contingency, total, and budget variance.",
    ),
    "recommend_destinations": ToolSpec(
        fn=recommend_destinations,
        input_model=RecommendDestinationsInput,
        description="Recommend up to 3 destinations matching interests, budget, and season.",
    ),
    "compare_options": ToolSpec(
        fn=compare_options,
        input_model=CompareOptionsInput,
        description="Compare travel offer IDs side by side (price, rating, location, cancellation policy).",
    ),
    "area_insights": ToolSpec(
        fn=area_insights,
        input_model=AreaInsightsInput,
        description="Summarize area review insights, nearby amenities, walkability, and trust disclaimer.",
    ),
    "build_itinerary": ToolSpec(
        fn=build_itinerary,
        input_model=BuildItineraryInput,
        description="Build a deterministic route-aware day-by-day itinerary anchored on a hotel.",
    ),
    "list_bookings": ToolSpec(
        fn=list_bookings_tool,
        input_model=TripBookingsInput,
        description="List bookings for a trip.",
    ),
    "get_booking": ToolSpec(
        fn=get_booking_tool,
        input_model=BookingIdInput,
        description="Get a single booking by booking_id.",
    ),
    "get_voucher": ToolSpec(
        fn=get_voucher_tool,
        input_model=BookingIdInput,
        description="Get the stored voucher and policy for a booking_id.",
    ),
    "answer_booking_question": ToolSpec(
        fn=answer_booking_question,
        input_model=AnswerBookingQuestionInput,
        description="Answer a question strictly from stored booking and policy JSON.",
    ),
}


def _strip_refs(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            ref_name = node["$ref"].rsplit("/", 1)[-1]
            return _strip_refs(defs[ref_name], defs)
        return {
            k: _strip_refs(v, defs)
            for k, v in node.items()
            if k not in {"$defs", "title", "default", "exclusiveMinimum", "exclusiveMaximum"}
        }
    if isinstance(node, list):
        return [_strip_refs(item, defs) for item in node]
    return node


def export_gemini_declarations() -> list[dict[str, Any]]:
    """Export Gemini-compatible function declarations for every registered tool."""
    declarations: list[dict[str, Any]] = []
    for name, spec in TOOLS.items():
        raw_schema = spec.input_model.model_json_schema()
        defs = raw_schema.get("$defs", {})
        params = _strip_refs(raw_schema, defs)
        declarations.append(
            {
                "name": name,
                "description": spec.description,
                "parameters": params,
            }
        )
    return declarations


def call_tool(name: str, args: dict[str, Any]) -> Any:
    """Validate arguments and invoke a registered tool."""
    spec = TOOLS.get(name)
    if not spec:
        raise KeyError(f"Unknown tool: {name}")
    validated = spec.input_model.model_validate(args)
    kwargs = {field: getattr(validated, field) for field in spec.input_model.model_fields}
    result = spec.fn(**kwargs)
    if isinstance(result, BaseModel):
        return result.model_dump(mode="json")
    if isinstance(result, list):
        return [r.model_dump(mode="json") if isinstance(r, BaseModel) else r for r in result]
    return result
