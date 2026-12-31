# Proposal

## Why
Phase 1 stores versioned articles but cannot show which passages support creator attributes. Phase 2 needs repeatable evidence and a way to discard obsolete results before discovery uses them.

## What Changes
- Extract cited topics, languages and formats from authorized synthetic text through typed provider interfaces.
- Persist recoverable work, validated insights, compatible vectors and evidence-backed profile revisions.
- Preserve ingestion outcomes and expose separate enrichment progress. Keep live calls, media and search outside this change.

## Capabilities

### New Capabilities
- `content-enrichment` covers authorization, validation, recovery and aggregation for current text versions.

### Modified Capabilities

## Impact
This implements the four mandatory Phase 2 items in creatorlens-mvp. Extend the uv workspace, worker, database migrations and authenticated job status. Use existing PostgreSQL, pgvector and Redis. No provider credentials required.
