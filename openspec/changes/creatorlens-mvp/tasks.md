# Implementation checklist

Start today with phases 0–1. Aim for a 3-day focused POC, but prioritize verified correctness over the estimate. Phase 0 verified locally. Hosted CI pending.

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
- [ ] Optional: configure live extraction/embedding provider and one authorized original multimedia sample.

## Phase 3 — discovery (3–5 hours)
- [ ] Full-text and exact vector candidate queries with hard filters.
- [ ] RRF and creator grouping with cited explanation.
- [ ] Search/detail API; unknown/deny and degraded mode behavior.
- [ ] Integration tests with real Postgres pgvector.
- [ ] Optional: structured parser and LangGraph bounded workflow.

## Phase 4 — demo and release (4–6 hours)
- [ ] Minimal React screens, errors, fixture labels and actual data.
- [ ] Labeled query set, baseline comparisons and benchmark output.
- [ ] PR review, full tests, migration smoke, docs and README updates.
- [ ] Local smoke demo and record two-minute walkthrough.
- [ ] Optional: deploy with explicit budget/project approval and verify live endpoint.
- [ ] Send founder outreach with verified links and honest limitations.

## Stop rule
If time is short, ship the working fixture-backed vertical slice with tests and evidence. Do not rush into unverified live multimodal support, GPU infrastructure or a production claims.

## Progress report format
Task | implementation | files | commands actually run | outcome | known issues | next action.
