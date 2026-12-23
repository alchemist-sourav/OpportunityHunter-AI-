from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from app.core.config import get_settings
from app.core.exceptions import InvalidTokenError, MissingTokenError
from app.core.rate_limiter import check_rate_limit
from app.core.security import AuthUser, verify_supabase_token
from app.database.engine import set_user_context


async def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> AuthUser:
    if not authorization:
        raise MissingTokenError()
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise InvalidTokenError("Authorization header must use the Bearer scheme.")
    token = parts[1].strip()
    if not token:
        raise MissingTokenError()
    auth_user = verify_supabase_token(token)

    # Enforce per-user rate limit on all authenticated endpoints.
    settings = get_settings()
    allowed, _count, ttl, headers = check_rate_limit(
        f"user:{auth_user.user_id}",
        limit=settings.auth_rate_limit,
        window=settings.auth_rate_limit_window,
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded.",
            headers={
                "Retry-After": str(ttl) if ttl and ttl > 0 else str(settings.auth_rate_limit_window),
                **headers,
            },
        )

    set_user_context(auth_user.user_id)
    return auth_user


CurrentUser = Annotated[AuthUser, Depends(get_current_user)]
