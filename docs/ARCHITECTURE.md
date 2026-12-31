# Architecture

## System context

```mermaid
flowchart TD
    U[React UI / API client] --> A[FastAPI]
    S[Authorized fixtures / optional metadata adapter] --> A
    A --> P[(PostgreSQL + pgvector)]
    A --> O[Persisted jobs / outbox]
    O --> P
    O --> R[(Redis broker)]
    R --> W[Celery worker]
    W --> P
    W --> M[Extraction / embedding adapters]
    A --> D[Discovery workflow]
    D --> P
    D --> M
    D --> C[Policy and evidence validation]
    C --> A
```

## Recommended monorepo boundary
```text
apps/api/creatorlens/api/
apps/worker/creatorlens_worker/
apps/web/
packages/core/creatorlens_core/
packages/database/creatorlens_db/
packages/ingestion/creatorlens_ingestion/
packages/intelligence/creatorlens_intelligence/
packages/retrieval/creatorlens_retrieval/
migrations/
fixtures/demo/
tests/{unit,integration,evaluation}/
docs/
openspec/
pyproject.toml
uv.lock
docker-compose.yml
.env.example
.github/workflows/ci.yml
```
Keep packages installable via uv workspace; avoid circular imports. The names are proposed and may be adjusted consistently when scaffolding. Application shells depend on packages; core must not depend on the HTTP or worker frameworks.

## Ingestion flow
1. Validate batch manifest and caller permissions; create job and outbox row in same transaction. Return 202.
2. Dispatcher sends job ID to broker. Publication and DB updates are not atomic; duplicate delivery is expected.
3. Worker claims using DB compare-and-set/lease, validates records, normalizes fields, calculates deterministic SHA-256 content hash over canonical relevant fields, upserts on source identity.
4. Record rejects and unchanged records with reason. Mark changed records' old derived versions stale in the same transaction. Queue per-record enrichment through persisted child work.
5. Worker checks authorization before model call; extracts and validates insights, embeds eligible source text, stores artifacts tied to content version and model config.
6. Recompute profile over eligible current content, atomically publish version if source versions and policy still match. Never return stale artifacts after revocation.
7. Record counters, structured events and timings. Persist partial success separately from total failure. Recover stale leases and unpublished jobs by sweeper.

## Discovery flow
1. Authenticate demo API access; validate query and optional filters; limit query size and top_k.
2. Optionally parse natural language into a strict SearchCriteria schema. On parsing failure use raw text and explicit filters; never silently remove hard filters.
3. Query eligible current content only: PostgreSQL full-text + vector similarity. Use candidate lists, not unbounded scans. Start with exact vector search for small corpus.
4. Merge ranks via reciprocal rank fusion, deduplicate by creator, aggregate top evidence, deterministic tie-break by creator ID.
5. Optional LLM explanation receives only permitted evidence and must return source IDs. Validate output; if invalid, show deterministic template from evidence.
6. Recheck permission before response and avoid stale caches. Return sources, provider mode, ranked results, timings, notices. No invented match percentages.

## Provider interfaces
- Extractor.extract(content, policy_context) -> validated ExtractionResult
- Embedder.embed(texts) -> vectors plus provider/model/dimension
- SearchParser.parse(query) -> SearchCriteria (optional)
- Explainer.explain(criteria, evidence) -> cited explanation (optional)
- DataSource.iter_records(cursor) -> normalized input records and next cursor

Use fixture implementations for reproducible CI, and a separately configured live adapter for legitimate multimodal runs. An offline hash-based fake embedder may exercise integration tests, but cannot establish real semantic retrieval quality. Evaluate semantic quality with actual embeddings and label the provider.

## Reliability choices
- Job state is authoritative in Postgres, not Redis. Use at-least-once delivery and idempotency.
- Model timeout, bounded retry with jitter for transient errors, circuit breaker/configurable rate limits. Invalid structured outputs get one repair attempt; unauthorized requests never retry.
- Use per-job correlation ID in logs. No raw personal content or secrets in logs.
- Stale data handling: eligibility requires active content version, current policy, matching embedding version and successful processing.
- Cache only if policy and dataset revision are part of key; disable result caches initially.

## Cloud shape
API/UI on stateless Cloud Run services; persistent SQL and Redis outside containers. Celery worker must have real continuous CPU and connectivity (e.g. a small VM for POC, or a supported dedicated worker deployment). Do not route broker polling into a request-only serverless service. For a strictly serverless alternative, replace continuous Celery with Cloud Tasks or jobs; document that separate design.
