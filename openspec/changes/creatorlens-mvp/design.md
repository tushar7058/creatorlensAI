# Design

## Context
The local demo uses synthetic grants, deterministic extraction, 64-dimensional fixture vectors and terminal-issued session codes. This phase targets Render and supersedes earlier GCP deployment suggestions for this release.

## Goals / Non-Goals
Enable authorized live text processing and production sign-in while preserving offline operation. Exclude CI/CD, monitoring, alerting and infrastructure provisioning.

## Decisions
Persist jobs and outbox before publishing; at-least-once delivery, stable identity and hash versioning. Use a separate provider interface; live calls require explicit enablement and authorization. Apply deterministic policy checks before model calls and to retrieval queries. Use exact vector search initially, full-text search and RRF; permit lexical-only degraded mode with notice. Keep frontend focused on evidence and job status.

## Risks
Queue/DB race, stale worker writing an older profile, denied content exposed via cache/LLM, misleading fixture metrics, incompatible embedding dimensions, database exhaustion during scaling. Tests in capability specs and docs/TESTING_EVALUATION.md address these. Live permissions, provider setup and cloud cost remain user-controlled.

## Migration
Fresh schema via Alembic. Seed synthetic corpus. Incrementally add enrichment and indexes; use compatible migrations for release. Do not discard existing DB data. Verify downgrade in disposable environment only.

## Live providers
Select Gemini by default in live mode. Allow explicit Groq selection or an opt-in fallback on transient errors only. Check destination-specific authorization immediately before each attempt, including repair and fallback. Synthetic grants alone never authorize external transmission. Use separate authorization for sending search briefs to Google. Without it, use permitted lexical fallback with notice or fail closed. Keep credentials and configured model IDs server-side. Verify supported operations and dimensions at setup. Never silently substitute fixtures.

Apply the same schema, exact evidence, sensitive-claim and current-version checks to both providers. Separate live validation from the fixture topic vocabulary. Retain bounded retries and one persisted repair allowance. Record actual provider, model, input hash, schema, policy revision and mode. Recheck eligibility under lock before committing.

Create a separate Google embedding space identified by provider, model, revision, dimensions and compatible query/document settings. Validate finite nonzero vectors. Migrate alongside fixture storage, backfill eligible versions idempotently, verify coverage and switch query and content configuration together. Roll back to a compatible prior space or lexical mode. Keep fixture evaluation reports visibly separate.

## Accounts and sessions
Use Google OpenID Connect authorization code flow with PKCE, state, nonce, exact redirect URI and validated issuer, audience, expiry and verified email. Bind identity by issuer and subject. Require authenticated confirmation to link accounts. For password accounts use Argon2id, email verification, generic responses, hashed expiring single-use tokens and session invalidation on reset. Deliver mail through a configured server-side adapter. Never log tokens.

Default new verified users to viewer. Operators handle ingestion and evaluation. Administrators manage roles. Bootstrap the first administrator through an explicit operator procedure. Deny unknown, disabled or revoked users. Resolve current privileges server-side on every protected request. Rotate opaque Redis sessions on login and privilege change. Require secure HttpOnly cookies, same-origin mutation checks, CSRF protection and shared login limits. Disable local code issuance and static demo key bypass in production.

## Render release
Serve built React assets and FastAPI from one HTTPS origin. Bind to the injected port. Run the Celery worker and dispatcher separately. Configure private PostgreSQL with verified pgvector support, Redis-compatible Key Value and least-privilege per-service secrets. Validate the public host, proxy trust and callback URLs. Keep reports on durable shared storage or show unavailable. Run migrations once before switching traffic. Verify restart, readiness, authentication and queued work on a separately authorized target. Preserve prior binaries and data for rollback.
