from typing import Any
from uuid import UUID

from supabase import Client

from app.models import ShortlistCreate, ShortlistItem
from app.repos.trips import get_trip


def list_shortlist(sb: Client, user_id: UUID, trip_id: UUID) -> list[ShortlistItem] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("trip_shortlist")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("created_at", desc=True)
        .execute()
    )
    return [ShortlistItem.model_validate(r) for r in (resp.data or [])]


def add_shortlist(
    sb: Client, user_id: UUID, trip_id: UUID, data: ShortlistCreate
) -> ShortlistItem | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    payload = data.model_dump(mode="json")
    payload["trip_id"] = str(trip_id)
    resp = sb.table("trip_shortlist").insert(payload).execute()
    return ShortlistItem.model_validate(resp.data[0])


def get_shortlist_item(
    sb: Client, user_id: UUID, trip_id: UUID, item_id: UUID
) -> ShortlistItem | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("trip_shortlist")
        .select("*")
        .eq("id", str(item_id))
        .eq("trip_id", str(trip_id))
        .maybe_single()
        .execute()
    )
    return ShortlistItem.model_validate(resp.data) if resp and resp.data else None


def update_shortlist_snapshot(
    sb: Client, user_id: UUID, trip_id: UUID, item_id: UUID, snapshot: dict[str, Any]
) -> ShortlistItem | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("trip_shortlist")
        .update({"snapshot": snapshot})
        .eq("id", str(item_id))
        .eq("trip_id", str(trip_id))
        .execute()
    )
    return ShortlistItem.model_validate(resp.data[0]) if resp and resp.data else None


def delete_shortlist_item(sb: Client, user_id: UUID, trip_id: UUID, item_id: UUID) -> bool:
    if not get_trip(sb, user_id, trip_id):
        return False
    sb.table("trip_shortlist").delete().eq("id", str(item_id)).eq("trip_id", str(trip_id)).execute()
    return True
