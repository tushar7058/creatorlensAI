# Tasks

## 1. Contracts and storage
- [x] 1.1 Add request and response schema tests, then implement strict bounds, exact normalized filters, authentication, request limits and safe errors for search and detail.
- [x] 1.2 Add the full-text index migration. Verify clean and populated 002 upgrades and disposable rollback. Record query plans against PostgreSQL with pgvector.

## 2. Retrieval and ranking
- [x] 2.1 Implement a shared eligible item query and bounded lexical and exact cosine branches. Test mismatched models, hashes, dimensions, stale versions, missing grants and item overrides before limits.
- [x] 2.2 Implement deterministic fusion, creator grouping and evidence validation. Test ties, duplicate items, multilingual excerpts, invalid offsets, hash collisions and empty results.
- [x] 2.3 Implement search and creator detail handlers with final eligibility checks and cited explanations. Test concurrent revocation, indistinguishable 404s, unknown attributes and fixture labels.
- [x] 2.4 Exercise timeout, malformed vector, missing embedding, required-vector and database failure paths. Verify lexical fallback retains filters and no unauthorized evidence or raw query reaches diagnostics.

## 3. Release checks
- [x] 3.1 Run end-to-end discovery against isolated migrated PostgreSQL and real fixture enrichment. Document a working exact-topic request, no-match example, degraded operation, limits, rollback and ranking decisions.
- [x] 3.2 Run locked sync, Ruff lint and format, strict mypy, the full isolated suite and strict OpenSpec validation. Reconcile only verified mandatory Phase 3 items in creatorlens-mvp. Leave optional orchestration unchecked.
