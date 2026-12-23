import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import Response
from starlette.requests import Request

from app.api.routers import api_router
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.handlers import (
    app_exception_handler,
    generic_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.core.logging import setup_logging
from app.core.rate_limiter import init_rate_limiter

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

# Initialize rate limiter (Redis if configured and reachable, local fallback otherwise)
init_rate_limiter(settings.redis_url)


def add_security_headers_middleware(app: FastAPI) -> None:
    """Add security headers to all API responses.

    Headers enforced:
    - X-Content-Type-Options: nosniff
    - X-Frame-Options: DENY
    - Strict-Transport-Security: production HTTPS only (preload not set)
    - Referrer-Policy: strict-origin-when-cross-origin
    - Content-Security-Policy: limited to application requirements
    """

    content_security_policy = (
        "default-src 'self'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        "object-src 'none'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' "
        "https://*.supabase.co "
        "https://*.supabase.in "
        "https://*.supabase.auth.cc "
        "https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' "
        "https://*.supabase.co "
        "https://*.supabase.in "
        "https://cdn.jsdelivr.net; "
        "img-src 'self' data: blob: "
        "https://*.supabase.co "
        "https://*.supabase.in; "
        "connect-src 'self' "
        "https://api.firecrawl.dev "
        "https://*.supabase.co "
        "https://*.supabase.in "
        "https://*.supabase.auth.cc "
        "https://cdn.jsdelivr.net; "
        "font-src 'self' "
        "https://*.supabase.co "
        "https://*.supabase.in"
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = content_security_policy
        # Conditional HSTS only in production
        environment = os.environ.get("ENVIRONMENT") or settings.environment
        if environment.lower() == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    logger.info(
        "environment=%s api_prefix=%s", settings.environment, settings.api_prefix
    )
    logger.info(
        "database_configured=%s supabase_auth_configured=%s credential_encryption_configured=%s",
        bool(settings.database_url),
        bool(settings.supabase_url),
        bool(settings.firecrawl_encryption_key),
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="OpportunityHunter AI API for authenticated opportunity discovery, matching, and application tracking.",
        lifespan=lifespan,
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None if settings.environment == "production" else "/redoc",
    )
    add_security_headers_middleware(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )
    application.add_exception_handler(AppException, app_exception_handler)
    application.add_exception_handler(
        RequestValidationError, validation_exception_handler
    )
    application.add_exception_handler(StarletteHTTPException, http_exception_handler)
    application.add_exception_handler(Exception, generic_exception_handler)
    application.include_router(api_router, prefix=settings.api_prefix)
    return application


app = create_app()
