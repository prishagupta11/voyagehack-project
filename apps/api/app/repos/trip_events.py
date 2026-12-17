from typing import Any
from uuid import UUID

from supabase import Client

from app.models import TripEvent
from app.repos.trips import get_trip


def list_trip_events(sb: Client, user_id: UUID, trip_id: UUID) -> list[TripEvent] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("trip_events")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("created_at")
        .execute()
    )
    return [TripEvent.model_validate(row) for row in (resp.data or [])]


def create_trip_event(
    sb: Client, user_id: UUID, trip_id: UUID, kind: str, detail: dict[str, Any]
) -> TripEvent | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    payload = {"trip_id": str(trip_id), "kind": kind, "detail": detail}
    resp = sb.table("trip_events").insert(payload).execute()
    return TripEvent.model_validate(resp.data[0])
