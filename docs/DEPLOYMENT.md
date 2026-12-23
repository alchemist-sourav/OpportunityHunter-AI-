# Deployment and release checklist

This document describes a deployment path, not a claim that a live deployment has already been verified. Complete every gate before enabling public signups.

## Services

- **Frontend:** Vercel, Next.js deployment.
- **Backend:** Render, FastAPI web service.
- **Database and identity:** Supabase PostgreSQL and Supabase Auth.
- **Crawling:** Firecrawl, with each user providing their own API key.
- **Background workers:** FastAPI process (single-process) or separate worker processes. No Celery, RabbitMQ, or Kafka required — job coordination is PostgreSQL-based.

## Backend environment

Set these in the backend hosting provider's secret/environment manager:

| Variable | Required | Notes |
|---|---:|---|
| `ENVIRONMENT` | Yes | `production` |
| `DEBUG` | Yes | `false` |
| `DATABASE_URL` | Yes | Supabase PostgreSQL connection string. Use the exact username supplied for the selected pooler mode. URL-encode reserved password characters. |
| `SUPABASE_URL` | Yes | `https://<project-ref>.supabase.co`; used to retrieve the Auth JWKS document. |
| `SUPABASE_JWT_ISSUER` | No | Defaults to `<SUPABASE_URL>/auth/v1`. |
| `SUPABASE_JWT_AUDIENCE` | No | Defaults to `authenticated`. |
| `FIRECRAWL_ENCRYPTION_KEY` | Yes for credential storage | Exactly 32 random bytes represented as 64 hex characters. Keep stable and back it up securely. |
| `CORS_ORIGINS` | Yes | Exact comma-separated frontend origins, with scheme and no trailing slash. |
| `REDIS_URL` | No | Redis connection URL for rate limiting. If not set, per-process in-memory fallback is used. |
| `FIRECRAWL_API_KEY` | Yes | Server-side only. Never set this in frontend code or in `NEXT_PUBLIC_` variables. |
| `FIRECRAWL_BASE_URL` | Yes | `https://api.firecrawl.dev` |
| `FIRECRAWL_TIMEOUT_SECONDS` | Yes | `30` |
| `FIRECRAWL_VALIDATE_LIVE` | No | Defaults to `false`. |
| `DISCOVERY_MAX_RESULTS` | Yes | `20` |
| `DISCOVERY_MAX_CONCURRENT_JOBS` | Yes | `2` |
| `DISCOVERY_DAILY_QUOTA` | Yes | `10` |
| `DISCOVERY_MAX_DOMAINS` | Yes | `8` |
| `DISCOVERY_SUPPORTED_DOMAINS` | Yes | Comma-separated allowlist of hosts may be crawled. |
| `DISCOVERY_POLL_SECONDS` | Yes | `5` |
| `DISCOVERY_MAX_WAIT_SECONDS` | Yes | `300` |
| `DISCOVERY_MAX_RESPONSE_BYTES` | Yes | `200000` |
| `DISCOVERY_MAX_STORED_RESULTS` | Yes | `60` |
| `DISCOVERY_MAX_RETRIES` | Yes | `2` |

The legacy `SUPABASE_JWT_SECRET` is only for Supabase projects that still issue HS256 tokens. For asymmetric ES256/RS256 signing, the API retrieves public keys from:

```text
{SUPABASE_URL}/auth/v1/.well-known/jwks.json
```

Do not configure a service-role key unless a separately reviewed server-side feature explicitly requires it. Never expose it to the frontend.

## Frontend environment

Set in Vercel:

- `NEXT_PUBLIC_API_URL`: public backend base URL, e.g. `https://api.example.com`.
- `NEXT_PUBLIC_SUPABASE_URL`: Supabase project URL.
- `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`: Supabase publishable key.

Only public, non-secret values may use the `NEXT_PUBLIC_` prefix.

## Supabase Auth settings

1. Enable the intended sign-in providers.
2. Configure Site URL to the production frontend origin.
3. Add the production email confirmation/redirect URLs to the allowed redirect URL list.
4. Configure email delivery and test confirmation links.
5. Confirm the project's active JWT signing algorithm and that the public JWKS endpoint returns the corresponding key set.

## Database migration

Run migrations from the backend directory using the production `DATABASE_URL`:

```bash
alembic heads
alembic history
alembic current
alembic upgrade head
alembic current
```

The repository's known migration chain ends at `0007_retry_wait_status`. Verify the actual deployed head rather than assuming the database has been migrated. Back up production data before schema changes. Do not run autogenerate migrations as part of a routine deploy.

## Deployment order

1. Create/verify Supabase project and database backup/restore procedure.
2. Configure backend secrets and exact CORS origins.
3. Deploy backend and verify health.
4. Apply reviewed Alembic migrations and confirm current revision (should end at `0007_retry_wait_status`).
5. Configure Supabase Auth redirect URLs and email delivery.
6. Configure frontend environment variables and deploy Next.js.
7. Complete the smoke test below using a fresh test account.
8. Only then enable public signup or announce production availability.

## Release smoke test

- [ ] `GET /api/v1/health` returns healthy status without leaking configuration values.
- [ ] JWKS endpoint is reachable from the backend runtime.
- [ ] New user signup and email confirmation work with the production redirect.
- [ ] Login returns a usable access/refresh session.
- [ ] API accepts a valid ES256/RS256 token and rejects expired, wrong-issuer, wrong-audience, wrong-role, and invalid-signature tokens.
- [ ] Refresh and logout work; a cleared session cannot continue making authenticated requests.
- [ ] A user can create/read/update only their own profile.
- [ ] A user can save and delete their own Firecrawl credential; the raw key is never returned.
- [ ] Discovery succeeds using that user's Firecrawl key and persists a completed/failed job state.
- [ ] A second user cannot read or mutate the first user's jobs, credentials, opportunities, or applications.
- [ ] Matching returns stable, explainable results for a seeded profile and opportunity.
- [ ] Application tracker create, list, update, and delete work.
- [ ] Frontend production build and backend tests pass.
- [ ] Logs, error responses, and client bundles contain no secrets.

## Important operational checks

The current web deployment template starts a FastAPI process. Before relying on discovery at scale, verify that the discovery worker is durable across process restarts and that multiple instances cannot execute the same job concurrently. The M3 architecture uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` for atomic job claiming, with TTL-based leases so that crashed workers do not permanently block jobs.

Also verify database connection pool sizing against the selected Supabase pooler, configure backups and retention, monitor 5xx/error rates, and document an incident response/contact process.

## Security headers

### Backend (FastAPI)

All API responses include the following security headers:

| Header | Value | Condition |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Always |
| `X-Frame-Options` | `DENY` | Always |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Always |
| `Content-Security-Policy` | `default-src 'self'; ...` | Always, enforced (not Report-Only) |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | Production HTTPS only (`preload` is set by the frontend, not the backend) |

The CSP policy is configured in `backend/app/main.py` and includes `api.firecrawl.dev`, `*.supabase.co`, `*.supabase.in`, and `*.supabase.auth.cc` as trusted origins. It is enforced on every API response.

### Frontend (Next.js)

Security headers are configured in `frontend/next.config.ts` via the `async headers()` middleware. The same headers as the backend are applied at the edge:

| Header | Value |
|---|---|
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'unsafe-inline' [plus 'unsafe-eval' in development] https://*.supabase.co https://*.supabase.in https://*.supabase.auth.cc; style-src 'self' 'unsafe-inline' https://*.supabase.co https://*.supabase.in; img-src 'self' data: blob: https://*.supabase.co https://*.supabase.in; connect-src 'self' <NEXT_PUBLIC_API_URL origin> https://*.supabase.co https://*.supabase.in https://*.supabase.auth.cc; font-src 'self' https://*.supabase.co https://*.supabase.in; object-src 'none'; base-uri 'self'; frame-ancestors 'none'` |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains; preload` |

### Production prerequisites

- `ENVIRONMENT=production` must be set in the backend environment
- HTTPS must be enforced at the load balancer/CDN level
- CORS origins must be set to exact frontend deployment origins (e.g. `https://opportunity-hunter.vercel.app`)
- The Firecrawl encryption key must be set (`FIRECRAWL_ENCRYPTION_KEY`) for per-user credential encryption
- `DATABASE_URL` must be configured for worker processes
- `REDIS_URL` should be set for rate limiting (optional; local fallback available)

### Development

In development (`ENVIRONMENT=development`):

- `Strict-Transport-Security` header is omitted entirely
- `Content-Security-Policy` is enforced (not simplified) with the same trusted origins as production
- Headers are still applied for `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy`
- CORS allows `http://localhost:3000` and `http://127.0.0.1:3000`

### CORS configuration

- Backend CORS origins are configured via the `CORS_ORIGINS` environment variable
- Must be set to exact comma-separated origins with scheme and no trailing slash
- Example: `http://localhost:3000,http://127.0.0.1:3000`
- `allow_credentials=True` is used only with explicit origin lists (not `"*"`)

### Rate limiting

Rate limiting protects the API from abuse while remaining transparent to legitimate users.

- **Anonymous requests**: 200 requests per minute per IP (configured via `anon_rate_limit` and `anon_rate_limit_window`)
- **Authenticated requests**: 500 requests per minute per user (configured via `auth_rate_limit` and `auth_rate_limit_window`)
- **Auth endpoints**: 10 requests per minute per IP for brute-force protection (configured via `AUTH_ENDPOINT_RATE_LIMIT` and `AUTH_ENDPOINT_RATE_WINDOW` env vars)
- **Discovery endpoint**: 20 requests per hour per user (in addition to database-backed discovery quotas)

When the rate limit is exceeded, the API returns HTTP 429 with a `Retry-After` header indicating the time until the rate window resets. Rate limit headers are included in all responses:
- `X-RateLimit-Limit`: Maximum requests per window
- `X-RateLimit-Remaining`: Remaining requests in the current window
- `X-RateLimit-Reset`: Unix timestamp when the window resets

Redis is used as the distributed rate limit backend when available (`REDIS_URL` env var). If Redis is unavailable (local development or `REDIS_URL` not set), a per-process in-memory fallback is used that does not synchronize across instances. In production without Redis, rate limiting is enforced per-instance; for truly distributed limits, configure a Redis instance.

### Worker startup and supervision

The discovery worker is a dedicated, independent process (not part of the
FastAPI application). It claims pending jobs from PostgreSQL, executes them
through the existing discovery orchestrator, maintains lease heartbeats
during execution, and shuts down gracefully on SIGTERM/SIGINT.

#### Backend (FastAPI API)

Run the API to accept discovery job submissions:

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

#### Discovery worker

Run one or more worker instances independently. Each worker must have a
unique `DISCOVERY_WORKER_ID`:

```bash
cd backend
python -m app.workers.discovery_worker --worker-id worker-1
```

Override settings via environment variables or CLI flags:

| Variable / flag | Default | Description |
|---|---|---|
| `DISCOVERY_WORKER_ID` / `--worker-id` | auto-generated | Unique worker identifier; required for multi-worker deployments |
| `DISCOVERY_POLL_INTERVAL_SECONDS` / `--poll-interval` | `5` | Seconds between job-poll cycles |
| `DISCOVERY_WORKER_CONCURRENCY` / `--concurrency` | `1` | Jobs this worker processes concurrently |
| `DISCOVERY_SHUTDOWN_GRACE_SECONDS` / `--shutdown-grace` | `30` | Seconds to wait for an in-flight job on shutdown |

For parallelism, run multiple worker processes with distinct IDs (e.g.
`worker-1`, `worker-2`). PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`
guarantees no two workers claim the same active claim generation; no Redis
coordination is needed for job ownership.

#### Required environment variables for workers

A worker needs the same backend configuration as the API:

| Variable | Required | Notes |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string; worker connects directly to the database |
| `FIRECRAWL_ENCRYPTION_KEY` | Yes for credential decryption | 32-byte hex key; must match the API's key |
| `ENVIRONMENT` | No | `development` or `production` |

The worker reads per-user Firecrawl credentials from the database (subject to
RLS) and decrypts them with `FIRECRAWL_ENCRYPTION_KEY`. It never logs
credentials or sensitive user data.

#### Job lifecycle and recovery

- **Claiming**: A worker atomically claims the oldest eligible
  `pending` or `retry_wait` job (where `next_retry_at` is in the past)
  using `SELECT ... FOR UPDATE SKIP LOCKED`. The claim sets
  `claimed_by`, `claim_expires_at` (TTL = 600s), increments
  `claim_generation` (fencing token), and sets `status` to `running`.
- **Heartbeat**: While a job executes, an independent thread refreshes
  `claim_expires_at` every 30 seconds so the lease does not expire.
- **Execution**: `execute_job` runs the Firecrawl extraction, handles
  retries with exponential backoff, and transitions the job to
  `completed`, `retry_wait`, `failed`, or `cancelled`. It re-validates
  fencing before persisting any final state.
- **Claim release**: On completion/failure/cancellation, the claim is
  released (`claimed_by` and `claim_expires_at` cleared) so another worker
  can claim the next job.
- **Stale-worker protection**: If a worker's lease expires (crash), another
  worker can re-claim the job. The original worker's `execute_job` detects
  the `claim_generation` mismatch and raises `DiscoveryJobStaleError`,
  preventing result overwrite.
- **Restart recovery**: Pending jobs survive worker restarts — they remain
  in the database and are claimed by any worker on the next poll cycle.
- **Graceful shutdown**: On SIGTERM/SIGINT, the worker stops claiming new
  jobs and waits for the in-flight job to finish within
  `DISCOVERY_SHUTDOWN_GRACE_SECONDS` (default 30s). In-progress jobs keep
  their claims until the TTL expires if the process is force-killed.

#### Concurrency behavior

- **Single worker**: Processes jobs sequentially (one at a time).
- **Multiple workers**: Each process runs its own claim-execute loop.
  PostgreSQL row-level locking with `SKIP LOCKED` ensures mutual exclusion
  on active claims. No worker can process a job another worker has claimed
  with a newer generation.

#### RLS and security

The worker connects as a normal application database role (`NOBYPASSRLS`).
It establishes `app.user_id` context from each job's `user_id` before every
transaction, resets it after each job, and never uses a superuser
connection. All existing RLS policies continue to enforce user isolation.


### Rollback

- Roll back the application release to the last known-good build.
- Do not automatically downgrade database migrations during an application rollback.
- Restore database backups only after assessing data loss and migration compatibility.
- Rotate compromised credentials and encryption keys under a documented recovery procedure.
