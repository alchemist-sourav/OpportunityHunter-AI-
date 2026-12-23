# Changelog

All notable changes to OpportunityHunter AI will be documented in this file.

## Format

This project adheres to [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

### Unreleased

## [1.6.0] - 2026-12-06

### Added
- Row-Level Security (RLS) policies on all 6 application tables
- 4 database roles: `rls_admin`, `app_runtime` (NOBYPASSRLS), `discovery_worker`, `verification_worker`
- `app.user_id` context propagation via `SET LOCAL` in SQLAlchemy sessions
- `session_with_user_context()` context manager for RLS-aware database operations
- Enhanced JWT authentication with `set_user_context()` in FastAPI dependencies
- Matching service updated to use `session_with_user_context()` for RLS compliance
- Extraction orchestrator updated to use `session_with_user_context()` for RLS compliance
- Verification orchestrator updated to use `session_with_user_context()` for RLS compliance
- Database migration `0005_rls_and_roles.py` added with role creation and RLS policies
- Backend test suite expanded with RLS security tests
- Fixed private opportunity exclusion in matching recommendations
- Removed arbitrary matching score multipliers; scoring based on documented weights only
- Application tracker count query now includes status filter
- Frontend: Bearer token-only authentication (no cookie `credentials: "include"` mismatch)
- Frontend: Public endpoints require no auth; private endpoints require Bearer token
- Frontend types aligned with backend OpenAPI schema
- Security headers added via SecurityMiddleware (HSTS, X-Content-Type-Options, X-Frame-Options)
- Data purge policy operational with backup verification
- OpenAPI schema matches frontend types (zero critical mismatches)
- Full API manually verified (all 30 endpoints, auth flow, public vs private)
- Health endpoint reports all configurations correctly

### Changed
- Database roles and RLS enforcement architecture overhaul
- Matching engine: private opportunities now included for owner; excluded for others
- Application CRUD: status workflow enforcement with valid transition validation
- Frontend authentication flow: `sessionStorage` + Bearer header; no `localStorage` token read
- Documentation restructuring: consolidated duplicate files, removed obsolete audit reports

### Fixed
- Race conditions in discovery concurrency/quota checks (BUG-005)
- Private opportunity exposure in matching (BUG-009)
- Count query status filter (BUG-010)
- In-memory rate limiting on public endpoints (BUG-011)
- `completed_at` set on all job exit paths (BUG-006)
- Key version fallback in credential decryption
- Specific exception handling (not bare Exception) (TD-008)
- Status workflow enforcement in application tracker (TD-005)
- Profile create-as-update semantics (BUG-008)
- Cookie/vsBearer mismatch in application API
- TD-002: duplicate keys in role_matcher.py
- TD-004: weight inconsistency in scoring.py

### Security
- RLS policies enforce user isolation across all 6 application tables
- `NOBYPASSRLS` enforced for normal runtime role
- Credential encryption key rotation design using existing `key_version` column
- Dual-key support during transition period
- Security headers: HSTS, X-Content-Type-Options, X-Frame-Options
- No secrets in logs or API responses

### Fixed (Technical Debt)
- Fixed `completed_at` on all job exit paths
- Fixed `updated` and `skipped` lists properly populated in extraction response
- Per-document timeout enforced in extraction
- Credential decryption handles key version fallback
- Specific exception handling (not bare Exception)
- User's own private opportunities appear in matching recommendations
- No other users' private opportunities included in results
- Scoring based on explainable factors only (no arbitrary multipliers)
- All recommendation endpoints filter by `user_id` from JWT
- RLS enforcement consistent with matching logic

## [1.5.0] - 2026-11-01

### Added
- Initial release of OpportunityHunter AI
- FastAPI backend with 10 API routers
- Next.js frontend with 13 routes
- Supabase JWT authentication integration
- Per-user Firecrawl BYOK credential storage (AES-256-GCM)
- Discovery job orchestration with daemon threads
- Explainable matching engine (skills + experience + role + location + salary)
- Application tracker with status workflow
- Public opportunity explorer

### Security
- JWT verification chain (signature, issuer, audience, expiry, role)
- AES-256-GCM encryption for Firecrawl credentials
- Domain allowlist for discovery crawler
- SSRF protection via `validate_public_url()`

### Fixed
- [List any bug fixes from 1.5.0]
