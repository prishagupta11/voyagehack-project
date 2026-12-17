from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from supabase import Client

from app.auth import get_current_user_id
from app.db import get_supabase
from app.models import Trip, TripCreate, TripItem, TripItemCreate, TripWithItems
from app.repos.bookings import list_bookings
from app.repos.trip_events import list_trip_events
from app.repos.trip_items import create_trip_item, list_trip_items
from app.repos.trips import create_trip, get_trip, list_trips

router = APIRouter(prefix="/api/trips", tags=["trips"])


@router.get("", response_model=list[Trip])
def get_trips(
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[Trip]:
    return list_trips(sb, user_id)


@router.post("", response_model=Trip, status_code=status.HTTP_201_CREATED)
def post_trip(
    payload: TripCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> Trip:
    return create_trip(sb, user_id, payload)


@router.get("/{trip_id}", response_model=TripWithItems)
def get_trip_detail(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> TripWithItems:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    items = list_trip_items(sb, user_id, trip_id) or []
    return TripWithItems(**trip.model_dump(), items=items)


@router.get("/{trip_id}/items", response_model=list[TripItem])
def get_items(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[TripItem]:
    items = list_trip_items(sb, user_id, trip_id)
    if items is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return items


@router.post("/{trip_id}/items", response_model=TripItem, status_code=status.HTTP_201_CREATED)
def post_item(
    trip_id: UUID,
    payload: TripItemCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> TripItem:
    item = create_trip_item(sb, user_id, trip_id, payload)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return item


@router.get("/{trip_id}/dashboard")
def get_trip_dashboard(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    items = list_trip_items(sb, user_id, trip_id) or []
    bookings = list_bookings(sb, user_id, trip_id) or []
    events = list_trip_events(sb, user_id, trip_id) or []

    planned = Decimal("0.00")
    by_category: dict[str, Decimal] = {}
    for item in items:
        if item.status == "cancelled" or item.cost is None:
            continue
        planned += item.cost
        by_category[item.type] = by_category.get(item.type, Decimal("0.00")) + item.cost

    booked = sum((b.price for b in bookings if b.status != "cancelled"), Decimal("0.00"))
    budget_total = trip.budget_total
    remaining = (budget_total - booked) if budget_total is not None else None
    over_budget = bool(budget_total is not None and booked > budget_total)

    return {
        "trip": trip.model_dump(mode="json"),
        "items": [i.model_dump(mode="json") for i in items],
        "bookings": [b.model_dump(mode="json") for b in bookings],
        "budget": {
            "budget_total": str(budget_total) if budget_total is not None else None,
            "planned": str(planned.quantize(Decimal("0.01"))),
            "booked": str(booked.quantize(Decimal("0.01"))),
            "remaining": str(remaining.quantize(Decimal("0.01"))) if remaining is not None else None,
            "over_budget": over_budget,
            "by_category": {k: str(v.quantize(Decimal("0.01"))) for k, v in by_category.items()},
            "currency": trip.currency,
        },
        "events": [e.model_dump(mode="json") for e in events[-10:]],
    }
