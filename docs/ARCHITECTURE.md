# Architecture

## System context

OpportunityHunter AI separates browser concerns, identity, application API, persistent data, and external crawling.

```mermaid
flowchart TB
  Browser[Next.js browser client]
  Identity[Supabase Auth]
  API[FastAPI application]
  Postgres[(Supabase PostgreSQL)]
  Cipher[Credential encryption service]
  Crawl[Firecrawl API]
  Match[Matching service]

  Browser -->|Sign in / refresh| Identity
  Browser -->|Bearer JWT| API
  API -->|JWKS public signing keys| Identity
  API --> Postgres
  API --> Cipher
  Cipher --> Postgres
  API --> Crawl
  API --> Match
  Match --> Postgres
  Browser -->|Profile, opportunities, applications| API
```

## Trust boundaries

1. Browser-visible configuration is limited to the API base URL and Supabase project URL/publishable key.
2. Supabase access tokens are untrusted until the API validates the signing algorithm, signature, issuer, audience, expiry, subject, and role.
3. Every private database operation must be scoped to the authenticated subject identifier.
4. Firecrawl credentials are encrypted before persistence and decrypted only in server-side execution paths.
5. Crawled pages and extracted fields are untrusted external data. Validate URLs, cap payload sizes, normalize fields, and do not execute returned data.

## Durable job architecture (M3)

Jobs are persisted in PostgreSQL and coordinated via atomic PostgreSQL operations. No Redis-based job ownership.

### Job states

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> running
  running --> completed
  running --> failed
  running --> retry_wait
  retry_wait --> pending
  retry_wait --> failed
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```

### Job lifecycle

1. **Creation**: `create_job()` persists a `DiscoveryJob` with `status='pending'`, `attempt_count=0`, `max_attempts` from config, and no claim.
2. **Atomic claiming**: A worker calls `claim_job()` which uses `SELECT ... FOR UPDATE SKIP LOCKED` to atomically claim a pending job. The claim includes:
   - `claimed_by`: worker identifier
   - `claim_expires_at`: lease timeout (10 min, TTL-based)
   - `claim_generation`: monotonically increasing fencing token
   - `status` → `'running'`, `started_at` ← now, `attempt_count` incremented
3. **Execution**: `execute_job()` runs the discovery extraction. On completion, the job transitions to `completed`. On retryable error, it transitions to `retry_wait` with `next_retry_at` set. On permanent error, it transitions to `failed`.
4. **Heartbeat**: Workers refresh `claim_expires_at` every 30 seconds while a job is running. If the lease expires (worker crashes), another worker can re-claim the job.
5. **Cancellation**: `cancel_job()` moves `pending` and `retry_wait` jobs to `cancelled` immediately; a running job honors `cancel_requested` and exits gracefully on its next iteration.
6. **Recovery**: If a worker crashes, its claim's TTL expires. The job returns to `pending` status (if `retry_wait`) or stays `failed`. Another worker can then re-claim it.

### Key invariants

- **No two workers claim the same job concurrently** — `SKIP LOCKED` guarantees mutual exclusion.
- **A worker must not update a job it does not claim** — every completion/failure/heartbeat validates `claimed_by`.
- **Claim generation prevents stale operations** — `claim_generation` increments on each successful claim; a worker that re-reads the job can detect if its claim has been superseded.
- **Per-user quotas and RLS are preserved** — all operations respect `app.user_id` context and the existing `jobs_own` RLS policy.
- **No Redis dependency for job ownership** — Redis is used only for rate limiting (M2); job coordination is purely PostgreSQL.

## Discovery lifecycle (updated)

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  running --> completed
  running --> failed
  running --> cancelled
  queued --> cancelled
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```

A discovery request creates a persisted job. The worker calls `claim_job()` to atomically claim it, then `execute_job()` to run the extraction. Results are stored in the job record. The API exposes job state and results to the owning user.

## Matching

The current matcher is deterministic and explainable. It scores profile-to-opportunity fit using configured dimensions (skills, experience, role, location, opportunity type, and compensation where available). It is a ranking aid, not a guarantee of eligibility or an employment recommendation.

## Operational limitation

There is no standalone worker CLI in the repository. The API process (`uvicorn app.main:app`) exposes the discovery orchestrator functions (`claim_job`, `execute_job`, `heartbeat`, `release_claim`, `cancel_job`) through HTTP endpoints. Job coordination uses PostgreSQL via `SELECT ... FOR UPDATE SKIP LOCKED`; claims have TTL-based leases so that crashed workers do not permanently block jobs. The platform remains free and open-source, without requiring a paid third-party queue service.

## RLS and multi-tenancy

All 6 application tables have RLS enabled. Policies enforce user isolation via `app.user_id = current_setting('app.user_id', true)`. The `discovery_worker` role has `NOBYPASSRLS` and limited table access (`SELECT, INSERT, UPDATE ON discovery_jobs WHERE user_id = current_setting('app.user_id', true)`). Workers must establish user context for each job independently and must never reuse a previous user's database context.

## Operational checks

- Verify worker role permissions and `NOBYPASSRLS` behavior.
- Monitor claim TTL expirations and stale-worker recovery.
- Ensure `DATABASE_URL` is configured for worker processes.
- Configure `REDIS_URL` for rate limiting (optional; local fallback available).
- Monitor `app.user_id` context lifecycle across worker process restarts.

(End of file)