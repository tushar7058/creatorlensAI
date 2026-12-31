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

## Enrichment rollout and recovery
Pause submissions and stop old workers and dispatcher before upgrading. Back up
PostgreSQL. Run locked workspace sync and Alembic upgrade head, verify revision
002, then start the API, bounded Celery workers and dispatcher as in README.
Use a dedicated trusted Redis broker. Run backfill after the upgrade and after
policy changes. Repeating backfill reuses matching completed work. The fixture
backfill is sized for the demo corpus and runs in a single transaction.

Monitor enrichment_work by state, due, error_code and pipeline. Expired 60-second
reservations and 90-second leases are reclaimed by the dispatcher. Check Redis,
worker availability and DB connectivity if overdue work accumulates. Inspect
EXHAUSTED and ENRICHMENT_FAILED without logging input. Fix the cause before
reprocessing. Terminal failures retain their attempt budget across replays.
A new pipeline revision requires a deliberate model/schema version change and
backfill. STALE_OR_DENIED requires checking the current version and permissions.
For rollback, stop submissions and dispatch, drain workers, then restore the prior
application with additive tables intact. Downgrade to 001 only in disposable
databases. This removes derived data and leaves the shared vector extension installed.

## Discovery rollout
Upgrade PostgreSQL to Alembic 003 before restarting the API. The GIN index
build can block writes, so schedule it during a maintenance window. Smoke test
the exact-topic request in README and verify no-match and revoked behavior.
DISCOVERY_LIMIT defaults to 60 authenticated discovery calls per rolling minute
per process across both routes. Enforce a shared quota at the gateway for
multiple workers. The query embedding timeout is one second and the application
handler deadline is five seconds after body receipt. Set ingress read timeouts.
To roll back, restore the previous API first and retain the additive index.
Test downgrade to 002 only on a disposable database.

## Local dashboard rollback
Serve the compiled Vite files with FastAPI on loopback only. Keep Redis private,
use an isolated logical database for the demo and protect local terminal access.
The bundled session helper is for a single trusted workstation. Public access
requires dedicated identity, TLS, gateway quotas and a separate deployment review.
For rollback, stop the dashboard API and dev proxy, invalidate only issued demo
sessions (or keep access disabled until their 30-minute TTL expires), and restore
the previous API and matching assets. Keep existing migrations, volumes and reports.
