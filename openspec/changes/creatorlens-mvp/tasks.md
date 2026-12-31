# Implementation checklist

Completed items describe local verification. Phase 5 tracks the Render production scope.

## Phase 0 — scaffold (1–2 hours)
- [x] Initialize Git, uv workspace and package configuration, lock dependencies.
- [x] Add Compose Postgres/pgvector and Redis health checks, .env.example, secret ignore.
- [x] Add typed config, API health endpoints, baseline tests and CI.
- [x] Run dependency/install, lint and test checks.

## Phase 1 — ingestion (4–6 hours)
- [x] Implement migrations, repository and policy models.
- [x] Generate 12 fictional creators, 60 content records and explicit fixture grants/denials.
- [x] Validate batch, implement stable identities, hash versions, rejects and counters.
- [x] Implement job/outbox, dispatcher, Celery worker lease/retry and status API.
- [x] Verify identical replay, changed record, conflict and duplicate processing.

## Phase 2 — AI intelligence (3–5 hours)
- [x] Define extraction schema/provider interface and fixture provider.
- [x] Implement evidence validation and bounded retry.
- [x] Build policy-gated embedding and creator profile aggregation.
- [x] Verify stale versions, denied input and malformed outputs.
Live text and embeddings move to Phase 5. Multimedia is deferred.

## Phase 3 — discovery (3–5 hours)
- [x] Full-text and exact vector candidate queries with hard filters.
- [x] RRF and creator grouping with cited explanation.
- [x] Search/detail API; unknown/deny and degraded mode behavior.
- [x] Integration tests with real Postgres pgvector.
- [ ] Optional: structured parser and LangGraph bounded workflow.

## Phase 4 — demo and release (4–6 hours)
- [x] Minimal React screens, errors, fixture labels and actual data.
- [x] Labeled query set, baseline comparisons and benchmark output.
- [ ] PR review, full tests, migration smoke, docs and README updates.
- [x] Local smoke demo and record two-minute walkthrough.
- [ ] Optional: deploy to Render only with explicit project and budget approval and verify the live endpoint.
- [ ] Send founder outreach with verified links and honest limitations.

## Phase 5 — Live AI and production authentication on Render

- [ ] 5.1 Add typed production configuration, server-side secrets and provider setup validation. Test invalid models, dimensions, missing credentials and unchanged offline startup.
- [ ] 5.2 Implement Gemini and Groq extraction, destination-specific consent and bounded fallback. Test timeouts, invalid evidence, revoked permissions, repair limits and zero unauthorized transmissions.
- [ ] 5.3 Migrate Google vector storage and implement restartable backfill and compatible query embedding. Test mixed spaces, unauthorized briefs, cutover and rollback on disposable PostgreSQL.
- [ ] 5.4 Propagate actual model, mode and fallback through jobs, retrieval, profiles and dashboard. Keep fixture reports distinct. Run live smoke checks only with authorized inputs, credentials and spending limits.
- [ ] 5.5 Add account and identity migrations, password hashing, verification and recovery mail. Test concurrent token redemption, expiry, enumeration resistance and reset invalidation.
- [ ] 5.6 Add Google sign-in and explicit account linking. Test callback tampering, replay, unverified email and identity collisions.
- [ ] 5.7 Implement role management, Redis session rotation and revocation, shared rate limits and production browser flows. Test privilege changes, CSRF, outages and disabled demo bypasses.
- [ ] 5.8 Prepare Render web, worker and dispatcher configuration, managed database and Key Value prerequisites, durable reports, migration and rollback instructions. Verify production settings locally without provisioning.
- [ ] 5.9 Update API and setup documentation. Run locked installs, lint, types, isolated integration and browser tests, production build and secret checks. Record untested external services explicitly.

## Stop rule
If time is short, ship the working fixture-backed vertical slice with tests and evidence. Do not rush into unverified live multimodal support, GPU infrastructure or a production claims.

## Progress report format
Task | implementation | files | commands actually run | outcome | known issues | next action.
