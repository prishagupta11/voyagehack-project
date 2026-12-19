from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from supabase import Client

from app.auth import get_current_user_id
from app.db import get_supabase
from app.models import Profile
from app.repos.profiles import get_profile, upsert_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])

ALLOWED_PREF_KEYS = frozenset({"budget_level", "stay_type", "pace"})


class PreferencesPatch(BaseModel):
    budget_level: Literal["budget", "mid", "premium"] | None = None
    stay_type: Literal["hostel", "hotel", "resort", "homestay"] | None = None
    pace: Literal["relaxed", "balanced", "packed"] | None = None


@router.get("/preferences")
def read_preferences(
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, str]:
    profile = get_profile(sb, user_id)
    raw = profile.preferences if profile else {}
    return {k: str(v) for k, v in raw.items() if k in ALLOWED_PREF_KEYS and v}


@router.patch("/preferences")
def update_preferences(
    body: PreferencesPatch,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, str]:
    profile = get_profile(sb, user_id)
    current = {
        k: str(v)
        for k, v in (profile.preferences if profile else {}).items()
        if k in ALLOWED_PREF_KEYS and v
    }
    updates = body.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if v is None:
            current.pop(k, None)
        else:
            current[k] = str(v)
    saved = upsert_profile(sb, Profile(user_id=user_id, preferences=current))
    return {k: str(v) for k, v in saved.preferences.items() if k in ALLOWED_PREF_KEYS and v}
