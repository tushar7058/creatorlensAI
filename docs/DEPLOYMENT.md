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

## Password account administration

Use private local PostgreSQL and Redis instances separate from Render. Only a trusted operator with database access may bootstrap an owner, promote a local account or restore password access. An email is an unverified username. Confirm the person and the exact account independently before granting access. On a fresh installation keep registration private while the owner registers.

For local Jobs access, run `docker compose exec postgres psql -U creatorlens`. Inspect the intended row and substitute its UUID. Use the same procedure with role `admin` only for an independently identified owner. Existing admins can manage other users through Account.

```sql
SELECT id, role, disabled, password_hash IS NOT NULL AS has_password
FROM accounts WHERE email='owner@example.invalid';
BEGIN;
UPDATE accounts SET role='operator', epoch=epoch+1
WHERE id='<confirmed-uuid>' AND role='viewer' AND NOT disabled AND password_hash IS NOT NULL
RETURNING id, role;
-- Enter COMMIT only after checking one expected row. Otherwise enter ROLLBACK.
```

Sign in again. For a forgotten password or a legacy Google-only account, use a trusted interactive shell with the target database configuration. Run `uv run --no-sync python -m creatorlens.password <confirmed-uuid>` and enter the new password twice at the hidden prompts. Never pass credentials in arguments. This invalidates prior sessions and leaves the role and disabled flag intact.

## Password cutover

Back up PostgreSQL and test revision 006 on a disposable copy. Inventory passwordless accounts with `SELECT id,role,disabled FROM accounts WHERE password_hash IS NULL`. Pause traffic and arrange independently authorized password setup for those users before retiring previous access. On an existing hosted installation require at least one enabled administrator with working password access before cutover. Sessions created before the change are ignored. Remove old Google OAuth client and mail secrets from web configuration. Retain Google AI and YouTube keys if used.

For rollback, keep traffic closed and use a compatible release. Never mark unverified accounts as verified. Revision 006 refuses downgrade when unverified rows exist. Preserve registrations, password changes and revocations when reconciling a backup. Do not expose a legacy login endpoint or reuse old sessions.

## Phase 5 on Render

Review render.yaml before creating resources. The example uses paid plans, manual releases, a single web instance with a disk and two background processes. Confirm Python 3.12, uv and Node tooling in the build environment. Use private connections in one region. Keep external database and Key Value access disabled. Use noeviction and reserve capacity for jobs and sessions. Restrict database privileges to the application schema and use a separate owner for migrations where available. Confirm pgvector is available before migration. Use an isolated staging database first.

Set PUBLIC_ORIGIN to the exact HTTPS URL without a trailing slash. Follow the password cutover above. Never set ADMIN_API_KEY. Forward the original Host. Forwarded headers are ignored by default. Login limits then share a bucket for clients behind the same proxy. Only enable proxy headers after verifying trusted ingress IPs and header replacement.

1. Back up Postgres and reports. Pause submissions and drain workers. Deploy web first. Its pre-deploy command runs Alembic once. Verify revision 006, vector extension and /api/v1/health/ready before starting matching worker and dispatcher. Keep public access restricted during the switch.
2. Follow password account administration above for first-owner setup.
3. Sign in again. Verify viewer restrictions, recovery, session revocation and repeat sign-in. Submit a synthetic job, restart dispatcher and worker, and verify lease recovery without duplicate evidence. Test a disk restart. Publish only a validated offline fixture aggregate by atomic rename to /var/data/reports/latest.json on the web disk. Missing reports show as unevaluated. The disk limits scaling and can cause release downtime.
4. To roll back, pause producers and consumers, restore matching prior production binaries, assets and pipeline settings together and retain the additive schema. Check readiness against the expected revision. Never expose a local-mode release publicly. If incompatible, keep traffic closed and restore a tested snapshot into a separate database, reconciling jobs and revocations before switching. Never downgrade over live data.

## YouTube discovery

Enable YouTube Data API v3 in the approved Google project. Restrict the key to that API and to verified server egress addresses where available. Add YOUTUBE_API_KEY as an optional Render web environment secret manually. Keep it out of the blueprint, workers, Vite and logs. Leave request-body and outbound URL logging disabled. Verify the [branding rules](https://developers.google.com/youtube/terms/branding-guidelines), [developer policies](https://developers.google.com/youtube/terms/developer-policies), public privacy notice and user acceptance of YouTube terms before release.

Set YOUTUBE_DAILY_SEARCH_LIMIT to a positive integer within the project's remaining daily search allocation, allowing for other clients. Default 80. Share Redis across replicas. Each submission reserves one attempt until Pacific midnight, including failed calls. Redis resets can lose counts. Google enforces its own quotas. Check one authorized public query and attribution links after deployment. Remove the secret and restart web to disable without affecting local discovery. No database changes.

### Phase 6 verification record

Local verification passed 59 Python tests, eight browser tests, static checks and the production build. One approved viewer search for “Python tutorial” returned HTTP 200 and ten videos. All video and channel links matched the returned IDs. Direct HEAD checks for the first video and channel were inconclusive. Confirm destination navigation in a browser before release. Render deployment, hosted quotas and hosted privacy configuration remain unverified.

### Phase 7 media and quota

The Render web service uses YOUTUBE_DAILY_DETAIL_LIMIT (default 160 attempted detail requests, zero disables batches). Each nonempty search can reserve two requests, one each for videos and channels. The shared detail counter resets at Pacific midnight independently of the search budget. Failed attempts still count. Check actual Google project headroom before release. Missing detail budget or an unavailable detail service leaves the base search intact.

Deploy the additive API before the UI. Preserve the dashboard CSP for images on i.ytimg.com, yt3.ggpht.com and yt3.googleusercontent.com and frames on www.youtube-nocookie.com. Keep site-wide no-referrer and the iframe's strict-origin-when-cross-origin override. Confirm media privacy disclosures, attribution and player behavior on the deployed HTTPS origin. After building, run `TEST_BUILT=1 npm --prefix apps/web test` to test FastAPI headers with intercepted requests. For rollback set the detail limit to zero, restart web and restore the prior dashboard and security headers together. No migration is needed.

### Phase 7 verification record

Locked installs, Ruff, mypy, frontend lint and build, isolated Python tests and 13 built-dashboard browser tests passed locally. Two authorized local searches were used. The first smoke script stopped because its Close selector matched hidden dialogs. The repeat targeted the active dialog. Multiple eligible cards now have regression coverage.

The repeat returned ten matches with thumbnails, avatars, public views and embed eligibility. All twenty images loaded and all ten video and channel URL pairs matched their returned IDs. Chrome reported ERR_CONNECTION_RESET on direct navigation and received no successful player response. Intercepted tests confirm iframe creation, origin referrer and teardown. Keep release verification open until actual playback and destination navigation succeed on an approved network. Render has not been deployed or verified.

### Password login verification

Local migration to 006 and isolated preservation tests passed. A Chrome smoke test used FastAPI, PostgreSQL and Redis to register, reload, sign out and return with the same password. Before hosted rollout, check the actual passwordless account inventory, administrator recovery, HTTPS cookies, trusted origin and proxy limits on Render. No hosted deployment was performed.

The optional recording script now needs DEMO_OPERATOR_EMAIL and DEMO_OPERATOR_PASSWORD supplied privately for an existing local operator. Keep them out of source control and clear them after recording.
