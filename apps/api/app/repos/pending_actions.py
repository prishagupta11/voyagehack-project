from uuid import UUID

from supabase import Client

from app.models import PendingAction
from app.repos.trips import get_trip


def list_pending_actions(sb: Client, user_id: UUID, trip_id: UUID) -> list[PendingAction] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("pending_actions")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("created_at")
        .execute()
    )
    return [PendingAction.model_validate(row) for row in (resp.data or [])]
