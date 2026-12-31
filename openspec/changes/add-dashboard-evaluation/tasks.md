# Tasks

## 1. Browser access
- [x] 1.1 Test and implement scoped local login, expiry, replay prevention, origin and CSRF checks, rate limits, logout and Redis failure. Verify CLI authentication remains compatible.
- [x] 1.2 Scaffold apps/web with locked React, Vite and TypeScript dependencies, same-origin routing and typed API errors. Test direct navigation and inspect the built bundle for secrets.

## 2. Reviewer workflow
- [x] 2.1 Build accessible search and detail with exact filters, fixture labels, provenance and unknowns. Test loading, empty, retry, fallback, stale responses, revocation and session expiry.
- [x] 2.2 Build protected demo submission and job lookup. Test idempotent retries, partial success, pending enrichment, null counters, polling cancellation and resume.

## 3. Evaluation
- [x] 3.1 Freeze 20 graded synthetic briefs and stable ID mapping. Unit test metrics against hand-calculated examples including denied creators, short result lists and no-match cases.
- [x] 3.2 Implement the three-mode runner, citation and policy checks, bounded local benchmarks and reproducible artifacts. Test corpus drift, branch failure, leakage and interrupted publication.
- [x] 3.3 Add the protected latest-report endpoint and evaluation screen. Verify missing, invalid, inaccessible and measured reports, timestamps, sample counts and limitations.

## 4. Local release verification
- [x] 4.1 Run a clean locked install, migrations, seed, replay, enrichment, discovery and benchmark on isolated services. Record query plans, review the diff and scan for secrets. Run Ruff, mypy, full tests, frontend lint, type checks, tests and production build.
- [x] 4.2 Verify keyboard and narrow-screen flows against the running app. Capture sanitized screenshots and a two-minute local walkthrough. Document startup, API changes, benchmark reproduction, rollback, decisions and failed or skipped checks.
- [x] 4.3 Validate both OpenSpec changes and reconcile only verified Phase 4 items. Keep deployment, external outreach and unperformed review or recording steps unchecked.
