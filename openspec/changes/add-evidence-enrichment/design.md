# Design

## Context
Revision 001 permits one outbox event per job. The worker closes it after ingestion. Existing tests depend on that behavior. Settings currently accepts fixture mode only.

## Goals / Non-Goals
**Goals** include offline text enrichment, safe recovery and reproducible evidence. **Non-goals** include activating live adapters, multimedia, ranking and deployment.

## Decisions
1. Add packages/intelligence with async extraction and embedding protocols and deterministic fixtures. Require configured model identity, mode and capability validation for future live implementations. Reject unsupported modes. Never substitute fixtures for live content.
2. Add Alembic revisions after 001 for work, job associations, insights, profiles and pgvector storage per docs/DATABASE.md. Keep the ingestion outbox intact. Insert child work and job links within the ingestion transaction for accepted records, including missing results on unchanged inputs. Backfill current items through a resumable local CLI using the same scheduler. Deduplicate by version, policy revision fingerprint, stage, model, schema and input hash. Reuse completed work only after eligibility checks.
3. Poll due work with SKIP LOCKED, expiring reservations and ID-only Celery messages. Fence completion by claim generation and lease. Limit claims to three and publication attempts to eight. Persist retry deadlines with exponential jitter, one repair maximum across attempts, bounded concurrency and provider timeouts shorter than leases. No open transaction during inference. Recheck current version, creator and item policies before every call and under locks at commit. Include missing overrides in the fingerprint and serialize policy writes on the subject. Revocation cannot retract a sent request.
4. Apply docs/AI_WORKFLOW.md to immutable text_content. Use half-open Unicode code-point offsets, unique evidence IDs, exact quotes and controlled labels. Reject unsupported fields and attach canonical URIs server-side. Persist sanitized diagnostics, model, mode, schema, latency and usage when known. Never log raw outputs or prompts.
5. Verify fixture dimension before fixing vector(D) in migration. Validate finite nonzero vectors, input hash and space identity at write and read. Rebuild profiles under a creator lock from eligible current insights in stable order. Suppress stale profiles on read until refreshed. Preserve unknowns and version-scoped citations.
6. Extend authenticated job responses with an additive enrichment object containing mode and pending, succeeded, skipped and failed record counts. Derive enrichment_failed from distinct failed records. Keep ingestion status and primary counters stable. Historical jobs without links show unavailable.

## Risks / Trade-offs
Separate work adds polling overhead but isolates ingestion retries. Fixture vectors exercise compatibility only. Test clean and 001 upgrades in disposable databases, verify the extension, deploy schema before workers and enable scheduling last. Disable scheduling and drain workers before reverting binaries. Retain data and reserve downgrades for disposable databases.
