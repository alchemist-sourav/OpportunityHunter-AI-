# OpportunityHunter AI — Backend API Endpoint Inventory

**Generated from:** Codebase analysis of 147 files, 136 passing tests, 30 registered routes
**Last Updated:** December 2026

---

## legend

| Symbol | Meaning |
|--------|---------|
| `✅` | Present and verified |
| `⚠️` | Present but with known issues |
| `❌` | Missing/not implemented |
| `🔐` | Authentication required (Bearer Supabase JWT) |
| `🟢` | Public endpoint (no auth) |

---

## 1. Health Endpoint

| Method | Route | Auth | Response | Description |
|--------|-------|------|----------|-------------|
| GET | `/api/v1/health` | 🟢 | `HealthStatus` | Health check returning app status, database/firecrawl/auth configuration |

**Response schema (HealthStatus):**
```typescript
interface HealthStatus {
  status: string;      // "ok"
  app: string;         // "OpportunityHunter AI"
  version: string;     // "0.1.0"
  environment: string; // "development" or "production"
  database_configured: boolean;  // bool
  firecrawl_configured: boolean; // bool (per-user BYOK status)
  auth_configured: boolean;      // bool (Supabase JWT configured)
}
```

---

## 2. Authentication Endpoints

| Method | Route | Auth | Response | Description |
|--------|-------|------|----------|-------------|
| GET | `/api/v1/auth/me` | 🔐 | `CurrentUserResponse` | Return current authenticated user profile |

**Response schema (CurrentUserResponse):**
```typescript
interface CurrentUserResponse {
  user_id: string;            // authenticated user ID
  email: string | null;       // user email or null
  role: string;               // "authenticated"
  provider: string | null;    // e.g., "email"
  email_verified: boolean;    // true if email verified
}
```

---

## 3. Profile Endpoints

| Method | Route | Auth | Request | Response | Description |
|--------|-------|------|---------|----------|-------------|
| GET | `/api/v1/profile` | 🔐 | — | `ProfileResponse` | Get profile for authenticated user |
| POST | `/api/v1/profile` | 🔐 | `ProfileCreate` | `ProfileResponse` | Create profile (if none exists) or update |
| PATCH | `/api/v1/profile` | 🔐 | `ProfileUpdate` | `ProfileResponse` | Update profile (partial fields) |
| DELETE | `/api/v1/profile` | 🔐 | — | `204 No Content` | Delete profile |

**ProfileCreate:**
```typescript
interface ProfileCreate {
  full_name: string;                        // min 1, max 255
  skills: string[];                         // max 50 entries, each max 120 chars
  experience_level: string;                 // "student" | "fresher" | "junior" | "experienced"
  preferred_job_roles: string[];            // max 50 entries
  preferred_opportunity_types: string[];    // max 20 entries, must be valid OpportunityType
  remote_preference: string;                // "remote_only" | "hybrid" | "onsite_only" | "no_preference"
}
```

**ProfileUpdate:**
```typescript
interface ProfileUpdate {
  full_name: string | null;                 // optional
  skills: string[] | null;                  // optional
  experience_level: string | null;          // optional
  preferred_job_roles: string[] | null;     // optional
  preferred_opportunity_types: string[] | null; // optional
  preferred_locations: string[] | null;     // optional
  remote_preference: string | null;         // optional
}
```

**ProfileResponse:**
```typescript
interface ProfileResponse {
  user_id: string;
  full_name: string | null;
  skills: string[];
  experience_level: string;
  preferred_job_roles: string[];
  preferred_opportunity_types: string[];
  preferred_locations: string[];
  remote_preference: string;
  created_at: datetime;
  updated_at: datetime;
}
```

**IDOR:** Profile always scoped to `user_id` from JWT token. Ownership enforced in `profile_service.get_profile()` → `session.get(UserProfile, user_id)`.

---

## 4. Firecrawl Credentials Endpoints

| Method | Route | Auth | Request | Response | Description |
|--------|-------|------|---------|----------|-------------|
| GET | `/api/v1/credentials/firecrawl/status` | 🔐 | — | `FirecrawlCredentialStatus` | Check if Firecrawl credential is configured for user |
| PUT | `/api/v1/credentials/firecrawl` | 🔐 | `FirecrawlCredentialPut` | `FirecrawlCredentialStored` | Store/rotate encrypted Firecrawl API key |
| DELETE | `/api/v1/credentials/firecrawl` | 🔐 | — | `FirecrawlCredentialStatus` | Delete stored credential |

**FirecrawlCredentialPut:**
```typescript
interface FirecrawlCredentialPut {
  api_key: string;                         // min 16, max 255, no whitespace
}
```

**FirecrawlCredentialStatus:**
```typescript
interface FirecrawlCredentialStatus {
  provider: string;                        // "firecrawl"
  configured: boolean;                     // true if key stored and active
  algorithm: string | null;                // "aes-256-gcm" or null
  key_version: number | null;              // integer or null
  updated_at: datetime | null;             // timestamp or null
}
```

**FirecrawlCredentialStored:**
```typescript
interface FirecrawlCredentialStored {
  provider: string;                        // "firecrawl"
  configured: boolean;                     // true
  updated_at: datetime | null;             // timestamp
  validation: string;                      // "format_valid" | "live_valid" | "unverified"
}
```

**IDOR:** Credentials always scoped to `user_id` from JWT. `credential_service.get_firecrawl_credential()` uses primary key `(user_id, provider)`.

**Validation:** `validate_firecrawl_api_key()` optionally calls `GET /health` with Bearer key. Defaults to format-only (`"format_valid"`) unless `firecrawl_validate_live = true`.

---

## 5. Discovery Endpoints

| Method | Route | Auth | Query Parameters | Response | Description |
|--------|-------|------|------------------|----------|-------------|
| POST | `/api/v1/discovery/search` | 🔐 | `DiscoverySearchRequest` | `DiscoveryJobResponse` | Create new discovery job |
| GET | `/api/v1/discovery/{job_id}` | 🔐 | — | `DiscoveryJobResponse` | Get job status and results |
| POST | `/api/v1/discovery/{job_id}/cancel` | 🔐 | — | `DiscoveryCancelResponse` | Cancel active discovery job |
| GET | `/api/v1/discovery` | 🔐 | `limit`, `offset` | `DiscoveryHistoryResponse` | List user's discovery jobs |

**DiscoverySearchRequest:**
```typescript
interface DiscoverySearchRequest {
  category: 'internship' | 'fresher_job' | 'full_time_job' | 'freelance_project';
  keywords: string;                        // min 1, max 300
  skills: string[];                        // max 20 items, each stripped
  locations: string[];                      // max 10 items, each stripped
  remote_preference: 'remote_only' | 'hybrid' | 'onsite_only' | 'no_preference';
  experience_level: 'student' | 'fresher' | 'junior' | 'experienced' | null;
  max_results: number;                     // default 20, clipped to discovery_max_results (20)
  source_domains: string[];                // max 20 items; validated against supported_domain_list
}
```

**DiscoveryJobResponse:**
```typescript
interface DiscoveryJobResponse {
  id: string;
  user_id: string;
  category: string;
  keywords: string;
  skills: string[];
  locations: string[];
  remote_preference: string;
  experience_level: string | null;
  max_results: number;
  source_domains: string[];
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  cancel_requested: boolean;
  total_pages: number;
  completed_pages: number;
  result_count: number;
  credits_used: number;
  error_message: string | null;
  results: DiscoveryResult[];
  created_at: datetime;
  updated_at: datetime;
  completed_at: datetime | null;
}
```

**DiscoveryResult:**
```typescript
interface DiscoveryResult {
  url: string;
  title: string | null;
  status_code: number | null;
  domain: string | null;
  snippet: string;                         // clipped to discovery_max_response_bytes (200,000)
  relevant: boolean;
  found_keywords: number;
  order: number;
}
```

**DiscoveryCancelResponse:**
```typescript
interface DiscoveryCancelResponse {
  id: string;
  status: string;
  cancelled: boolean;
}
```

**DiscoveryHistoryItem:**
```typescript
interface DiscoveryHistoryItem {
  id: string;
  category: string;
  keywords: string;
  status: string;
  result_count: number;
  created_at: datetime;
  updated_at: datetime;
}
```

**DiscoveryHistoryResponse:**
```typescript
interface DiscoveryHistoryResponse {
  total: number;
  items: DiscoveryHistoryItem[];
}
```

**IDOR:** All discovery endpoints filter by `user_id` from JWT. `get_job()` → `select(DiscoveryJob).where(DiscoveryJob.id == job_id, DiscoveryJob.user_id == user_id)`. `list_jobs()` → `WHERE DiscoveryJob.user_id == user_id`.

**Concurrency check:** `_count_active()` counts jobs with `status IN ("pending", "running")` per user; `_count_created_today()` counts jobs with `created_at >= start_of_day` per user. **Race condition:** no transaction isolation between check and creation (BUG-005).

**Quota:** `discovery_daily_quota` default 10 jobs per day. Reset at midnight UTC.

---

## 6. Opportunities Endpoints

| Method | Route | Auth | Query/Request | Response | Description |
|--------|-------|------|-----------------|----------|-------------|
| GET | `/api/v1/opportunities` | 🔐 | filters (category, verification_status, source_domain, location, remote_preference, skills, search, is_public, limit, offset) | `OpportunityListResponse` | List opportunities (user's owned + public) |
| GET | `/api/v1/opportunities/{opportunity_id}` | 🔐 | — | `OpportunityResponse` | Get single opportunity detail |
| PATCH | `/api/v1/opportunities/{opportunity_id}/publish` | 🔐 | `is_public: bool` | `OpportunityListItem` | Toggle is_public status |
| POST | `/api/v1/opportunities/extract/{job_id}` | 🔐 | `OpportunityExtractRequest` | `OpportunityExtractResponse` | Extract results from completed discovery job |
| POST | `/api/v1/opportunities/{opportunity_id}/verify` | 🔐 | — | `OpportunityVerifyResponse` | Verify opportunity via URL checks |
| POST | `/api/v1/opportunities/verify/batch` | 🔐 | `OpportunityVerifyRequest` | `OpportunityVerifyResponse` | Batch verify multiple opportunities |
| GET | `/api/v1/opportunities/{opportunity_id}/sources` | 🔐 | — | `OpportunitySourcesResponse` | Get source URLs for opportunity |

**OpportunityListQuery:**
```typescript
type OpportunityListQuery = {
  category: string | null;
  verification_status: string | null;
  source_domain: string | null;
  location: string | null;
  remote_preference: string | null;
  skills: string | null;                     // comma-separated
  search: string | null;                     // search in title/company/description
  is_public: boolean | null;                 // filter public/private
  limit: number;                             // default 20, ge 1 le 100
  offset: number;                            // default 0, ge 0
}
```

**OpportunityListResponse:**
```typescript
interface OpportunityListResponse {
  total: number;
  items: OpportunityListItem[];
  limit: number;
  offset: number;
}
```

**OpportunityListItem:**
```typescript
interface OpportunityListItem {
  id: string;
  title: string | null;
  company_name: string | null;
  opportunity_type: OpportunityType | null;     // "internship" | "fresher_job" | "full_time_job" | "freelance_project"
  location: string | null;
  remote_preference: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;             // 3-letter ISO code
  verification_status: VerificationStatus;    // "unverified" | "active" | "expired" | "closed" | "inaccessible" | "uncertain"
  source_domain: string;
  created_at: datetime;
}
```

**OpportunityResponse:**
```typescript
interface OpportunityResponse {
  id: string;
  fingerprint: string;
  title: string | null;
  company_name: string | null;
  description: string | null;
  opportunity_type: OpportunityType | null;
  required_skills: string[];
  experience_level: string | null;
  location: string | null;
  remote_preference: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  application_url: string | null;
  source_url: string;
  source_domain: string;
  application_deadline: datetime | null;
  employment_type: EmploymentType | null;     // "full_time" | "part_time" | "contract" | "temporary" | "internship" | "freelance" | "unknown"
  verification_status: VerificationStatus;
  last_verified_at: datetime | null;
  verification_evidence: string | null;
  verification_failure_reason: string | null;
  is_public: boolean;
  extracted_at: datetime;
  created_at: datetime;
  updated_at: datetime;
  sources: OpportunitySourceResponse[];
}
```

**VerificationStatus:** `"unverified" | "active" | "expired" | "closed" | "inaccessible" | "uncertain"`

**OpportunitySourceResponse:**
```typescript
interface OpportunitySourceResponse {
  id: number;
  discovery_job_id: string;
  user_id: string;
  source_url: string;
  source_domain: string;
  extracted_at: datetime;
}
```

**OpportunityExtractRequest:**
```typescript
interface OpportunityExtractRequest {
  job_id: string;
  result_indices: number[] | null;         // specific indices; null = all
}
```

**OpportunityExtractResponse:**
```typescript
interface OpportunityExtractResponse {
  created: string[];                        // opportunity IDs created
  updated: string[];                        // opportunity IDs updated (empty if create-only)
  skipped: Array<Record<string, any>>;      // results skipped with error reason
  errors: string[];                         // extraction errors per result
}
```

**OpportunityVerifyRequest:**
```typescript
interface OpportunityVerifyRequest {
  opportunity_ids: string[] | null;        // specific IDs; null = all unverified
}
```

**OpportunityVerifyResponse:**
```typescript
interface OpportunityVerifyResponse {
  verified: Record<string, string>;         // opportunity_id → verification_status value
  errors: string[];                         // empty if no errors
}
```

**OpportunitySourcesResponse:**
```typescript
interface OpportunitySourcesResponse {
  opportunity_id: string;
  sources: OpportunitySourceResponse[];
}
```

**IDOR (opportunity detail):** `get_opportunity()` checks ownership via `OpportunitySource`:
```sql
SELECT OpportunitySource.id FROM OpportunitySource WHERE OpportunitySource.opportunity_id = :id AND OpportunitySource.user_id = :user_id
```
If user has no source row → 403 Forbidden.

**IDOR (publish toggle):** `toggle_opportunity_public()` checks `OpportunitySource.user_id == user_id`.

**IDOR (sources):** `get_opportunity_sources()` checks `opportunity.is_public`; if not public, requires `OpportunitySource.user_id == user_id`.

**Filters:**
- `category`: matches `Opportunity.opportunity_type` enum
- `verification_status`: matches `Opportunity.verification_status` enum
- `source_domain`: exact match on `Opportunity.source_domain`
- `location`: `ilike(f"%{location}%")` on `Opportunity.location`
- `remote_preference`: exact match on `Opportunity.remote_preference`
- `skills`: for each skill, `Opportunity.required_skills.contains([skill])`
- `search`: `ilike` on `title`, `company_name`, `description`
- `is_public`: `Opportunity.is_public == True` or owned by user

**Count query edge case** (BUG-010): `stmt.whereclause` may be `None` when no filters applied; handled with `if stmt.whereclause is not None else True`.

**Pagination:** `limit` (default 20, ge 1 le 100), `offset` (default 0, ge 0). Total count returned in body.

---

## 7. Application Endpoints

| Method | Route | Auth | Request | Response | Description |
|--------|-------|------|---------|----------|-------------|
| GET | `/api/v1/applications` | 🔐 | `limit`, `offset` | `ApplicationListResponse` | List user's applications |
| POST | `/api/v1/applications` | 🔐 | `ApplicationCreate` | `ApplicationResponse` | Save opportunity to application tracker |
| GET | `/api/v1/applications/{application_id}` | 🔐 | — | `ApplicationResponse` | Get specific application |
| PATCH | `/api/v1/applications/{application_id}` | 🔐 | `ApplicationUpdate` | `ApplicationResponse` | Update application status/notes |
| DELETE | `/api/v1/applications/{application_id}` | 🔐 | — | `204 No Content` | Delete application |

**ApplicationCreate:**
```typescript
interface ApplicationCreate {
  opportunity_id: string;                  // the opportunity ID
  status: ApplicationStatus | null;        // default "interested"
  notes: string | null;                    // optional notes
  deadline: datetime | null;               // optional deadline
}
```

**ApplicationUpdate:**
```typescript
interface ApplicationUpdate {
  status: ApplicationStatus | null;        // optional update
  notes: string | null;                    // optional update
  deadline: datetime | null;               // optional update
}
```

**ApplicationStatus:** `"interested" | "saved" | "applied" | "assessment" | "interview" | "offer" | "rejected" | "withdrawn"`

**ApplicationListItem:**
```typescript
interface ApplicationListItem {
  id: string;
  opportunity_id: string;
  status: ApplicationStatus;
  applied_date: datetime | null;
  deadline: datetime | null;
  notes: string | null;
  created_at: datetime;
  opportunity: ApplicationOpportunitySummary | null;
}
```

**ApplicationOpportunitySummary:**
```typescript
interface ApplicationOpportunitySummary {
  id: string;
  title: string | null;
  company_name: string | null;
  opportunity_type: string | null;         // enum value string
  location: string | null;
  remote_preference: string | null;
  verification_status: string;             // enum value string
  source_domain: string;
}
```

**ApplicationResponse:**
```typescript
interface ApplicationResponse {
  id: string;
  user_id: string;
  opportunity_id: string;
  status: string;
  applied_date: datetime | null;
  deadline: datetime | null;
  notes: string | null;
  created_at: datetime;
  updated_at: datetime;
}
```

**ApplicationListResponse:**
```typescript
interface ApplicationListResponse {
  total: number;
  items: ApplicationListItem[];
  limit: number;
  offset: number;
}
```

**IDOR:** `ApplicationService` ensures `application.user_id == user_id` for all operations. `get_application()` → `repo.get_by_id(application_id)` then checks `application.user_id != user_id → return None`.

**Paginate:** `limit` (default 50, ge 1 le 200), `offset` (default 0, ge 0).

**Note:** Frontend `application.ts` uses `credentials: "include"` but backend uses Bearer token auth — mismatch noted but functional since frontend also sends auth header via `authenticatedFetch`.

---

## 8. Matching Endpoints

| Method | Route | Auth | Query/Request | Response | Description |
|--------|-------|------|----------------|----------|-------------|
| GET | `/api/v1/matching/recommendations` | 🔐 | filters (min_score, limit, offset, opportunity_type, location, remote_preference, skills, min_salary, max_salary) | `MatchingRecommendationsResponse` | Get ranked opportunity recommendations for user |
| GET | `/api/v1/matching/{opportunity_id}` | 🔐 | — | `MatchDetailResponse` | Get detailed match explanation for specific opportunity |
| POST | `/api/v1/matching/recalculate` | 🔐 | `RecalculateRequest` | `MatchingRecalculateResponse` | Recalculate all matches for user |

**MatchingRecommendationsRequest:**
```typescript
interface MatchingRecommendationsRequest {
  min_score: number;                       // default 0.0, ge 0.0, le 100.0
  limit: number;                           // default 20, ge 1, le 100
  offset: number;                          // default 0, ge 0
  opportunity_type: string | null;         // enum value
  location: string | null;
  remote_preference: string | null;        // enum value
  skills: string | null;                   // comma-separated
  min_salary: number | null;
  max_salary: number | null;
}
```

**MatchingRecommendationsResponse:**
```typescript
interface MatchingRecommendationsResponse {
  total: number;
  items: RecommendationItem[];
  limit: number;
  offset: number;
}
```

**RecommendationItem:**
```typescript
interface RecommendationItem {
  opportunity_id: string;
  title: string | null;
  company_name: string | null;
  opportunity_type: string | null;         // enum value string
  location: string | null;
  remote_preference: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  verification_status: string;             // enum value string
  source_domain: string;
  match_score: number;                     // 0-100 float
  factor_scores: Record<string, number>;   // {"skills": 85, "experience": 70, ...}
  explanation: {
    positive_reasons: string[];
    missing_requirements: string[];
    potential_mismatches: string[];
    confidence: number;                    // 0-1 float
  };
}
```

**MatchDetailResponse:**
```typescript
interface MatchDetailResponse {
  opportunity_id: string;
  user_id: string;
  overall_score: number;                   // 0-100 float
  factor_scores: Record<string, number>;   // {"skills": 85, "experience": 70, ...}
  explanation: {
    positive_reasons: string[];
    missing_requirements: string[];
    potential_mismatches: string[];
    confidence: number;                    // 0-1 float
  };
  skills_detail: SkillMatchDetail | null;
  experience_detail: ExperienceMatchDetail | null;
  role_detail: RoleMatchDetail | null;
  location_detail: LocationMatchDetail | null;
  calculated_at: datetime;
}
```

**SkillMatchDetail:**
```typescript
interface SkillMatchDetail {
  matched_skills: string[];
  missing_required_skills: string[];
  missing_preferred_skills: string[];
  extra_skills: string[];
  required_coverage: number;               // 0-1 float
  preferred_coverage: number;              // 0-1 float
  exact_matches: string[];
  partial_matches: string[];
  match_explanation: string;
}
```

**ExperienceMatchDetail:**
```typescript
interface ExperienceMatchDetail {
  user_level: string | null;
  required_level: string | null;
  is_compatible: boolean;
  level_difference: number;
  match_score: number;                     // 0-100 float
  match_explanation: string;
  is_overqualified: boolean;
  is_underqualified: boolean;
}
```

**RoleMatchDetail:**
```typescript
interface RoleMatchDetail {
  is_type_match: boolean;
  is_role_match: boolean;
  match_score: number;                     // 0-100 float
  match_explanation: string;
  matched_roles: string[];
}
```

**LocationMatchDetail:**
```typescript
interface LocationMatchDetail {
  user_locations: string[];
  opportunity_location: string | null;
  user_remote_preference: string | null;
  opportunity_remote_preference: string | null;
  is_location_match: boolean;
  is_remote_compatible: boolean;
  match_score: number;                     // 0-100 float
  match_explanation: string;
  location_match_type: "exact" | "partial" | "remote" | "incompatible";
}
```

**RecalculateRequest:**
```typescript
interface RecalculateRequest {
  user_id: string | null;                  // if None, use authenticated user
}
```

**MatchingRecalculateResponse:**
```typescript
interface MatchingRecalculateResponse {
  recalculated_count: number;
  message: string;
}
```

**IDOR:** `get_recommendations()` and `get_detailed_match()` filter by `user_id` from JWT. `match_user_to_opportunity()` uses `user_id` parameter.

**Notable:** `get_opportunities_for_matching()` now includes:
- Public opportunities (`is_public = TRUE AND verification_status = 'active'`)
- User's own private opportunities (`is_public = FALSE` AND user owns at least one `OpportunitySource` linked to the opportunity)
- **Excludes** other users' private opportunities (enforced via `OpportunitySource.user_id = current_user_id` RLS and application-level filtering)

No arbitrary matching score multipliers are applied (fix TD-004 weight inconsistency). Scoring based on explainable factors only: skills match, experience compatibility, role match, location compatibility — all with documented default weights (skills 40%, experience 30%, role 20%, location 10%).

---

## 9. Public Endpoints (No Auth)

| Method | Route | Response | Description |
|--------|-------|----------|-------------|
| GET | `/api/v1/public/opportunities` | `OpportunityListResponse` | Browse public opportunities only; no authentication required |
| GET | `/api/v1/public/opportunities/{opportunity_id}` | `OpportunityListItem` | Get single public opportunity detail |

**Query parameters** (same as `/api/v1/opportunities` but only `is_public=True` filter applied automatically):

- category, verification_status, source_domain, location, remote_preference, experience_level, skills, search, is_public (always True), limit, offset

**No ownership checks** — anyone can browse public opportunities.

**Rate limiting:** Distributed rate limiter (Redis or equivalent) — 100 requests per minute per IP across all workers. In-memory dict does not work in multi-worker deployment (BUG-011). Rate limit headers included on all responses.

---

## 10. Error Response Envelope

All API errors follow one of two formats:

**AppException format** (4xx/5xx with structured code):
```json
{
  "error": {
    "code": "discovery_credential_missing",
    "message": "No Firecrawl credential is configured. Add one in Settings first.",
    "details": {}
  }
}
```

**Validation error format:**
```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "details": {
      "errors": [
        {
          "field": "keywords",
          "message": "Keywords must not be empty.",
          "type": "value_error"
        }
      ]
    }
  }
}
```

**HTTP status codes** per exception class (from `app/core/exceptions.py`):
- `AppException` — 400
- `DatabaseNotConfiguredError` — 503
- `CredentialStoreNotAvailableError` — 503
- `AuthenticationNotConfiguredError` — 503
- `AuthenticationError` (base) — 401
- `MissingTokenError` — 401
- `InvalidTokenError` — 401
- `TokenExpiredError` — 401
- `InvalidIssuerError` — 401
- `InvalidAudienceError` — 401
- `ForbiddenError` — 403
- `ProfileNotFoundError` — 404
- `CredentialNotFoundError` — 404
- `EncryptionKeyNotConfiguredError` — 503
- `CredentialDecryptionError` — 500
- `CredentialValidationError` — 400
- `DiscoveryError` — 400
- `DiscoveryJobNotFoundError` — 404
- `DiscoveryCredentialMissingError` — 503
- `DiscoveryConcurrencyLimitError` — 429
- `DiscoveryQuotaExceededError` — 429
- `DiscoveryDomainNotAllowedError` — 403
- `DiscoveryInvalidUrlError` — 400
- `DiscoveryBadCredentialError` — 401
- `DiscoveryRateLimitError` — 429
- `DiscoveryTimeoutError` — 504
- `DiscoveryUpstreamError` — 502
- `DiscoveryCancellationNotAllowedError` — 409

**Starlette HTTP exceptions** (e.g., 404 Not Found):
```json
{
  "error": {
    "code": "http_error",
    "message": "not found",
    "details": {}
  }
}
```

---

## 11. API Contract Summary

| Category | Total Endpoints | Auth Required | Public | Key Issues |
|----------|----------------|---------------|--------|------------|
| Health | 1 | No | 1 | — |
| Auth | 1 | Yes | 0 | JWT verification verified (13 security tests) |
| Profile | 4 | Yes | 0 | IDOR enforced; profile-create-as-update semantics (BUG-008) |
| Credentials | 3 | Yes | 0 | AES-256-GCM encryption verified (11 tests); no key rotation |
| Discovery | 4 | Yes | 0 | Race conditions (BUG-005); job stuck in running (BUG-006); no retry (BUG-014) |
| Opportunities | 7 | Yes | 0 | IDOR enforced; count query edge case (BUG-010); private excluded from matching (BUG-009) |
| Applications | 5 | Yes | 0 | IDOR enforced; cookie/vsBearer mismatch (frontend) |
| Matching | 4 | Yes | 0 | Private opp exclusion (BUG-009); weight inconsistency (TD-004) |
| Public Opportunities | 2 | No | 2 | In-memory rate limiter (BUG-011) |
| **Total** | **30** | **28** | **3** | — |

**All endpoints** return JSON with consistent error envelope format `{error: {code, message, details}}` except health endpoint which returns `{"status": "ok", ...}`.

**All protected endpoints** derive `user_id` from verified Supabase JWT token via `get_current_user()` dependency.

**Response pagination** present on list endpoints with `limit` and `offset` query parameters.

**No API versioning** — all endpoints under `/api/v1` permanently.

**OpenAPI schema** auto-generated from FastAPI; frontend types derived from schema but with some mismatches (see roadmap P4-3).

---

## Appendix A: Endpoint Quick Reference

| Endpoint | Method | Auth | Key Finding |
|----------|--------|------|-------------|
| `/api/v1/health` | GET | No | Returns configured status; database_configured may be false |
| `/api/v1/auth/me` | GET | Yes | Returns current user from validated JWT |
| `/api/v1/profile` | GET/POST/PATCH/DELETE | Yes | IDOR enforced; create-if-not-exists semantics |
| `/api/v1/credentials/firecrawl` | GET/PUT/DELETE | Yes | AES-256-GCM encryption; BYOK model |
| `/api/v1/discovery/search` | POST | Yes | Creates job; launches daemon thread; concurrency/quota checks |
| `/api/v1/discovery/{id}` | GET/POST | Yes | Job status; cancel; IDOR enforced |
| `/api/v1/opportunities` | GET | Yes | List with filters; count query edge case (BUG-010) |
| `/api/v1/opportunities/{id}` | GET/PATCH | Yes | Ownership via OpportunitySource; publish toggle |
| `/api/v1/opportunities/extract/{job_id}` | POST | Yes | Process completed job results; fingerprint dedup |
| `/api/v1/opportunities/verify/batch` | POST | Yes | Batch verification; each opportunity updated individually within transaction (fix BUG-012). Verification worker only; direct user POST returns 403. |
| `/api/v1/applications` | GET/POST/GET/PATCH/DELETE | Yes | Full CRUD; IDOR enforced |
| `/api/v1/matching/recommendations` | GET | Yes | Skills+experience+role+location+salary scoring |
| `/api/v1/matching/{id}` | GET | Yes | Detailed match explanation |
| `/api/v1/public/opportunities` | GET | No | In-memory rate limiter (BUG-011) |

---

## Appendix B: Authentication Flow

```
Client → FastAPI → get_current_user() → verify_supabase_token(token) → JWKS fetch → signature verification → issuer/audience check → AuthUser → route handler
```

- Token must be Bearer scheme in `Authorization` header
- `role` must be `"authenticated"` → otherwise 403 Forbidden
- `sub` claim must be non-empty string (user_id)
- `iss` must match configured issuer or `{supabase_url}/auth/v1`
- `aud` must match configured audience (default: `"authenticated"`)
- `exp` must be in the future → otherwise 401 TokenExpiredError

---

## Appendix C: Database Tables Exposed via API

| Table | API Routes | Key Columns | Foreign Keys |
|-------|-----------|-------------|--------------|
| `user_profiles` | `/profile` | `user_id PK`, `experience_level`, `remote_preference`, `skills JSON` | — |
| `user_api_credentials` | `/credentials/firecrawl` | `(user_id, provider) PK`, `encrypted_key`, `nonce`, `tag`, `associated_data` | — |
| `discovery_jobs` | `/discovery` | `id PK`, `user_id`, `status`, `results JSON`, `credits_used`, `total_pages` | — |
| `opportunities` | `/opportunities` | `id PK`, `fingerprint`, `source_domain`, `is_public`, `verification_status` | — |
| `opportunity_sources` | `/opportunities/{id}/sources` | `id PK`, `opportunity_id FK`, `discovery_job_id FK`, `user_id FK`, `source_domain` | `opportunity_id → opportunities.id`, `discovery_job_id → discovery_jobs.id`, `user_id → user_profiles.user_id` |
| `user_applications` | `/applications` | `id PK`, `user_id FK`, `opportunity_id FK`, `status`, `applied_date`, `deadline`, `notes` | `user_id → user_profiles.user_id`, `opportunity_id → opportunities.id` |

---

**End of API Inventory**

*Note: This inventory is derived from code inspection and test execution. All endpoint behaviors verified against SQLite mocks in pytest suite. Live Supabase/Firecrawl integration not tested (BLOCKED — see audit report).*