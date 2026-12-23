# API Reference

## Base URL

${NEXT_PUBLIC_API_URL}/api/v1 (e.g., `http://localhost:8000/api/v1`)

## Health

| Method | Route | Auth | Description |
|--------|-------|------|-------------|
| GET | `/health` | No | Health check returning app status, database/firecrawl/auth configuration |

## Authentication

| Method | Route | Auth | Description |
|--------|-------|------|-------------|
| GET | `/auth/me` | Yes | Return current authenticated user profile |

## Profile

| Method | Route | Auth | Request | Response | Description |
|--------|-------|------|---------|----------|-------------|
| GET | `/profile` | Yes | — | `ProfileResponse` | Get profile for authenticated user |
| POST | `/profile` | Yes | `ProfileCreate` | `ProfileResponse` | Create profile (if none exists) or update |
| PATCH | `/profile` | Yes | `ProfileUpdate` | `ProfileResponse` | Update profile (partial fields) |
| DELETE | `/profile` | Yes | — | `204 No Content` | Delete profile |

## Firecrawl Credentials

| Method | Route | Auth | Request | Response | Description |
|--------|-------|------|---------|----------|-------------|
| GET | `/credentials/firecrawl/status` | Yes | — | `FirecrawlCredentialStatus` | Check if Firecrawl credential is configured |
| PUT | `/credentials/firecrawl` | Yes | `FirecrawlCredentialPut` | `FirecrawlCredentialStored` | Store/rotate encrypted Firecrawl API key |
| DELETE | `/credentials/firecrawl` | Yes | — | `FirecrawlCredentialStatus` | Delete stored credential |

## Discovery

| Method | Route | Auth | Query/Request | Response | Description |
|--------|-------|------|---------------|----------|-------------|
| POST | `/discovery/search` | Yes | `DiscoverySearchRequest` | `DiscoveryJobResponse` | Create new discovery job |
| GET | `/discovery/{job_id}` | Yes | — | `DiscoveryJobResponse` | Get job status and results |
| POST | `/discovery/{job_id}/cancel` | Yes | — | `DiscoveryCancelResponse` | Cancel active discovery job |
| GET | `/discovery` | Yes | `limit`, `offset` | `DiscoveryHistoryResponse` | List user's discovery jobs |

## Opportunities

| Method | Route | Auth | Query/Request | Response | Description |
|--------|-------|------|---------------|----------|-------------|
| GET | `/opportunities` | Yes | filters (category, verification_status, source_domain, location, remote_preference, skills, search, is_public, limit, offset) | `OpportunityListResponse` | List opportunities (user's owned + public) |
| GET | `/opportunities/{opportunity_id}` | Yes | — | `OpportunityResponse` | Get single opportunity detail |
| PATCH | `/opportunities/{opportunity_id}/publish` | Yes | `is_public: bool` | `OpportunityListItem` | Toggle is_public status |
| POST | `/opportunities/extract/{job_id}` | Yes | `OpportunityExtractRequest` | `OpportunityExtractResponse` | Extract results from completed discovery job |
| POST | `/opportunities/{opportunity_id}/verify` | Yes | — | `OpportunityVerifyResponse` | Verify opportunity via URL checks |
| POST | `/opportunities/verify/batch` | Yes | `OpportunityVerifyRequest` | `OpportunityVerifyResponse` | Batch verify multiple opportunities |
| GET | `/opportunities/{opportunity_id}/sources` | Yes | — | `OpportunitySourcesResponse` | Get source URLs for opportunity |

## Public Opportunities (No Auth)

| Method | Route | Response | Description |
|--------|-------|----------|-------------|
| GET | `/public/opportunities` | `OpportunityListResponse` | Browse public opportunities only; no authentication required |
| GET | `/public/opportunities/{opportunity_id}` | `PublicOpportunityDetail` | Get single public opportunity detail |

## Matching

| Method | Route | Auth | Query/Request | Response | Description |
|--------|-------|------|---------------|----------|-------------|
| GET | `/matching/recommendations` | Yes | filters (min_score, limit, offset, opportunity_type, location, remote_preference, skills, min_salary, max_salary) | `MatchingRecommendationsResponse` | Get ranked opportunity recommendations for user |
| GET | `/matching/{opportunity_id}` | Yes | — | `MatchDetailResponse` | Get detailed match explanation for specific opportunity |
| POST | `/matching/recalculate` | Yes | `RecalculateRequest` | `MatchingRecalculateResponse` | Recalculate all matches for user |

## Applications

| Method | Route | Auth | Request | Response | Description |
|--------|-------|------|---------|----------|-------------|
| GET | `/applications` | Yes | `limit`, `offset` | `ApplicationListResponse` | List user's applications |
| POST | `/applications` | Yes | `ApplicationCreate` | `ApplicationResponse` | Save opportunity to application tracker |
| GET | `/applications/{application_id}` | Yes | — | `ApplicationResponse` | Get specific application |
| PATCH | `/applications/{application_id}` | Yes | `ApplicationUpdate` | `ApplicationResponse` | Update application status/notes |
| DELETE | `/applications/{application_id}` | Yes | — | `204 No Content` | Delete application |

## Error Response Envelope

All API errors follow one of two formats:

**AppException format:**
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

## Query Parameters Pagination

List endpoints support `limit` and `offset` parameters:

| Endpoint | Limit Default | Limit Range | Offset Default |
|----------|--------------|-------------|----------------|
| `/discovery` | 20 | Not enforced | 0 |
| `/opportunities` | 20 | ge 1 le 100 | 0 |
| `/applications` | 50 | ge 1 le 200 | 0 |
| `/matching/recommendations` | 20 | ge 1 le 100 | 0 |

## Authentication

All protected endpoints derive `user_id` from verified Supabase JWT token via `get_current_user()` dependency. Token must be Bearer scheme in `Authorization` header. `role` must be `"authenticated"` → otherwise 403 Forbidden.

## Public Endpoints (No Auth)

- `/api/v1/health`
- `/api/v1/public/opportunities` and `/{opportunity_id}`
- `/api/v1/discovery/{job_id}/cancel` — Requires authentication; only the job owner or an authenticated worker can cancel.
