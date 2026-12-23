from functools import lru_cache

import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientError

from app.core.config import get_settings
from app.core.exceptions import (
    AuthenticationNotConfiguredError,
    ForbiddenError,
    InvalidAudienceError,
    InvalidIssuerError,
    InvalidTokenError,
    TokenExpiredError,
)

DEFAULT_AUDIENCE = "authenticated"
REQUIRED_CLAIMS = ("exp", "sub", "iss", "aud")
ASYMMETRIC_ALGORITHMS = ("ES256", "RS256")
LEGACY_ALGORITHM = "HS256"


class AuthUser:
    def __init__(
        self,
        user_id: str,
        email: str | None = None,
        role: str = "authenticated",
        provider: str | None = None,
        email_verified: bool = False,
    ) -> None:
        self.user_id = user_id
        self.email = email
        self.role = role
        self.provider = provider
        self.email_verified = email_verified

    def to_dict(self) -> dict[str, object]:
        return {
            "user_id": self.user_id,
            "email": self.email,
            "role": self.role,
            "provider": self.provider,
            "email_verified": self.email_verified,
        }


def resolve_issuer() -> str | None:
    settings = get_settings()
    if settings.supabase_jwt_issuer:
        return settings.supabase_jwt_issuer.rstrip("/")
    if settings.supabase_url:
        return f"{settings.supabase_url.rstrip('/')}/auth/v1"
    return None


def resolve_audience() -> str:
    return get_settings().supabase_jwt_audience or DEFAULT_AUDIENCE


@lru_cache(maxsize=8)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    # PyJWT caches JWKS responses and refreshes when a token references an unknown kid.
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=600, timeout=5)


def _decode_token(token: str, issuer: str, audience: str) -> dict[str, object]:
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise InvalidTokenError() from exc

    algorithm = header.get("alg")
    if algorithm in ASYMMETRIC_ALGORITHMS:
        if not settings.supabase_url:
            raise AuthenticationNotConfiguredError(
                "SUPABASE_URL is required for asymmetric JWT verification."
            )
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        try:
            signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=list(ASYMMETRIC_ALGORITHMS),
                audience=audience,
                issuer=issuer,
                options={"require": list(REQUIRED_CLAIMS)},
            )
        except (
            jwt.ExpiredSignatureError,
            jwt.InvalidIssuerError,
            jwt.InvalidAudienceError,
        ):
            raise
        except (PyJWKClientError, jwt.PyJWTError) as exc:
            raise InvalidTokenError() from exc

    # Compatibility for projects still explicitly using the legacy HS256 signing secret.
    if algorithm == LEGACY_ALGORITHM and not settings.supabase_jwt_secret:
        raise AuthenticationNotConfiguredError(
            "This token uses legacy HS256 signing; configure SUPABASE_JWT_SECRET or switch Supabase to asymmetric signing."
        )
    if algorithm == LEGACY_ALGORITHM and settings.supabase_jwt_secret:
        try:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=[LEGACY_ALGORITHM],
                audience=audience,
                issuer=issuer,
                options={"require": list(REQUIRED_CLAIMS)},
            )
        except (
            jwt.ExpiredSignatureError,
            jwt.InvalidIssuerError,
            jwt.InvalidAudienceError,
        ):
            raise
        except jwt.PyJWTError as exc:
            raise InvalidTokenError() from exc

    raise InvalidTokenError(
        "Token signing algorithm is not supported by this Supabase configuration."
    )


def verify_supabase_token(token: str) -> AuthUser:
    settings = get_settings()
    issuer = resolve_issuer()
    if not issuer:
        raise AuthenticationNotConfiguredError(
            "SUPABASE_URL or SUPABASE_JWT_ISSUER must be configured."
        )

    try:
        payload = _decode_token(token, issuer, resolve_audience())
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError() from exc
    except jwt.InvalidIssuerError as exc:
        raise InvalidIssuerError() from exc
    except jwt.InvalidAudienceError as exc:
        raise InvalidAudienceError() from exc

    user_id = payload.get("sub")
    if not isinstance(user_id, str) or not user_id.strip():
        raise InvalidTokenError("Token is missing a valid subject claim.")

    role = str(payload.get("role", "authenticated"))
    if role != "authenticated":
        raise ForbiddenError("Token role must be 'authenticated' to access this API.")

    app_metadata = payload.get("app_metadata") or {}
    provider = app_metadata.get("provider") if isinstance(app_metadata, dict) else None
    email = payload.get("email")
    email_verified = bool(payload.get("email_verified", True))

    return AuthUser(
        user_id=user_id.strip(),
        email=email if isinstance(email, str) else None,
        role=role,
        provider=provider if isinstance(provider, str) else None,
        email_verified=email_verified,
    )
