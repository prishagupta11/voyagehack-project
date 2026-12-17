from uuid import UUID

import httpx
from fastapi import Depends, Header, HTTPException, status
from supabase import Client
from supabase_auth.errors import AuthRetryableError

from app.db import get_supabase


def require_bearer_token(authorization: str | None = Header(default=None)) -> str:
    """Extract and validate the Bearer token from the Authorization header."""
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
        )
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header",
        )
    return token.strip()


def get_current_user_id(
    token: str = Depends(require_bearer_token),
    sb: Client = Depends(get_supabase),
) -> UUID:
    """Verify the Supabase JWT and return the authenticated user's UUID."""
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            resp = sb.auth.get_user(token)
            if not resp or not resp.user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired token",
                )
            return UUID(resp.user.id)
        except HTTPException:
            raise
        except (httpx.HTTPError, AuthRetryableError) as exc:
            last_err = exc
            if attempt == 0:
                continue
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
            ) from exc

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Auth verification unavailable",
    ) from last_err
