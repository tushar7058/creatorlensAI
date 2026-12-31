# Tasks

## 1. Backend and access

- [x] 1.1 Add failing tests for disabled configuration, session-only access, role revocation, CSRF, strict input and zero unauthorized outbound calls.
- [x] 1.2 Add typed optional web settings, availability flag and isolated YouTube route with existing request bounds and error contracts.
- [x] 1.3 Test and implement shared Redis reservations including concurrent last slot, Pacific day rollover and outage handling.
- [x] 1.4 Mock official search responses and implement bounded HTTPX access, schema validation, canonical links, ordered repeated channels, empty results and safe upstream error mapping.
- [x] 1.5 Verify no query or key leakage, result persistence, worker jobs or AI calls. Exercise authenticated discovery with empty creator tables and regression-test local search.

## 2. Dashboard

- [x] 2.1 Add browser tests for explicit source selection, disclosure, independent forms, stale requests, logout, unavailable service, quota, errors and empty results.
- [x] 2.2 Implement accessible source controls, attributed video and channel links, observation dates, safe text and source-specific labels. Verify mobile and keyboard use.

## 3. Release verification

- [x] 3.1 Update README, API contracts, decisions, deployment guide, .env.example and Render web secret instructions. Document privacy, terms, branding, quota allocation, key restrictions and rollback.
- [x] 3.2 Run locked installs, Ruff, mypy, isolated Python integrations, web lint, Playwright and production build. Check logs and browser assets for secrets.
- [ ] 3.3 Record deployment readiness and any unverified external behavior. Only with authorized quota, perform one public-query smoke test and verify working source links. Keep live rollout separate.
