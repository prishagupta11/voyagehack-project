from uuid import UUID

from supabase import Client

from app.models import Profile


def get_profile(sb: Client, user_id: UUID) -> Profile | None:
    resp = sb.table("profiles").select("*").eq("user_id", str(user_id)).maybe_single().execute()
    return Profile.model_validate(resp.data) if resp and resp.data else None


def upsert_profile(sb: Client, profile: Profile) -> Profile:
    payload = profile.model_dump(mode="json")
    resp = sb.table("profiles").upsert(payload).execute()
    return Profile.model_validate(resp.data[0])
