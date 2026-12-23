# Database

## Overview

OpportunityHunter AI uses PostgreSQL (via Supabase) as the persistent data store. All data is modeled using SQLAlchemy 2.0+ ORM with Alembic migrations.

## Schema

### Tables (6 application tables)

| Table | Primary Key | Key Columns | Relationships |
|-------|-------------|-------------|---------------|
| `user_profiles` | `user_id` | `full_name`, `skills` (JSON), `experience_level`, `remote_preference`, `created_at`, `updated_at` | — |
| `user_api_credentials` | `(user_id, provider)` | `encrypted_key`, `nonce`, `tag`, `algorithm`, `key_version`, `associated_data`, `is_active` | — |
| `discovery_jobs` | `id` | `user_id`, `category`, `status`, `attempt_count`, `max_attempts`, `next_retry_at`, `claimed_by`, `claim_expires_at`, `claim_generation`, `last_error`, `started_at`, `completed_at` | — |
| `opportunities` | `id` | `fingerprint`, `source_domain`, `is_public`, `verification_status`, `last_verified_at`, `verification_evidence`, `verification_failure_reason` | — |
| `opportunity_sources` | `id` | `opportunity_id`, `discovery_job_id`, `user_id`, `source_url`, `source_domain`, `raw_content_hash` | FK: `opportunity_id → opportunities.id`, `discovery_job_id → discovery_jobs.id`, `user_id → user_profiles.user_id` |
| `user_applications` | `id` | `user_id`, `opportunity_id`, `status`, `applied_date`, `deadline`, `notes` | FK: `user_id → user_profiles.user_id`, `opportunity_id → opportunities.id` |

### New columns in `discovery_jobs` (Migration 0006)

| Column | Type | Description |
|--------|------|-------------|
| `attempt_count` | `INTEGER` | Monotonically incremented per attempt; reset on status change to `pending` |
| `max_attempts` | `INTEGER` | Maximum retry attempts from `discovery_max_retries` config (default: `2`) |
| `next_retry_at` | `TIMESTAMPTZ` | Earliest timestamp this job may be retried; `NULL` when not applicable |
| `claimed_by` | `VARCHAR(36)` | `user_id` or worker identifier that currently claims this job; `NULL` when unclaimed |
| `claim_expires_at` | `TIMESTAMPTZ` | Lease expiration; after this time the claim is stale and can be re-assigned |
| `claim_generation` | `INTEGER` | Monotonically increasing fencing token; every successful claim increments it |
| `last_error` | `TEXT` | Last error message from failed attempt; persisted for diagnostics |
| `started_at` | `TIMESTAMPTZ` | Timestamp when job transitioned to `'running'` state |

(Existing columns remain unchanged: `id`, `user_id`, `category`, `keywords`, `skills`, `locations`, `remote_preference`, `experience_level`, `max_results`, `source_domains`, `status`, `external_job_id`, `cancel_requested`, `total_pages`, `completed_pages`, `result_count`, `credits_used`, `error_message`, `results`, `created_at`, `updated_at`, `completed_at`.)

### Row-Level Security (RLS)

All 6 application tables have RLS enforced. Policies enforce user isolation:

- **`user_profiles`**: Owners (`app_runtime`) can CRUD; workers (`discovery_worker`, `verification_worker`) can SELECT where `user_id = current_setting('app.user_id', true)`
- **`user_api_credentials`**: Owners can CRUD; workers can SELECT where `user_id = current_setting('app.user_id', true)`
- **`discovery_jobs`**: Owners can CRUD; workers can SELECT/INSERT/UPDATE where `user_id = current_setting('app.user_id', true)` — RLS enforced, **NOBYPASSRLS**
- **`opportunities`**: Public opportunities (`is_public = TRUE`) readable by all; private opportunities readable/updatable only by owner via `OpportunitySource` relationship
- **`opportunity_sources`**: Owners can CRUD; workers can SELECT where `user_id = current_setting('app.user_id', true)`
- **`user_applications`**: Owners can CRUD where `user_id = current_setting('app.user_id', true)`

### 4 Database Roles

| Role | Description | Bypass RLS |
|------|-------------|------------|
| `rls_admin` | Full access for migration/admin tasks | No |
| `app_runtime` | Normal operations; `NOBYPASSRLS` enforced | **No** (RLS always active) |
| `discovery_worker` | Job processing; limited table access | **No** |
| `verification_worker` | Opportunity verification; read-only on opportunities, column-level UPDATE on verification fields | **No** |

### Connection

`DATABASE_URL` env var format: `postgresql+psycopg2://USER:PASSWORD@host:port/db`

Connection must be configured before running DB-backed routes. Raises `DatabaseNotConfiguredError` if `DATABASE_URL` is not set.

### Migrations

Alembic migration chain: `0001_phase2_users` → `0002_discovery_jobs` → `0003_opportunities` → `0004_application_tracker` → `0005_rls_and_roles` → `0006_job_claims_and_lifecycle` → `0007_retry_wait_status`

Do not run `alembic revision --autogenerate` as a routine step. New migrations must be reviewed and committed with their model changes.

### Discovery worker coordination (M3)

- **Atomic claiming**: `SELECT ... FOR UPDATE SKIP LOCKED` ensures no two workers claim the same job.
- **Claim lease**: TTL-based (`claim_expires_at`), refreshed via `heartbeat()`. If lease expires, another worker can re-claim.
- **Fencing token**: `claim_generation` (monotonically increasing) prevents stale workers from operating on a job they no longer own.
- **Retry scheduling**: Retryable errors move the job to `retry_wait` with `next_retry_at` set. A separate mechanism re-queues jobs when `next_retry_at <= NOW()`.
- **Per-user quotas**: `_count_active()` and `_count_created_today()` continue to enforce `discovery_max_concurrent_jobs` and `discovery_daily_quota`.
- **No Redis dependency for job ownership** — coordination is purely PostgreSQL. Redis (from M2) is used only for rate limiting.