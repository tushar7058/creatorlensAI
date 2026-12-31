# CreatorLens AI

**Find creators for a campaign and see the work behind each match.**

Imagine you’re launching a beginner Python course. Search the local demo for `Python` to see why **Loop Finch** matches, down to the exact passage in an article. Switch to **YouTube** and search for `Python tutorials in Hindi` to explore real videos and visit their creators’ channels.

[Quickstart](#quickstart) · [YouTube search](#youtube-search) · [How it works](#how-it-works) · [Troubleshooting](#troubleshooting) · [Documentation](#documentation)

![CreatorLens local discovery dashboard showing results from the synthetic demo](docs/demo/discovery.png)

*Local demo with fictional creators.* [Watch the silent walkthrough](docs/demo/walkthrough.webm) · [View on mobile](docs/demo/mobile.png) · [Inspect a creator’s evidence](docs/demo/evidence.png)

## Choose a search mode

| | Local | YouTube |
|---|---|---|
| **Search for** | A campaign brief, topic or phrase | Public video keywords |
| **Explore** | Ranked creators, matching excerpts and source links | Original thumbnails, channels, available statistics and eligible video previews |
| **Data** | 12 fictional creators and 60 synthetic articles in the [demo dataset](fixtures/demo/manifest.json) | Up to 10 live video results in YouTube’s order. A channel can appear more than once. |
| **Setup** | Run demo ingestion once. No external API keys required. | Set `YOUTUBE_API_KEY`. No demo ingestion, worker or AI keys required. |

The local demo uses deterministic processing by default. Optional Gemini or Groq extraction and Google embeddings apply only to authorized local content. YouTube results stay separate from local rankings and AI processing.

## Quickstart

Use **Python 3.12**, [uv](https://docs.astral.sh/uv/), **Node.js 22.12+** with npm, **Docker Compose** and **OpenSSL**. Run the commands from the repository root in a macOS or Linux shell.

### 1. Start the database and dashboard

The first command block creates a private `.env` only if one doesn’t already exist. Keep it with your database volume. If you copied [`.env.example`](.env.example) manually, set a strong `POSTGRES_PASSWORD` before starting Docker.

```bash
umask 077
test -e .env || sed "s/^POSTGRES_PASSWORD=$/POSTGRES_PASSWORD=$(openssl rand -hex 32)/" .env.example > .env

uv sync --locked --all-packages
npm --prefix apps/web ci
npm --prefix apps/web run build
docker compose up -d --wait
uv run --no-sync alembic upgrade head
uv run --no-sync uvicorn creatorlens.api.main:app --reload
```

Leave this terminal running. FastAPI serves both the [dashboard](http://127.0.0.1:8000) and the [API reference](http://127.0.0.1:8000/docs). Check [readiness](http://127.0.0.1:8000/api/v1/health/ready) to confirm PostgreSQL and Redis are reachable.

### 2. Sign in

Open [CreatorLens](http://127.0.0.1:8000). Select **Create account**, enter an email and a password of 12–256 characters, then submit. The dashboard opens immediately. Next time, select **Sign in** with the same credentials. No terminal code or email verification is required. Save your password in a password manager. Recovery requires a trusted administrator.

New accounts can search as viewers. To load the demo or view evaluation reports, follow the [one-time operator setup](docs/DEPLOYMENT.md#password-account-administration) and sign in again.

**Only interested in real creators?** Skip to [YouTube search](#youtube-search). For the key-free demo, continue below.

### 3. Load the local demo

Start the worker and dispatcher in separate terminals. Keep both running while jobs are in progress.

**Worker** · Processes articles and builds searchable evidence.

```bash
uv run --no-sync celery -A creatorlens_worker.app worker --loglevel=INFO --concurrency=1
```

**Dispatcher** · Sends queued work to the worker.

```bash
uv run --no-sync python -m creatorlens_worker.app
```

1. Open **Jobs → Start demo ingestion**. Wait for the job to finish and pending enrichment to reach zero.
2. Open **Discover → Local**. Enter `Python` in **Campaign brief**, leave filters empty and select **Search**.
3. Open **Loop Finch** and inspect the excerpt that supports the match.

> **Search tip** — The brief accepts keywords. Topic filters require a complete label. Try `Python for beginners` in the topic filter. Using only `Python` there can return no matches.

[View the Jobs screen](docs/demo/jobs.png) · [View an evaluation report](docs/demo/evaluation.png)

## YouTube search

1. Enable the YouTube Data API v3 in your Google project. Restrict the key to that API and keep it on the server.
2. Set `YOUTUBE_API_KEY` in the root `.env` and restart FastAPI. If the key is already configured, go straight to Discover.
3. Choose **Discover → YouTube**, enter public keywords and select **Search videos**.

Click the **thumbnail or title** to open a video, or the **channel name** to visit its creator. Where available, cards show duration, views, likes and approximate subscriber counts. Missing counts stay blank. Select **Preview** to load the embedded player. Use **Watch on YouTube** if playback is restricted.

**Privacy and quota** — Only explicitly submitted YouTube keywords go to the search API. Avoid confidential briefs. Images load from Google servers and opening a preview shares the dashboard origin with the player. CreatorLens keeps results in the current view and stores quota counters. The default daily limits are 80 searches and 160 optional detail requests. If the detail budget runs out, basic results remain available.

[YouTube terms](https://www.youtube.com/t/terms) · [Google privacy policy](https://policies.google.com/privacy) · [Quota and playback controls](docs/DEPLOYMENT.md#youtube-discovery)

## How it works

```mermaid
flowchart TD
    UI[React dashboard] --> API[FastAPI]
    API -->|Local search| DB[(PostgreSQL + pgvector)]
    API -->|Explicit keyword search| YT[YouTube Data API]
    API -->|Sessions and quotas| R[(Redis)]
    API -->|Queue demo ingestion| Jobs[Job records in PostgreSQL]
    Jobs --> Dispatcher -->|Redis queue| Worker[Celery worker]
    Worker -->|Validated evidence and embeddings| DB
```

Local search combines keyword and vector matches. Access checks determine which evidence a user may see. The default fixture uses a fixed topic vocabulary and 64 token-hash buckets. Its [recorded evaluation](docs/demo/summary.md) measures the demo pipeline only. Live model quality and costs require separate evaluation.

| Directory | What lives here |
|---|---|
| [apps/web](apps/web) | React and TypeScript dashboard, Vite proxy and Playwright tests |
| [apps/api](apps/api) | FastAPI routes, sessions, YouTube adapter and evaluation tools |
| [apps/worker](apps/worker) | Celery worker and job dispatcher |
| [packages/database](packages/database) | Ingestion, enrichment, profiles and hybrid retrieval |
| [packages/intelligence](packages/intelligence) | Fixture and live model providers, output validation |
| [packages/core](packages/core) | Shared settings and configuration validation |
| [migrations](migrations) | Alembic schema revisions |

## Development

For frontend hot reload, keep FastAPI on port 8000 and run the following in a separate terminal.

```bash
npm --prefix apps/web run dev
```

Open [the Vite dashboard](http://127.0.0.1:5173). Its development proxy forwards `/api` to FastAPI. Stay on the same browser hostname after signing in.

<details>
<summary><strong>Run checks and browser tests</strong></summary>

```bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy packages apps/api apps/worker
uv run --no-sync pytest -q
npm --prefix apps/web run lint
npm --prefix apps/web run build
node --test apps/web/checks/proxy.test.mjs
TEST_BUILT=1 npm --prefix apps/web test
```

The built-dashboard browser suite uses Chrome and port 8014. See [testing and evaluation](docs/TESTING_EVALUATION.md) before enabling integration tests. Use an isolated test database for write tests.

</details>

<details>
<summary><strong>Seed, backfill and inspect local jobs from the terminal</strong></summary>

The seed command queues the demo directly in PostgreSQL and prints a job ID. Keep the worker and dispatcher running.

```bash
uv run --no-sync python -m creatorlens.cli seed --dataset fixtures/demo
```

For existing articles, queue missing enrichment and refresh eligible profiles.

```bash
uv run --no-sync python -m creatorlens_db.enrichment
```

Inspect aggregate progress.

```bash
docker compose exec postgres psql -U creatorlens -c 'SELECT state, count(*) FROM enrichment_work GROUP BY state'
```

A clean, unchanged fixture run should finish with **55 succeeded and 5 skipped**. Publication rules further restrict which articles appear in search. Repeating the import on unchanged data should report 60 unchanged items.

</details>

<details>
<summary><strong>Query the local API and run the fixture benchmark</strong></summary>

For a dedicated local benchmark, set a random `ADMIN_API_KEY` of at least 32 characters and `DISCOVERY_LIMIT=500` in the root `.env`. Restart the API. The benchmark makes 61 HTTP calls, exceeding the default limit of 60 per minute. Keep the key out of the browser and remove it before production.

```bash
printf "Local admin API key: "
read -rs ADMIN_API_KEY
printf "\n"

curl -fsS http://127.0.0.1:8000/api/v1/discovery/search \
  -H "X-API-Key: $ADMIN_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"Python","filters":{"topics_any":["Python for beginners"],"languages_any":["en"],"content_types":["article"]},"top_k":5}'
```

Enter the returned `creator_id` to fetch the evidence.

```bash
printf "Creator ID: "
read -r CREATOR_ID
curl -fsS -H "X-API-Key: $ADMIN_API_KEY" "http://127.0.0.1:8000/api/v1/creators/$CREATOR_ID"
```

Run the benchmark on the completed 60-article fixture dataset, then reload **Evaluation**. Reports are written to `.local/reports` by default.

```bash
uv run --no-sync python -m creatorlens.benchmark --port 8000
```

[Recorded comparison](docs/demo/summary.md) · [Query plans](docs/demo/plans.txt)

</details>

<details>
<summary><strong>Enable authorized live AI processing</strong></summary>

1. Agree on cost limits, permitted data and destinations before enabling live calls. Choose available model IDs with JSON generation support and a Google embedding model supporting retrieval task types and the chosen output dimension. Copy the live options from .env.example to the service environment. Use identical MODEL_MODE=live, EXTRACTOR, model IDs, EMBEDDING_REVISION, EMBEDDING_DIMENSION, fallback and grant settings across web, worker and dispatcher. Update the blueprint values for live releases. Use a new revision whenever embedding behavior changes.
2. Supply GOOGLE_API_KEY to web and worker. Choose EXTRACTOR=gemini with GEMINI_MODEL or EXTRACTOR=groq with GROQ_MODEL. Only set GROQ_FALLBACK=true for approved transient Gemini failures. Groq use requires GROQ_API_KEY on the worker. Google handles embeddings in both cases.
3. After approval, obtain the exact manifest digest with `shasum -a 256 fixtures/demo/manifest.json`. Set GOOGLE_CORPUS_SHA256 and, only when separately authorized, GROQ_CORPUS_SHA256. Blank grants deny transmission. These grants apply only to matching synthetic articles with current permissions. Search briefs require both ALLOW_QUERY_EMBEDDING=true and explicit request consent.
4. In the worker environment run `uv run --no-sync python -m creatorlens_intelligence.live` for model metadata checks. Before release verify the returned dimension and evidence on a separately authorized, budgeted sample. Run `uv run --no-sync python -m creatorlens_db.enrichment` to queue backfill. Check successful work, skipped permissions and compatible vector coverage before opening traffic. Restore the prior complete configuration for rollback and refresh profiles. Keep existing vectors.

</details>

## Troubleshooting

| Symptom | What to check |
|---|---|
| Sign-in fails | Use Create account only once. Check that Alembic is at revision 006. Check Redis and restart Vite if the dashboard reports an origin error. |
| Local search is empty | Confirm ingestion finished, clear filters and try `Python`. A healthy API can still have an empty database. |
| A job stays pending | Check that both the dispatcher and Celery worker are running with the same database and Redis settings. |
| YouTube is unavailable | Check the server key, restart FastAPI and refresh the page. Check the Google project quota if the limit is reached. |
| Evaluation shows “Not evaluated” | Run the fixture benchmark in the Development section to generate the first report. |

**Stopping locally** — Press Ctrl+C in each running terminal, then run `docker compose down`. The database and Redis volumes remain intact. Docker exposes PostgreSQL on `127.0.0.1:55432` and Redis on `127.0.0.1:6379`.

## Deployment

The [Render blueprint](render.yaml) defines the web service, worker, dispatcher, PostgreSQL and Key Value. It defaults to fixture mode and manual deployment. Review paid plans, production authentication, secret handling and rollback in the [Render release guide](docs/DEPLOYMENT.md#phase-5-on-render) before provisioning. Production uses the same email and password flow. Demo API keys are disabled on Render.

## Documentation

[Product specification](docs/PRODUCT_SPEC.md) · [Architecture](docs/ARCHITECTURE.md) · [API contracts](docs/API_CONTRACTS.md) · [Database](docs/DATABASE.md) · [Engineering decisions](docs/DECISIONS.md) · [Implementation checklist](openspec/changes/creatorlens-mvp/tasks.md)

---

CreatorLens AI is an independent proof of concept. It is not affiliated with Sparkonomy.
