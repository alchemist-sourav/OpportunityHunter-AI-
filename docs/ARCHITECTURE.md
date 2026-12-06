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
5. Crawled pages and extracted fields are untrusted external data. Validate URLs, cap payload sizes, normalize fields, and do not execute returned content.

## Discovery lifecycle

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  running --> completed
  running --> failed
  queued --> cancelled
  running --> cancelled
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```

A discovery request creates a persisted job. The orchestration service calls the external crawler, extracts candidate opportunities, normalizes and deduplicates them, records source/verification metadata, and stores results. The API exposes job state and results to the owning user.

## Matching

The current matcher is deterministic and explainable. It scores profile-to-opportunity fit using configured dimensions (skills, experience, role, location, opportunity type, and compensation where available). It is a ranking aid, not a guarantee of eligibility or an employment recommendation.

## Operational limitation

The current discovery orchestration must be evaluated under process restarts and concurrent workers before multi-instance production scaling. A database-backed job record alone does not guarantee durable execution; use a dedicated worker/queue architecture if jobs must survive web process termination.
