from typing import Literal

from pydantic import BaseModel, Field

MapSource = Literal["google", "fixture"]
TravelMode = Literal["DRIVE", "WALK", "TRANSIT"]


class LatLng(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)


class SearchPlacesInput(BaseModel):
    query: str = Field(min_length=1)
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    radius: float = Field(default=5000.0, gt=0, le=50000)
    kind: str | None = None


class PlaceSummary(BaseModel):
    place_id: str
    name: str
    lat: float
    lng: float
    rating: float | None = None
    review_count: int = 0
    price_level: str | None = None


class SearchPlacesOutput(BaseModel):
    places: list[PlaceSummary]
    source: MapSource


class GetPlaceDetailsInput(BaseModel):
    place_id: str = Field(min_length=1)


class GetPlaceDetailsOutput(BaseModel):
    place_id: str
    hours: list[str] = Field(default_factory=list)
    rating: float | None = None
    review_count: int = 0
    reviews: list[str] = Field(default_factory=list, max_length=5)
    website: str | None = None
    source: MapSource


class NearbyAmenitiesInput(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)


class NearbyAmenitiesOutput(BaseModel):
    restaurants: int = 0
    transit_stops: int = 0
    pharmacies: int = 0
    supermarkets: int = 0
    source: MapSource


class RouteMatrixInput(BaseModel):
    places: list[LatLng] = Field(min_length=2, max_length=10)
    mode: TravelMode = "DRIVE"


class RouteMatrixEntry(BaseModel):
    origin_index: int
    destination_index: int
    duration_seconds: int
    distance_meters: int
    available: bool = True


class RouteMatrixOutput(BaseModel):
    entries: list[RouteMatrixEntry]
    source: MapSource


class ComputeRouteInput(BaseModel):
    origin: LatLng
    destination: LatLng
    mode: TravelMode = "DRIVE"


class ComputeRouteOutput(BaseModel):
    duration_seconds: int
    distance_meters: int
    polyline: str
    source: MapSource
