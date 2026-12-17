from typing import Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel
from supabase import Client

from app.agent.approval import approve_action, reject_action
from app.auth import get_current_user_id
from app.db import get_supabase
from app.models import PendingAction
from app.tools.registry import get_default_provider

router = APIRouter(prefix="/api/actions", tags=["actions"])


class ApproveBody(BaseModel):
    selected_offer_id: str | None = None
    excluded_item_ids: list[str] | None = None


@router.post("/{action_id}/approve")
def post_approve_action(
    action_id: UUID,
    body: ApproveBody | None = Body(default=None),
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    return approve_action(
        sb,
        user_id,
        action_id,
        get_default_provider(),
        selected_offer_id=body.selected_offer_id if body else None,
        excluded_item_ids=body.excluded_item_ids if body else None,
    )


@router.post("/{action_id}/reject", response_model=PendingAction)
def post_reject_action(
    action_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> PendingAction:
    return reject_action(sb, user_id, action_id)
