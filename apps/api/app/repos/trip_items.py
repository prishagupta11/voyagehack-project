from uuid import UUID

from supabase import Client

from app.models import TripItem, TripItemCreate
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
