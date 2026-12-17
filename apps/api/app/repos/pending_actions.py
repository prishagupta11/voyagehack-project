from datetime import datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.models import PendingAction, PendingActionStatus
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


def get_pending_action(sb: Client, user_id: UUID, action_id: UUID) -> PendingAction | None:
    resp = (
        sb.table("pending_actions")
        .select("*")
        .eq("id", str(action_id))
        .maybe_single()
        .execute()
    )
    if not resp or not resp.data:
        return None
    action = PendingAction.model_validate(resp.data)
    if not get_trip(sb, user_id, action.trip_id):
        return None
    return action


def create_pending_action(
    sb: Client,
    user_id: UUID,
    trip_id: UUID,
    kind: str,
    summary: str,
    payload: dict[str, Any],
    expires_at: datetime,
) -> PendingAction | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    row = {
        "trip_id": str(trip_id),
        "kind": kind,
        "summary": summary,
        "payload": payload,
        "status": "pending",
        "expires_at": expires_at.isoformat(),
    }
    resp = sb.table("pending_actions").insert(row).execute()
    return PendingAction.model_validate(resp.data[0])


def update_pending_action_status(
    sb: Client, action_id: UUID, status: PendingActionStatus
) -> PendingAction:
    resp = (
        sb.table("pending_actions")
        .update({"status": status})
        .eq("id", str(action_id))
        .execute()
    )
    return PendingAction.model_validate(resp.data[0])


def claim_pending_action(
    sb: Client,
    action_id: UUID,
    expected_status: PendingActionStatus,
    new_status: PendingActionStatus,
) -> PendingAction | None:
    """Atomically transition a pending action if it still has expected_status."""
    resp = (
        sb.table("pending_actions")
        .update({"status": new_status})
        .eq("id", str(action_id))
        .eq("status", expected_status)
        .execute()
    )
    return PendingAction.model_validate(resp.data[0]) if resp and resp.data else None
