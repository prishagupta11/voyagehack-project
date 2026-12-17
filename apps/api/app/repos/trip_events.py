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
