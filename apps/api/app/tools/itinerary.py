from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import math
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field
from supabase import Client

from app.models import TripItemCreate
from app.repos.trip_items import create_trip_item
from app.tools.maps import route_matrix, search_places
from app.tools.maps_models import LatLng

PACE_LIMITS: dict[str, int] = {"relaxed": 2, "balanced": 3, "packed": 5}


class BuildItineraryInput(BaseModel):
    trip_id: str | None = None
    destination: str = Field(min_length=1)
    num_days: int = Field(default=2, ge=1, le=7)
    pace: Literal["relaxed", "balanced", "packed"] = "balanced"
    interests: list[str] = Field(default_factory=list)
    hotel_lat: float = Field(default=15.49, ge=-90.0, le=90.0)
    hotel_lng: float = Field(default=73.82, ge=-180.0, le=180.0)
    hotel_name: str = "Hotel Anchor"
    start_date: str | None = None


class PlannedStop(BaseModel):
    day_index: int
    order_index: int
    type: Literal["hotel", "transfer", "activity", "place"]
    title: str
    start_time: datetime
    end_time: datetime
    place_id: str
    lat: float
    lng: float
    cost: Decimal
    currency: str = "INR"
    travel_minutes_from_prev: int = 0
    source: Literal["google", "simulated"] = "simulated"


class BuildItineraryOutput(BaseModel):
    trip_id: str | None = None
    destination: str
    pace: str
    items: list[PlannedStop]
    daily_travel_minutes: dict[int, int]
    total_cost: Decimal
    currency: str = "INR"


def _nearest_neighbour_order(
    places: list[dict[str, Any]], hotel_lat: float, hotel_lng: float
) -> tuple[list[dict[str, Any]], list[int]]:
    if not places:
        return [], []
    coords = [LatLng(lat=hotel_lat, lng=hotel_lng)] + [
        LatLng(lat=p["lat"], lng=p["lng"]) for p in places
    ]
    matrix = route_matrix(coords, mode="DRIVE")
    dur_map = {
        (e.origin_index, e.destination_index): max(1, round(e.duration_seconds / 60))
        for e in matrix.entries
    }
    remaining = list(range(1, len(coords)))
    ordered: list[dict[str, Any]] = []
    travel_mins: list[int] = []
    cur = 0
    while remaining:
        nxt = min(remaining, key=lambda idx: (dur_map.get((cur, idx), 15), idx))
        travel_mins.append(min(dur_map.get((cur, nxt), 12), 20))
        ordered.append(places[nxt - 1])
        remaining.remove(nxt)
        cur = nxt
    return ordered, travel_mins


def build_itinerary(
    trip_id: str | None = None,
    destination: str = "Goa",
    num_days: int = 2,
    pace: str = "balanced",
    interests: list[str] | None = None,
    hotel_lat: float = 15.49,
    hotel_lng: float = 73.82,
    hotel_name: str = "Hotel Anchor",
    start_date: str | None = None,
    sb: Client | None = None,
    user_id: UUID | None = None,
) -> BuildItineraryOutput:
    """Build a deterministic, route-aware day-by-day itinerary anchored on a hotel."""
    req = BuildItineraryInput(
        trip_id=trip_id,
        destination=destination,
        num_days=num_days,
        pace=pace,  # type: ignore[arg-type]
        interests=interests or [],
        hotel_lat=hotel_lat,
        hotel_lng=hotel_lng,
        hotel_name=hotel_name,
        start_date=start_date,
    )
    stops_per_day = PACE_LIMITS[req.pace]
    needed = req.num_days * stops_per_day

    query = f"{req.destination} {' '.join(req.interests[:2])}".strip()
    found = search_places(query, req.hotel_lat, req.hotel_lng, radius=5000.0)
    candidates: list[dict[str, Any]] = [
        {
            "place_id": p.place_id,
            "title": p.name,
            "lat": p.lat,
            "lng": p.lng,
            "cost": Decimal("900.00"),
        }
        for p in found.places
    ]
    while len(candidates) < needed:
        idx = len(candidates) + 1
        angle = (idx * 2 * math.pi) / max(needed, 1)
        candidates.append(
            {
                "place_id": f"{req.destination.lower()}-spot-{idx}",
                "title": f"{req.destination} Highlight #{idx}",
                "lat": round(req.hotel_lat + 0.008 * math.cos(angle), 5),
                "lng": round(req.hotel_lng + 0.008 * math.sin(angle), 5),
                "cost": Decimal("800.00"),
            }
        )

    # Geographic clustering by bearing around hotel, then slice per day
    candidates.sort(
        key=lambda c: (
            math.atan2(c["lat"] - req.hotel_lat, c["lng"] - req.hotel_lng),
            c["place_id"],
        )
    )
    base_date = date.fromisoformat(req.start_date) if req.start_date else date(2027, 4, 1)
    planned: list[PlannedStop] = []
    daily_travel: dict[int, int] = {}
    total_cost = Decimal("0.00")

    for day in range(req.num_days):
        day_date = base_date + timedelta(days=day)
        day_slice = candidates[day * stops_per_day : (day + 1) * stops_per_day]
        ordered, leg_mins = _nearest_neighbour_order(day_slice, req.hotel_lat, req.hotel_lng)

        order_idx = 0
        cursor = datetime.combine(day_date, time(10, 0), tzinfo=timezone.utc)
        if day == 0:
            planned.append(
                PlannedStop(
                    day_index=day,
                    order_index=order_idx,
                    type="transfer",
                    title=f"Airport transfer to {req.hotel_name}",
                    start_time=cursor - timedelta(minutes=45),
                    end_time=cursor,
                    place_id="hotel-anchor",
                    lat=req.hotel_lat,
                    lng=req.hotel_lng,
                    cost=Decimal("1200.00"),
                    travel_minutes_from_prev=0,
                )
            )
            total_cost += Decimal("1200.00")
            order_idx += 1

        day_travel = 0
        lunch_taken = False
        for stop, travel_min in zip(ordered, leg_mins):
            cursor = cursor + timedelta(minutes=travel_min)
            day_travel += travel_min
            if not lunch_taken and cursor.hour >= 12:
                cursor = max(cursor, datetime.combine(day_date, time(13, 30), tzinfo=timezone.utc))
                lunch_taken = True
            end_dt = min(
                cursor + timedelta(minutes=75),
                datetime.combine(day_date, time(18, 0), tzinfo=timezone.utc),
            )
            if end_dt <= cursor:
                end_dt = cursor + timedelta(minutes=45)
            planned.append(
                PlannedStop(
                    day_index=day,
                    order_index=order_idx,
                    type="activity",
                    title=stop["title"],
                    start_time=cursor,
                    end_time=end_dt,
                    place_id=stop["place_id"],
                    lat=stop["lat"],
                    lng=stop["lng"],
                    cost=stop["cost"],
                    travel_minutes_from_prev=travel_min,
                )
            )
            total_cost += stop["cost"]
            cursor = end_dt
            order_idx += 1

        if day == req.num_days - 1:
            planned.append(
                PlannedStop(
                    day_index=day,
                    order_index=order_idx,
                    type="transfer",
                    title=f"Transfer from {req.hotel_name} to airport",
                    start_time=cursor + timedelta(minutes=15),
                    end_time=cursor + timedelta(minutes=45),
                    place_id="hotel-anchor",
                    lat=req.hotel_lat,
                    lng=req.hotel_lng,
                    cost=Decimal("1200.00"),
                    travel_minutes_from_prev=15,
                )
            )
            total_cost += Decimal("1200.00")
            day_travel += 15

        daily_travel[day] = day_travel

    if sb is not None and user_id is not None and req.trip_id:
        tid = UUID(req.trip_id)
        for item in planned:
            create_trip_item(
                sb,
                user_id,
                tid,
                TripItemCreate(
                    type=item.type,
                    day_index=item.day_index,
                    order_index=item.order_index,
                    start_time=item.start_time,
                    end_time=item.end_time,
                    place_id=item.place_id,
                    lat=item.lat,
                    lng=item.lng,
                    cost=item.cost,
                    currency=item.currency,
                    source=item.source,
                    details={
                        "title": item.title,
                        "travel_minutes_from_prev": item.travel_minutes_from_prev,
                    },
                ),
            )

    return BuildItineraryOutput(
        trip_id=req.trip_id,
        destination=req.destination,
        pace=req.pace,
        items=planned,
        daily_travel_minutes=daily_travel,
        total_cost=total_cost,
    )
