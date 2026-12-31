# CreatorLens AI

An independent, evidence-grounded creator intelligence and discovery POC, inspired by public problems in the creator economy. Not affiliated with Sparkonomy.

## Goal

Demonstrate a reliable data backbone that ingests authorized creator content, normalizes and deduplicates it, extracts structured insights with an LLM, indexes evidence in PostgreSQL/pgvector, and retrieves creators relevant to a natural-language campaign brief. Every substantive recommendation must be supported by identifiable evidence and permitted by policy.

## Local API and fixture ingestion

Install uv, Docker with Compose, and OpenSSL. From the project root run

```bash
umask 077
test -e .env || sed "s/^POSTGRES_PASSWORD=$/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" .env.example > .env
uv sync --locked --all-packages
docker compose up -d --wait
uv run --no-sync alembic upgrade head
RUN_INTEGRATION=1 uv run --no-sync pytest -q
export ADMIN_API_KEY="$(openssl rand -hex 32)"
uv run --no-sync uvicorn creatorlens.api.main:app --reload
```

Check [liveness](http://127.0.0.1:8000/api/v1/health/live) and [readiness](http://127.0.0.1:8000/api/v1/health/ready).
Postgres uses loopback port 55432 and Redis uses 6379. Keep the generated .env for the lifetime of the database volume.
Stop Uvicorn with Ctrl+C and use `docker compose down` to stop services while retaining data.
Run `uv run --no-sync pytest -q` for offline tests. See [.github/workflows/ci.yml](.github/workflows/ci.yml) for lint and type checks.

The API requires X-API-Key for submissions and job status. Set ADMIN_API_KEY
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
and [isolated tests](docs/TESTING_EVALUATION.md). Enrichment and search are future phases.

See the [product specification](docs/PRODUCT_SPEC.md), [architecture](docs/ARCHITECTURE.md) and [implementation checklist](openspec/changes/creatorlens-mvp/tasks.md).

## Target MVP

- A reproducible demo corpus of fictional creators and synthetic or explicitly authorized content.
- Idempotent ingestion, data quality checks, provenance, and asynchronous background jobs.
- Schema-validated LLM extraction with a deterministic fixture provider for offline tests.
- Hybrid SQL + vector retrieval, deterministic policy filtering, source-linked explanations.
- A minimal React UI: discovery, creator evidence, ingestion jobs and evaluation summary.
- Tests, CI, structured logs, benchmark artifacts and a documented deployment.

## Proposed stack

Python, uv, FastAPI, async SQLAlchemy, Pydantic, Alembic, PostgreSQL/pgvector, Redis, Celery, Gemini (optional live adapter), a configurable embedding provider, LangGraph (after deterministic retrieval works), React/Vite, Pytest, OpenTelemetry or structured logging, Docker and GCP.

## Working principle

Ship a small, reliable prototype before adding scope. A claim like "Recall@5 = 90%" must come from a reproducible evaluation, not an invented sample. A fixture-backed demo must be visibly labeled as such.
