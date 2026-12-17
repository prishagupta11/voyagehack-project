from functools import lru_cache

from fastapi import HTTPException, status
from supabase import Client, ClientOptions, create_client

from app.config import settings


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    """Return a cached Supabase client using the backend service key."""
    if not settings.supabase_url or not settings.supabase_service_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )
    options = ClientOptions(postgrest_client_timeout=10)
    return create_client(settings.supabase_url, settings.supabase_service_key, options=options)
