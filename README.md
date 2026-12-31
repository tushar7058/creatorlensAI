# CreatorLens AI

An independent, evidence-grounded creator intelligence and discovery POC, inspired by public problems in the creator economy. Not affiliated with Sparkonomy.

## Goal

Demonstrate a reliable data backbone that ingests authorized creator content, normalizes and deduplicates it, extracts structured insights with an LLM, indexes evidence in PostgreSQL/pgvector, and retrieves creators relevant to a natural-language campaign brief. Every substantive recommendation must be supported by identifiable evidence and permitted by policy.

## Local API and fixture ingestion

Install uv, Node 22.12+ with npm, Docker with Compose, and OpenSSL. From the project root run

```bash
umask 077
test -e .env || sed "s/^POSTGRES_PASSWORD=$/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" .env.example > .env
uv sync --locked --all-packages
npm --prefix apps/web ci
npm --prefix apps/web run build
docker compose up -d --wait
uv run --no-sync alembic upgrade head
RUN_INTEGRATION=1 uv run --no-sync pytest -q
export ADMIN_API_KEY="$(openssl rand -hex 32)"
export DISCOVERY_LIMIT=500  # dedicated local benchmark instance only
uv run --no-sync uvicorn creatorlens.api.main:app --reload
```

Check [liveness](http://127.0.0.1:8000/api/v1/health/live) and [readiness](http://127.0.0.1:8000/api/v1/health/ready).
Postgres uses loopback port 55432 and Redis uses 6379. Keep the generated .env for the lifetime of the database volume.
Stop Uvicorn with Ctrl+C and use `docker compose down` to stop services while retaining data.
Run `uv run --no-sync pytest -q` for offline tests. See [.github/workflows/ci.yml](.github/workflows/ci.yml) for lint and type checks.

The CLI HTTP client requires X-API-Key for submissions and job status. Set ADMIN_API_KEY
in your local .env for a stable key or use the temporary export above. Keep it server-side.
Run the following commands in separate terminals at the workspace root. The first two
stay running. The final command queues the synthetic corpus and prints the job UUID.

```bash
uv run --no-sync celery -A creatorlens_worker.app worker --loglevel=INFO --concurrency=1
uv run --no-sync python -m creatorlens_worker.app
uv run --no-sync python -m creatorlens.cli seed --dataset fixtures/demo
```

Use GET /api/v1/ingestions/{job_id} with the same API key. A fresh seed job
on unchanged data should report 60 unchanged items. See [API contracts](docs/API_CONTRACTS.md)
and [isolated tests](docs/TESTING_EVALUATION.md).

See the [product specification](docs/PRODUCT_SPEC.md), [architecture](docs/ARCHITECTURE.md) and [implementation checklist](openspec/changes/creatorlens-mvp/tasks.md).

## Offline evidence enrichment

Run migrations before starting the API, dispatcher or worker. Revision 002 requires
PostgreSQL with pgvector available and permission to enable the extension.
Restart all three processes after upgrading. New fixture jobs automatically schedule
enrichment. To process existing articles without another import, run from the root

```bash
uv run --no-sync python -m creatorlens_db.enrichment
```

This queues missing work and refreshes eligible profiles. Leave the dispatcher and
worker running. Check a new job's authenticated status or inspect aggregate counts
for standalone backfill using

```bash
docker compose exec postgres psql -U creatorlens -c 'SELECT state, count(*) FROM enrichment_work GROUP BY state'
```

On an unchanged demo database the expected final counts are 55 succeeded and
5 skipped. Discovery and disclosure rules further restrict which articles produce
vectors. The fixture uses a fixed topic vocabulary and 64 token-hash buckets.
It demonstrates evidence handling and does not measure semantic search quality.
See [recovery and rollback](docs/DEPLOYMENT.md).

## Search the synthetic corpus

After the job reports zero pending enrichment records, use the same ADMIN_API_KEY
as the API process in a trusted shell. Keep the key out of browser bundles.

```bash
curl -fsS http://127.0.0.1:8000/api/v1/discovery/search \
  -H "X-API-Key: $ADMIN_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"Python","filters":{"topics_any":["Python for beginners"],"languages_any":["en"],"content_types":["article"]},"top_k":5}'
```

The unchanged demo returns Loop Finch. Replacing only the topic filter with
`["Python"]` yields an empty list because topic labels require exact matches.
Use the returned creator_id in the detail request.

```bash
curl -fsS -H "X-API-Key: $ADMIN_API_KEY" "http://127.0.0.1:8000/api/v1/creators/$CREATOR_ID"
```

## Target MVP

- A reproducible demo corpus of fictional creators and synthetic or explicitly authorized content.
- Idempotent ingestion, data quality checks, provenance, and asynchronous background jobs.
- Schema-validated LLM extraction with a deterministic fixture provider for offline tests.
- Hybrid SQL + vector retrieval, deterministic policy filtering, source-linked explanations.
- A minimal React UI: discovery, creator evidence, ingestion jobs and evaluation summary.
- Tests, structured logs, benchmark artifacts and a documented deployment.

## Proposed stack

Python, uv, FastAPI, async SQLAlchemy, Pydantic, Alembic, PostgreSQL/pgvector, Redis, Celery, Gemini or Groq, Google embeddings, React/Vite, Pytest, Docker and Render.

## Working principle

Ship a small, reliable prototype before adding scope. A claim like "Recall@5 = 90%" must come from a reproducible evaluation, not an invented sample. A fixture-backed demo must be visibly labeled as such.

## Local dashboard

Build before starting FastAPI. Open http://127.0.0.1:8000 and generate a
single-use code in a separate trusted terminal, from the same checkout and Redis
configuration. Use viewer for search only or operator for ingestion and evaluation.

```bash
uv run --no-sync python -m creatorlens.login operator
```

Paste the code into the sign-in form within two minutes. Start the worker and
dispatcher as above. In Jobs, start demo ingestion and wait for the pending
enrichment count to reach zero. Search for Python, open a creator and review
citations. The Evaluation page starts at “Not evaluated” on a new checkout.

Run the following from a shell sharing the API's ADMIN_API_KEY, DATABASE_URL
and DISCOVERY_LIMIT. Use a dedicated local instance with the 60-article demo.
The benchmark makes 61 HTTP calls, so the default 60/minute limit is insufficient.

```bash
uv run --no-sync python -m creatorlens.benchmark --port 8000
```

Reload Evaluation. Run artifacts live in .local/reports. See the [recorded
comparison](docs/demo/summary.md), [query plans](docs/demo/plans.txt),
[mobile view](docs/demo/mobile.png), [discovery](docs/demo/discovery.png),
[evidence](docs/demo/evidence.png), [jobs](docs/demo/jobs.png),
[evaluation](docs/demo/evaluation.png) and [silent walkthrough](docs/demo/walkthrough.webm).

For development, npm --prefix apps/web run dev serves 127.0.0.1:5173 and
proxies /api to the server on port 8000. The development server is local only.
The checked-in Actions workflow remains disabled. Follow the local checks in
[testing](docs/TESTING_EVALUATION.md).

## Phase 5 production setup

Follow the [Render release guide](docs/DEPLOYMENT.md#phase-5-on-render) for authentication, owner bootstrap, durable fixture reports and rollback. Production sign-in works independently of AI mode. Keep all secrets server-side. The [blueprint](render.yaml) starts in fixture mode and requires manual deployment.

### Live text and semantic retrieval

1. Agree on cost limits, permitted data and destinations before enabling live calls. Choose available model IDs with JSON generation support and a Google embedding model supporting retrieval task types and the chosen output dimension. Copy the live options from .env.example to the service environment. Use identical MODEL_MODE=live, EXTRACTOR, model IDs, EMBEDDING_REVISION, EMBEDDING_DIMENSION, fallback and grant settings across web, worker and dispatcher. Update the blueprint values for live releases. Use a new revision whenever embedding behavior changes.
2. Supply GOOGLE_API_KEY to web and worker. Choose EXTRACTOR=gemini with GEMINI_MODEL or EXTRACTOR=groq with GROQ_MODEL. Only set GROQ_FALLBACK=true for approved transient Gemini failures. Groq use requires GROQ_API_KEY on the worker. Google handles embeddings in both cases.
3. After approval, obtain the exact manifest digest with `shasum -a 256 fixtures/demo/manifest.json`. Set GOOGLE_CORPUS_SHA256 and, only when separately authorized, GROQ_CORPUS_SHA256. Blank grants deny transmission. These grants apply only to matching synthetic articles with current permissions. Search briefs require both ALLOW_QUERY_EMBEDDING=true and explicit request consent.
4. In the worker environment run `uv run --no-sync python -m creatorlens_intelligence.live` for model metadata checks. Before release verify the returned dimension and evidence on a separately authorized, budgeted sample. Run `uv run --no-sync python -m creatorlens_db.enrichment` to queue backfill. Check successful work, skipped permissions and compatible vector coverage before opening traffic. Restore the prior complete configuration for rollback and refresh profiles. Keep existing vectors.

## Discover real creators on YouTube

Set YOUTUBE_API_KEY in the API service environment and restart FastAPI. Sign in as a viewer or higher, choose **Discover → YouTube**, enter public keywords and select **Search videos**. Follow a channel name to see the creator. A channel may appear more than once. Local discovery stays the default. YouTube discovery works without seeded data, Celery or AI keys.

Only explicitly submitted YouTube keywords go to Google's YouTube Data API. Avoid entering confidential briefs. CreatorLens keeps results in the active view and stores only quota counters for this feature. See [YouTube terms](https://www.youtube.com/t/terms), [Google privacy](https://policies.google.com/privacy) and [deployment controls](docs/DEPLOYMENT.md#youtube-discovery).

### YouTube result cards

Select a thumbnail or title to open the original video, or the channel name to visit its creator. Eligible videos offer **Preview**. Select it to load the official player, then press play. Close or Escape returns to the card. If playback is restricted, use **Watch on YouTube**. The public statistics shown belong to YouTube and can change. Missing counts remain blank and subscriber counts are approximate.

Images load directly from Google servers as cards come into view. Preview connects to YouTube's privacy-enhanced player and sends the dashboard origin. These requests disclose network information to the media provider. See the [Google privacy policy](https://policies.google.com/privacy). No new credentials are required.
