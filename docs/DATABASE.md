# PostgreSQL schema and indexing

Use UUID primary keys, UTC timestamptz, Alembic migrations, parameterized SQL, explicit transactions. Install pgvector using migration or instance provisioning. Names and types below are implementation contracts; adapt UUID defaults to migration strategy.

| Table | Fields (essential) | Constraints |
|---|---|---|
| creators | id, display_name, canonical_handle, created_at, updated_at | IDs unique; handles need not be globally unique |
| creator_sources | id, creator_id FK, platform, external_creator_id, source_uri, sync_cursor, last_synced_at | unique(platform, external_creator_id) |
| content_items | id, creator_id FK, source_id FK, external_content_id, source_uri, content_type, published_at, current_version_id, status | unique(source_id, external_content_id) |
| content_versions | id, content_id FK, content_hash, title, text_content, metadata JSONB, observed_at, source_license | unique(content_id, content_hash) |
| policy_records | id, creator_id FK, content_id nullable FK, purpose, allowed, policy_version, basis, recorded_at, revoked_at | one active policy per subject/scope/purpose using partial unique indexes; enforce content belongs to creator |
| content_insights | id, content_version_id FK, extractor_model, schema_version, attributes JSONB, evidence JSONB, status | unique(content_version_id, extractor_model, schema_version) |
| content_embeddings | id, content_version_id FK, embedding vector(D), embedding_model, input_hash, created_at | unique(content_version_id, embedding_model, input_hash) |
| creator_profiles | id, creator_id FK, revision, summary JSONB, evidence_refs JSONB, computed_at, status | unique(creator_id, revision) |
| ingestion_jobs | id, idempotency_key, request_hash, status, attempt, lease_until, created_at, started_at, finished_at, counters JSONB, error_code | unique(idempotency_key); request hash checked on replay |
| ingestion_rejects | id, job_id FK, record_key, reason_code, safe_details JSONB | indexed by job_id |
| outbox_events | id, job_id FK, event_kind, dedupe_key, state, attempts, next_attempt_at | unique(dedupe_key) |
| audit_events | id, request_id, event_type, subject_id, safe_details JSONB, created_at | append-oriented; no raw sensitive content |

A nullable current_version_id must refer to a version owned by the content item; enforce using a composite foreign key or an equivalent transactional invariant plus integration tests. Avoid cyclic migration issues by adding that FK after both tables exist.

## Policy resolution
- Required purposes: store_content, model_analysis, discovery, disclose_evidence.
- Default deny. Creator-level permission is required; content-level deny overrides general allow. Content-level allow cannot override creator-level deny.
- Missing policy, revoked records, scope mismatch, or invalid authorization basis deny.
- For fixtures, generate explicit demo-only grants and denied examples. A fixture grant is never real consent.
- Apply policy checks at ingestion, analysis, indexing, ranking, and output. Revocation removes discoverability immediately even if cleanup is asynchronous.

## Retrieval and indexes
- Unique indexes for source IDs and content versions; B-tree indexes on creator_id, source_id, published_at, status, current version, policy scope, job status/lease.
- Full-text search: a GIN index on a tsvector derived from eligible normalized source text (use a documented language strategy; start with simple configuration for multilingual fixtures).
- Vector: choose one D from the configured embedder after verifying output. Store a versioned embedding model identifier; don't mix models in a query. Start exact cosine distance; add HNSW only with a measured corpus and compatible index operator class.
- Candidate SQL joins current version and policy predicates before final ranking. Approximate indexes may return too few filtered candidates: overfetch/retry exact in small datasets.
- Inspect EXPLAIN (ANALYZE, BUFFERS) against a test database, noting corpus size, selectivity and cache state. Do not run slow analyze queries on production casually.

## Migration plan
1. Core creators/sources/content and version constraints.
2. Policy records and audit.
3. Jobs, rejects and outbox.
4. Insights/profiles.
5. pgvector and full-text indexes; dimension chosen from provider configuration and fixed per migration.
6. Test clean upgrade, rollback in disposable DB, and upgrade from prior revision.

## Transactions
Use short transactions around DB state changes. Never hold a DB transaction open while waiting for an external model call. Before committing enrichment, recheck content version and policy revision; discard stale work. A replay with same idempotency key and different request hash returns 409. Concurrency tests must exercise uniqueness constraints and stale-worker behavior.
