from typing import Any
from uuid import UUID

from supabase import Client

from app.models import TripItem, TripItemCreate, TripItemStatus
from app.repos.trips import get_trip


def list_trip_items(sb: Client, user_id: UUID, trip_id: UUID) -> list[TripItem] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("trip_items")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("day_index")
        .order("order_index")
        .execute()
    )
    return [TripItem.model_validate(row) for row in (resp.data or [])]


def create_trip_item(
    sb: Client, user_id: UUID, trip_id: UUID, data: TripItemCreate
) -> TripItem | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    payload = data.model_dump(mode="json")
    payload["trip_id"] = str(trip_id)
    resp = sb.table("trip_items").insert(payload).execute()
    return TripItem.model_validate(resp.data[0])


def get_trip_item(sb: Client, trip_id: UUID, item_id: UUID) -> TripItem | None:
    resp = (
        sb.table("trip_items")
        .select("*")
        .eq("id", str(item_id))
        .eq("trip_id", str(trip_id))
        .maybe_single()
        .execute()
    )
    return TripItem.model_validate(resp.data) if resp and resp.data else None


def update_trip_item_status(
    sb: Client, trip_id: UUID, item_id: UUID, status: TripItemStatus
) -> TripItem | None:
    return update_trip_item_fields(sb, trip_id, item_id, {"status": status})


def update_trip_item_fields(
    sb: Client, trip_id: UUID, item_id: UUID, fields: dict[str, Any]
) -> TripItem | None:
    resp = (
        sb.table("trip_items")
        .update(fields)
        .eq("id", str(item_id))
        .eq("trip_id", str(trip_id))
        .execute()
    )
    return TripItem.model_validate(resp.data[0]) if resp and resp.data else None


def delete_trip_item(sb: Client, trip_id: UUID, item_id: UUID) -> None:
    sb.table("trip_items").delete().eq("id", str(item_id)).eq("trip_id", str(trip_id)).execute()
