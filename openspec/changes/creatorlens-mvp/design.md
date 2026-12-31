# Design

The authoritative detailed architecture is docs/ARCHITECTURE.md, DATABASE.md, API_CONTRACTS.md and AI_WORKFLOW.md. This change is a documentation-first OpenSpec-style layout; no OpenSpec CLI installation or validation has been performed.

## Decisions
Persist jobs and outbox before publishing; at-least-once delivery, stable identity and hash versioning. Use a separate provider interface; live extraction optional and authorized. Apply deterministic policy checks before model calls and to retrieval queries. Use exact vector search initially, full-text search and RRF; permit lexical-only degraded mode with notice. Keep frontend focused on evidence and job status.

## Risks
Queue/DB race, stale worker writing an older profile, denied content exposed via cache/LLM, misleading fixture metrics, incompatible embedding dimensions, database exhaustion during scaling. Tests in capability specs and docs/TESTING_EVALUATION.md address these. Live permissions, provider setup and cloud cost remain user-controlled.

## Migration
Fresh schema via Alembic. Seed synthetic corpus. Incrementally add enrichment and indexes; use compatible migrations for release. Do not discard existing DB data. Verify downgrade in disposable environment only.
