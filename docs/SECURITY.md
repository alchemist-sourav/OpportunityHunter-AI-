# Security

## Security Hardening - M1

This milestone implements security hardening across the stack, including HTTP security headers, CORS review, and security regression testing.

### Threat model

- **Clickjacking**: Mitigated by `X-Frame-Options: DENY` (or `SAMEORIGIN` if legitimate embeddings exist)
- **MIME sniffing**: Mitigated by `X-Content-Type-Options: nosniff`
- **Information leakage via Referer**: Mitigated by `Referrer-Policy: strict-origin-when-cross-origin`
- **Man-in-the-middle / protocol downgrade**: Mitigated by `Strict-Transport-Security` in production HTTPS
- **Cross-site scripting (XSS)**: Mitigated by a restrictive `Content-Security-Policy`
- **Unauthorized cross-origin requests**: Mitigated by CORS configuration with explicit origins

### HTTP security headers

#### Backend (FastAPI)

All responses from the FastAPI backend include:

| Header | Value | Notes |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Prevents browser MIME-type sniffing |
| `X-Frame-Options` | `DENY` | Prevents page embedding in iframes (use `SAMEORIGIN` if needed) |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Leaks origin only for same-site navigations |
| `Content-Security-Policy` | `default-src 'self'; base-uri 'self'; frame-ancestors 'none'; object-src 'none'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https://*.supabase.co https://*.supabase.in https://*.supabase.auth.cc; style-src 'self' 'unsafe-inline' https://*.supabase.co https://*.supabase.in; img-src 'self' data: blob: https://*.supabase.co https://*.supabase.in; connect-src 'self' https://api.firecrawl.dev https://*.supabase.co https://*.supabase.in https://*.supabase.auth.cc; font-src 'self' https://*.supabase.co https://*.supabase.in` | Enforced on every API response; `unsafe-inline`/`unsafe-eval` are required by the Next.js frontend runtime and are scoped to Supabase origins. |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | Only set when `ENVIRONMENT=production` over HTTPS. The backend does not emit the `preload` directive. |

In development (`ENVIRONMENT=development`):

- `Strict-Transport-Security` header is omitted
- `Content-Security-Policy` is enforced (not simplified) with the same trusted origins as production

#### Frontend (Next.js)

Headers are applied at the edge via `frontend/next.config.ts` `async headers()` middleware:

| Header | Value |
|---|---|
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'unsafe-inline' [plus 'unsafe-eval' in development] https://*.supabase.co https://*.supabase.in https://*.supabase.auth.cc; style-src 'self' 'unsafe-inline' https://*.supabase.co https://*.supabase.in; img-src 'self' data: blob: https://*.supabase.co https://*.supabase.in; connect-src 'self' <NEXT_PUBLIC_API_URL origin> https://*.supabase.co https://*.supabase.in https://*.supabase.auth.cc; font-src 'self' https://*.supabase.co https://*.supabase.in; object-src 'none'; base-uri 'self'; frame-ancestors 'none'` |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains; preload` (production only) |

### CORS configuration

- Backend CORS is configured via the `CORS_ORIGINS` environment variable
- Must be set to exact comma-separated origins with scheme and no trailing slash
- Example: `http://localhost:3000,http://127.0.0.1:3000`
- `allow_credentials=True` is used only with explicit origin lists (not `"*"`)
- Methods: `GET POST PUT PATCH DELETE OPTIONS`
- Headers: `Authorization Content-Type Accept`

### Rate limiting

Rate limiting protects the API from abuse while remaining transparent to legitimate users. Limits are configured in `backend/app/core/config.py`:

- Anonymous requests: `anon_rate_limit` per `anon_rate_limit_window` per IP (default: 200 per minute).
- Authenticated requests: `auth_rate_limit` per `auth_rate_limit_window` per user (default: 500 per minute).
- Auth endpoints: `auth_endpoint_rate_limit` per `auth_endpoint_rate_limit_window` per IP for brute-force protection (default: 10 per minute).
- Default API limit: `rate_limit_default_limit` per `rate_limit_default_window` (default: 100 per minute).
- Redis is used as the distributed rate limit backend when available (`REDIS_URL` env var). If Redis is unavailable, a per-process in-memory fallback is used.
- When the rate limit is exceeded, the API returns HTTP 429 with a `Retry-After` header.
- Rate limit headers are included in responses: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

### Production prerequisites

Before deploying to production:

1. Set `ENVIRONMENT=production` in the backend environment
2. Ensure HTTPS is enforced at the load balancer/CDN level
3. Set `CORS_ORIGINS` to exact frontend deployment origins (e.g. `https://opportunity-hunter.vercel.app`)
4. Set `FIRECRAWL_ENCRYPTION_KEY` (32 random bytes = 64 hex characters) for per-user credential encryption
5. Set Redis URL for distributed rate limiting (`REDIS_URL` env var); otherwise a per-process in-memory fallback is used
6. Adjust rate limit env vars as needed (`anon_rate_limit`, `auth_rate_limit`, `auth_endpoint_rate_limit`, `rate_limit_default_limit`)

### Development

In development:

- `ENVIRONMENT=development` (default)
- Rate limiting still enforced via local in-memory fallback
- CORS allows `http://localhost:3000` and `http://127.0.0.1:3000`

### Security regression tests

New tests have been added to `backend/tests/test_security_headers.py` verifying:

- `X-Content-Type-Options: nosniff` present on all responses
- `X-Frame-Options: DENY` present on all responses
- `Referrer-Policy: strict-origin-when-cross-origin` present on all responses
- `Content-Security-Policy` configured with trusted origins
- `Strict-Transport-Security` only present in production mode
- CORS rejects unauthorized origins

Run: `python -m pytest backend/tests/test_security_headers.py -v`

### Rate limiting tests

New tests have been added to `backend/tests/test_rate_limiter.py` verifying:

- Basic rate limiting: allow exactly limit requests, then deny
- Per-IP isolation: different IPs have independent rate limits
- Limit exceeded: requests exceeding the limit are denied with 429
- Rate limit headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` present

Run: `python -m pytest backend/tests/test_rate_limiter.py -v`

### Related files

- `backend/app/main.py` — Backend security middleware and rate limiter initialization
- `backend/app/api/routers/public_opportunities.py` — Rate-limited public endpoints
- `backend/app/core/rate_limiter.py` — Rate limiting implementation with Redis fallback
- `backend/tests/test_rate_limiter.py` — Rate limiting regression tests
- `backend/app/core/config.py` — Rate limit configuration environment variables
- `docs/DEPLOYMENT.md` — Deployment prerequisites and configuration

Before deploying to production:

1. Set `ENVIRONMENT=production` in the backend environment
2. Ensure HTTPS is enforced at the load balancer/CDN level
3. Set `CORS_ORIGINS` to exact frontend deployment origins (e.g. `https://opportunity-hunter.vercel.app`)
4. Set `FIRECRAWL_ENCRYPTION_KEY` (32 random bytes = 64 hex characters) for per-user credential encryption
5. Verify the Firecrawl API key is configured (`FIRECRAWL_API_KEY`)

### Development

In development:

- `ENVIRONMENT=development` (default)
- HSTS header is omitted
- `Content-Security-Policy` is enforced (not simplified) with the same trusted origins as production
- CORS allows `http://localhost:3000` and `http://127.0.0.1:3000`

### Security regression tests

New tests have been added to `backend/tests/test_security_headers.py` verifying:

- `X-Content-Type-Options: nosniff` present on all responses
- `X-Frame-Options: DENY` present on all responses
- `Referrer-Policy: strict-origin-when-cross-origin` present on all responses
- `Content-Security-Policy` configured with trusted origins
- `Strict-Transport-Security` only present in production mode
- CORS rejects unauthorized origins

Run: `python -m pytest backend/tests/test_security_headers.py -v`

### Related files

- `backend/app/main.py` — Backend security middleware
- `frontend/next.config.ts` — Frontend security headers
- `docs/DEPLOYMENT.md` — Deployment prerequisites and configuration
- `backend/tests/test_security_headers.py` — Security regression tests