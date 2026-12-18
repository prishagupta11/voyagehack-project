import pytest
from supabase import create_client

from app.config import settings


@pytest.mark.skipif(
    not settings.supabase_url or not settings.supabase_anon_key,
    reason="Live Supabase credentials not configured in .env",
)
def test_live_rls_two_anonymous_users() -> None:
    """Verify User B cannot read User A's trip under live Supabase RLS."""
    client_a = create_client(settings.supabase_url, settings.supabase_anon_key)
    client_b = create_client(settings.supabase_url, settings.supabase_anon_key)

    sess_a = client_a.auth.sign_in_anonymously()
    sess_b = client_b.auth.sign_in_anonymously()
    assert sess_a.user and sess_b.user

    created = (
        client_a.table("trips")
        .insert({"user_id": sess_a.user.id, "title": "RLS Live Test", "destination": "Goa"})
        .execute()
    )
    trip_id = created.data[0]["id"]

    res_b = client_b.table("trips").select("*").eq("id", trip_id).execute()
    assert res_b.data == []

    # Cleanup
    client_a.table("trips").delete().eq("id", trip_id).execute()
