from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from supabase import Client

from app.auth import get_current_user_id
from app.db import get_supabase
from app.models import Trip, TripCreate, TripItem, TripItemCreate, TripWithItems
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
