# Tasks

## 1. Provider contracts
- [x] 1.1 Add offline tests for fixture determinism, explicit mode labels, forbidden fields, prompt injection and denied provider access. Add typed protocols, configuration and fixtures to the uv workspace.
- [x] 1.2 Test multilingual offsets, duplicate IDs, unsupported claims and invalid JSON. Implement evidence checks, safe errors, timeouts and a persisted single repair limit.

## 2. Durable processing
- [x] 2.1 Verify fixture vector dimension and migrate work, job associations, insights, embeddings and profiles. Test clean upgrade, upgrade from populated 001, ownership constraints and disposable rollback.
- [x] 2.2 Schedule accepted versions transactionally and implement resumable backfill. Prove identical replay creates no duplicates and changing one item invalidates only its dependent results.
- [x] 2.3 Add dispatcher and worker handling with bounded retries, fencing and policy checks. Test publication loss, duplicate delivery, retry exhaustion, expired leases and revocation during calls using isolated PostgreSQL and Redis.

## 3. Evidence and operations
- [x] 3.1 Validate vector spaces and build deterministic profile revisions. Test zero, nonfinite and incompatible vectors, stale writers, revoked evidence and unsupported attributes.
- [x] 3.2 Expose authenticated enrichment counts and safe diagnostics. Verify legacy jobs, independent counters and 60 synthetic articles including five analysis-denied articles with zero extraction calls for those five.
- [x] 3.3 Document migrations, backfill, recovery, rollback and decisions. Run locked sync, Ruff, mypy, full isolated tests and strict OpenSpec validation. Reconcile verified mandatory Phase 2 items in creatorlens-mvp and leave optional live work unchecked.
