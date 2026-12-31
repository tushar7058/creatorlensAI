# Local and GCP deployment plan

## Local
Docker Compose runs PostgreSQL with pgvector and Redis. Provide health checks, named volumes, pinned image versions, .env.example, and no committed secrets. Initialize with Alembic, seed fixtures, start API/worker/web. Test on Mac Apple Silicon (arm64) and CI Linux; choose compatible images. Do not expose database or Redis publicly.

## Environment variables (proposed)
APP_ENV=local
DATABASE_URL=postgresql+asyncpg://...
SYNC_DATABASE_URL=postgresql+psycopg://... (only if worker/migration uses sync driver)
REDIS_URL=redis://...
MODEL_MODE=fixture
EXTRACTOR_PROVIDER=fixture
EXTRACTOR_MODEL=...
EMBEDDING_PROVIDER=fixture
EMBEDDING_MODEL=...
EMBEDDING_DIMENSION=...
GOOGLE_CLOUD_PROJECT=...
GOOGLE_CLOUD_LOCATION=...
ADMIN_API_KEY=...
CORS_ORIGINS=...
MAX_MODEL_CONCURRENCY=2
MODEL_TIMEOUT_SECONDS=30
LOG_LEVEL=INFO

Model IDs and dimensions must be configured/verified from chosen provider; do not silently substitute live models. Use ADC/workload identity for authorized Vertex access, separate service account and least privilege. Fail startup on invalid live config without printing secrets.

## CI
GitHub Actions: install locked deps, ruff check + format, types, unit tests, Postgres/Redis integration tests, migration smoke, frontend lint/build. Add secret scan and dependency audit as practical. No live model credentials in default CI. Build container only after checks; deploy manually initially.

## GCP MVP
- API: Cloud Run HTTPS, bounded CPU/memory, configured connection pool and max instances to avoid overwhelming DB.
- UI: Cloud Run or static hosting, using protected same-origin proxy/session for admin operations.
- Database: managed PostgreSQL with pgvector available (verify extension before provisioning); AlloyDB optional, not required.
- Redis: managed instance or private POC Redis with appropriate connectivity; no public exposure.
- Worker: a continuously running worker on a small VM or supported dedicated worker runtime. Polling/dispatcher must run with continuous CPU. Cloud Run requests alone do not guarantee a polling loop.
- Secrets: Secret Manager; IAM least privilege; private network where required; database TLS/auth as supported.
- Artifact Registry images; one-off migration job before compatible app release.
- Logs: structured JSON with request_id/job_id, error codes, durations, counts.
- Metrics: job success/retry/dead-letter counts, queue age, DB time, provider failures, p95 retrieval, model usage.
- Restrict demo to synthetic read-only search; authentication required for mutations and budgeted live inference. Quotas/rate limits and cost alerts.

## Deployment gates
First run locally. Obtain explicit approval for project/budget before provisioning paid GCP resources. Confirm active credentials and region. Document resource names, scaling limits, cost risks, migration/rollback strategy. Use fixture mode for public demo unless live content authorization is documented. After deployment verify /health/live, /health/ready, seed state, search/denial tests and logs. Never claim deployment until endpoint verifies.

## Rollback and cleanup
Retain previous image revision; use backward-compatible migrations. Back up database before destructive changes; do not roll back data blindly. Stop worker/dispatcher and delete demo resources only with owner confirmation. Rotate leaked keys immediately.
