from uuid import UUID

from supabase import Client

from app.models import Booking
from app.repos.trips import get_trip


def list_bookings(sb: Client, user_id: UUID, trip_id: UUID) -> list[Booking] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("bookings")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("created_at")
        .execute()
    )
    return [Booking.model_validate(row) for row in (resp.data or [])]
