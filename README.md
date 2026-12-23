# OpportunityHunter AI

**Discover, evaluate, and track opportunities in one private workspace.**

OpportunityHunter AI is an open-source platform for discovering jobs, internships, grants, and freelance opportunities; extracting structured listings; matching them against a user's profile; and managing applications. It is designed for self-hosting and uses a Bring Your Own Key (BYOK) model for Firecrawl.

> **Status: production hardening — not yet production certified.** Core API, discovery, matching, application tracking, Supabase authentication integration, encrypted per-user Firecrawl credentials, and the web application are present. A production deployment still requires a real Supabase environment, database migration verification, end-to-end browser testing, and successful CI. Do not treat a successful build as proof of operational readiness.

## Product capabilities

- Supabase email authentication and authenticated user workspace.
- User profile with skills, experience, target roles, opportunity types, and locations.
- Per-user Firecrawl API key storage encrypted at rest with AES-256-GCM.
- Firecrawl-powered opportunity discovery, job status/history, and cancellation.
- Structured opportunity extraction, normalization, deduplication, and verification metadata.
- Rule-based explainable opportunity matching and recommendations.
- Public opportunity explorer and private application tracker.
- Self-hostable FastAPI backend and Next.js frontend.

## Architecture

```mermaid
flowchart LR
  U[User] --> FE[Next.js Web App]
  FE -->|Supabase Auth| SA[Supabase Auth]
  FE -->|Bearer access token| API[FastAPI API]
  API -->|JWKS signature verification| SA
  API --> DB[(Supabase PostgreSQL)]
  API --> ENC[Encrypted user credentials]
  API --> DISC[Discovery orchestrator]
  DISC --> FC[Firecrawl API]
  DISC --> EX[Extract and normalize]
  EX --> DB
  DB --> MATCH[Explainable matching]
  MATCH --> FE
  FE --> TRACK[Application tracker]
  TRACK --> API
```

### Request and discovery flow

```mermaid
sequenceDiagram
  participant User
  participant Web as Next.js
  participant Auth as Supabase Auth
  participant API as FastAPI
  participant DB as PostgreSQL
  participant FC as Firecrawl

  User->>Web: Sign in
  Web->>Auth: Email/password authentication
  Auth-->>Web: Access + refresh tokens
  Web->>API: API request + Bearer access token
  API->>Auth: Resolve signing key from JWKS
  API->>API: Verify signature, issuer, audience, expiry
  API->>DB: Read user profile and encrypted BYOK credential
  User->>Web: Start opportunity discovery
  Web->>API: Create discovery job
  API->>FC: Crawl permitted sources
  FC-->>API: Page content
  API->>API: Extract, normalize, deduplicate, verify
  API->>DB: Persist opportunities and job state
  API-->>Web: Job status and results
```

### Technology

| Layer | Technology |
|---|---|
| Web | Next.js App Router, React, TypeScript, Tailwind CSS |
| API | Python, FastAPI, Pydantic |
| Database | PostgreSQL / Supabase |
| ORM and migrations | SQLAlchemy, Alembic |
| Authentication | Supabase Auth; asymmetric JWT verification via JWKS |
| Discovery | Firecrawl API, user-provided keys |
| Credential encryption | AES-256-GCM |
| Tests | TypeScript checks and Next.js production build validation (no automated test suite is shipped; builds/typecheck are the quality gates) |
| License | Apache-2.0 |

## Repository structure

```text
backend/
  app/
    api/             HTTP routers and dependencies
    core/            Settings, auth, exceptions, logging and redaction
    database/        SQLAlchemy engine and session management
    models/          Persistence models
    schemas/         Request and response schemas
    services/        Profiles, credentials, discovery and applications
    matching/        Explainable matching engine
    scrapers/        Firecrawl integration and extraction pipeline
  alembic/           Reviewed database migrations
frontend/
  app/               Next.js routes
  components/        Auth, workspace, discovery and tracker UI
  lib/               API clients and Supabase auth helpers
docs/                Deployment and architecture documentation
.github/workflows/   CI checks
```

## Local development

### Prerequisites

- Python 3.11+ (CI currently targets Python 3.12)
- Node.js 22+
- npm
- A Supabase project for real authentication and PostgreSQL integration
- A Firecrawl API key for live discovery (optional for UI and unit tests)

### 1. Clone

```bash
git clone https://github.com/alchemist-sourav/OpportunityHunter-AI-.git
cd OpportunityHunter-AI-
```

### 2. Backend

Windows PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Set the backend environment variables described below, then:

```bash
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API health: http://127.0.0.1:8000/api/v1/health  
Interactive API docs are enabled only outside production: http://127.0.0.1:8000/docs

### 3. Frontend

```bash
cd frontend
npm ci
```

Create `.env.local`:

```dotenv
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=YOUR_SUPABASE_PUBLISHABLE_KEY
```

Then:

```bash
npm run dev
npm run typecheck
npm run build
```

Open http://localhost:3000.

## Environment configuration

Backend `backend/.env` (never commit this file):

| Variable | Required | Purpose |
|---|---:|---|
| `DATABASE_URL` | Yes for DB-backed routes | SQLAlchemy PostgreSQL URL. URL-encode reserved password characters. |
| `SUPABASE_URL` | Yes | Project URL; used to locate the Auth JWKS endpoint. |
| `SUPABASE_JWT_ISSUER` | No | Defaults to `{SUPABASE_URL}/auth/v1`. |
| `SUPABASE_JWT_AUDIENCE` | No | Defaults to `authenticated`. |
| `SUPABASE_JWT_SECRET` | Legacy only | Only for explicitly configured legacy HS256 projects; not needed for asymmetric signing keys. |
| `FIRECRAWL_ENCRYPTION_KEY` | Yes for BYOK storage | 32-byte key encoded as 64 hexadecimal characters. Keep stable; rotating it requires re-encrypting stored credentials. |
| `FIRECRAWL_API_KEY` | No | Optional server-level key; normal product usage is per-user BYOK. |
| `CORS_ORIGINS` | Yes in production | Comma-separated exact frontend origins. |
| `ENVIRONMENT` | No | Set to `production` in production. |
| `DEBUG` | No | Must remain `false` in production. |
| `REDIS_URL` | No | Redis URL for distributed rate limiting. If unset, a per-process in-memory fallback is used. |

Frontend `frontend/.env.local`:

- `NEXT_PUBLIC_API_URL`
- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`

Only Supabase's publishable key belongs in browser-exposed variables. Never put database credentials, service-role keys, JWT secrets, Firecrawl keys, or encryption keys in `NEXT_PUBLIC_*`.

## Security notes

- API requests require a Supabase access token; the API validates signature, issuer, audience, expiry, subject, and role.
- Asymmetric Supabase signing keys are resolved from `/auth/v1/.well-known/jwks.json`; legacy HS256 is supported only when an explicit legacy secret is configured.
- Firecrawl keys are encrypted server-side and scoped to the owning user.
- Never log or return credentials or access tokens.
- Keep CORS restricted to the actual deployed frontend origins.
- Review `SECURITY.md` before reporting or handling vulnerabilities.

## Database migrations

The current migration chain is:

`0001_phase2_users` → `0002_discovery_jobs` → `0003_opportunities` →
`0004_application_tracker` → `0005_rls_and_roles` →
`0006_job_claims_and_lifecycle` → `0007_retry_wait_status`

Inspect before applying:

```bash
cd backend
alembic heads
alembic history
alembic current
alembic upgrade head
```

Migration `0005_rls_and_roles` creates PostgreSQL roles (`rls_admin`, `app_runtime`, `discovery_worker`, `verification_worker`) and enables row-level security on all six application tables. Migration `0006_job_claims_and_lifecycle` adds durable job claiming columns (`attempt_count`, `next_retry_at`, `claimed_by`, `claim_expires_at`, `claim_generation`, `last_error`, `started_at`). Migration `0007_retry_wait_status` adds `retry_wait` to the discovery job status check constraint.

Do not run `alembic revision --autogenerate` as a routine setup step. New migrations must be reviewed and committed with their model changes.

## Background jobs (M3)

Discovery jobs are durable background units coordinated entirely in PostgreSQL — no Celery, RabbitMQ, Kafka, or Redis-based job ownership. The repository does not ship a standalone worker CLI; run the API with:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Job lifecycle is managed through the discovery orchestrator (`claim_job`, `execute_job`, `heartbeat`, `release_claim`, `cancel_job`) invoked via the API:

- `POST /api/v1/discovery/search` creates a job (`status='pending'`).
- `claim_job()` claims a pending job atomically with `SELECT ... FOR UPDATE SKIP LOCKED`, sets a TTL-based lease, and increments `attempt_count`.
- `execute_job()` runs the Firecrawl extraction and transitions the job to `completed`, `retry_wait` (with `next_retry_at`), `failed`, or `cancelled`.
- `heartbeat()` refreshes the claim lease while a job runs; expired leases let another process re-claim the job.
- `GET /api/v1/discovery/{job_id}` returns job state and results to the owning user only.

Job state, claims, and per-user isolation are enforced by the database schema, check constraints, and RLS policies.

## CI and quality gates

The GitHub Actions workflow runs Alembic migration validation, backend linting (ruff), frontend typecheck, and frontend production build. No automated test suite is shipped; CI green does not replace a real Supabase login, database migration, Firecrawl crawl, or multi-user authorization test.

## Deployment

Deployment templates are provided for Render (API) and Vercel (web). Configure secrets in each provider's environment settings, apply migrations against the intended Supabase database, and run the production smoke tests before opening public signups. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Roadmap

- [x] API foundation, database models and migrations
- [x] Supabase authentication integration and user-scoped API
- [x] Encrypted per-user Firecrawl BYOK storage
- [x] Discovery, extraction, opportunity normalization and matching
- [x] Public explorer and application tracking API/UI
- [x] CI and initial deployment templates
- [ ] Confirm asymmetric JWKS authentication against the live Supabase project
- [ ] Verify clean-database migrations and production DB connectivity
- [ ] Complete browser E2E tests for signup, email confirmation, login, refresh and logout
- [ ] Verify discovery end-to-end using a real user-owned Firecrawl key
- [ ] Add durable background job execution and operational monitoring before scaling
- [ ] Complete accessibility, rate-limit, backup/restore and incident-response review

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and focused pull requests are welcome.

## License

Apache-2.0. See [LICENSE](LICENSE).
