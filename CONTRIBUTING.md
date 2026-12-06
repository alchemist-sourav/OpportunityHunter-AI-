# Contributing to OpportunityHunter AI

Thanks for helping improve OpportunityHunter AI. The project includes a FastAPI API, Supabase authentication integration, encrypted per-user Firecrawl credentials, discovery and matching workflows, an application tracker, and a Next.js web client. Production readiness is still being validated; please keep documentation and claims aligned with behavior that has actually been tested.

## Development setup

Follow the root [README](README.md) for prerequisites, environment variables, and local setup.

## Workflow

1. Fork the repository and create a focused branch: `feat/<topic>`, `fix/<topic>`, or `docs/<topic>`.
2. Keep changes scoped; avoid unrelated formatting or dependency upgrades.
3. Add or update tests for behavior changes.
4. Run backend tests: `cd backend && python -m pytest`.
5. Run frontend checks: `cd frontend && npm ci && npm run typecheck && npm run build`.
6. Update README or docs when setup, API behavior, security assumptions, or configuration changes.
7. Open a pull request with the problem, implementation summary, risks, and exact verification commands/results.

## Security requirements

- Never commit `.env`, `.env.local`, access tokens, passwords, service-role keys, Firecrawl keys, or encryption keys.
- Never expose server secrets through `NEXT_PUBLIC_*`, API responses, browser storage, or logs.
- Preserve user-level ownership checks on every private resource.
- Treat crawled web content as untrusted input. Maintain domain validation and SSRF protections.
- Do not weaken JWT signature, issuer, audience, expiry, or role validation.
- Do not rotate the credential encryption key without a data migration plan.

## Code conventions

- Python: type hints, explicit schemas, small services, and structured error handling.
- TypeScript: strict types, App Router conventions, and client components only when required.
- Tests: deterministic, isolated, and free of real credentials/network dependencies.
- Migrations: hand-review generated SQL and test upgrade paths on a clean database.

## Pull request checklist

- [ ] Tests added or updated.
- [ ] Backend tests pass.
- [ ] Frontend typecheck and production build pass.
- [ ] No secrets or local environment files are included.
- [ ] User ownership and authorization are preserved.
- [ ] Documentation reflects the actual behavior.
- [ ] Deployment or migration impact is described.

## License

By contributing, you agree that your contributions are licensed under Apache-2.0.
