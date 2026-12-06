# Deployment and release checklist

This document describes a deployment path, not a claim that a live deployment has already been verified. Complete every gate before enabling public signups.

## Services

- **Frontend:** Vercel, Next.js deployment.
- **Backend:** Render, FastAPI web service.
- **Database and identity:** Supabase PostgreSQL and Supabase Auth.
- **Crawling:** Firecrawl, with each user providing their own API key.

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

Only publishable values may use the `NEXT_PUBLIC_` prefix.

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

The repository's known migration chain ends at `0004_application_tracker`. Verify the actual deployed head rather than assuming the database has been migrated. Back up production data before schema changes. Do not run autogenerate migrations as part of a routine deploy.

## Deployment order

1. Create/verify Supabase project and database backup/restore procedure.
2. Configure backend secrets and exact CORS origins.
3. Deploy backend and verify health.
4. Apply reviewed Alembic migrations and confirm current revision.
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

The current web deployment template starts a FastAPI process. Before relying on discovery at scale, verify that the discovery worker is durable across process restarts and that multiple instances cannot execute the same job concurrently. Add a dedicated worker/queue and distributed rate limiting before scaling beyond a single API instance.

Also verify database connection pool sizing against the selected Supabase pooler, configure backups and retention, monitor 5xx/error rates, and document an incident response/contact process.

## Rollback

- Roll back the application release to the last known-good build.
- Do not automatically downgrade database migrations during an application rollback.
- Restore database backups only after assessing data loss and migration compatibility.
- Rotate compromised credentials and encryption keys under a documented recovery procedure.
