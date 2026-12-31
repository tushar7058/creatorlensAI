# CreatorLens AI

An independent, evidence-grounded creator intelligence and discovery POC, inspired by public problems in the creator economy. Not affiliated with Sparkonomy.

## Goal

Demonstrate a reliable data backbone that ingests authorized creator content, normalizes and deduplicates it, extracts structured insights with an LLM, indexes evidence in PostgreSQL/pgvector, and retrieves creators relevant to a natural-language campaign brief. Every substantive recommendation must be supported by identifiable evidence and permitted by policy.

## Local API (Phase 0)

Install uv, Docker with Compose, and OpenSSL. From the project root run

```bash
umask 077
test -e .env || sed "s/^POSTGRES_PASSWORD=$/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" .env.example > .env
uv sync --locked --all-packages
docker compose up -d --wait
RUN_INTEGRATION=1 uv run --no-sync pytest -q
uv run --no-sync uvicorn creatorlens.api.main:app --reload
```

Check [liveness](http://127.0.0.1:8000/api/v1/health/live) and [readiness](http://127.0.0.1:8000/api/v1/health/ready).
Postgres uses loopback port 55432 and Redis uses 6379. Keep the generated .env for the lifetime of the database volume.
Stop Uvicorn with Ctrl+C and use `docker compose down` to stop services while retaining data.
Run `uv run --no-sync pytest -q` for offline tests. See [.github/workflows/ci.yml](.github/workflows/ci.yml) for lint and type checks.

Only the health API is runnable. The worker package is reserved for Phase 1.
See the [product specification](docs/PRODUCT_SPEC.md), [architecture](docs/ARCHITECTURE.md) and [implementation checklist](openspec/changes/creatorlens-mvp/tasks.md).

## Target MVP

- A reproducible demo corpus of fictional creators and synthetic or explicitly authorized content.
- Idempotent ingestion, data quality checks, provenance, and asynchronous background jobs.
- Schema-validated LLM extraction with a deterministic fixture provider for offline tests.
- Hybrid SQL + vector retrieval, deterministic policy filtering, source-linked explanations.
- A minimal React UI: discovery, creator evidence, ingestion jobs and evaluation summary.
- Tests, CI, structured logs, benchmark artifacts and a documented deployment.

## Planned local commands

Later phases add the following commands after local setup.

```bash
uv run alembic upgrade head
uv run pytest
uv run python -m creatorlens.cli seed --dataset fixtures/demo
uv run uvicorn creatorlens.api.main:app --reload
uv run celery -A creatorlens_worker.app worker --loglevel=INFO
# In apps/web, after installing dependencies:
npm run dev
```

Use Python 3.12+ initially; prefer 3.14 only after the complete dependency set passes CI. Start with the smallest working vertical slice. Never put API keys or real creator content without authorization in the repository.

## Proposed stack

Python, uv, FastAPI, async SQLAlchemy, Pydantic, Alembic, PostgreSQL/pgvector, Redis, Celery, Gemini (optional live adapter), a configurable embedding provider, LangGraph (after deterministic retrieval works), React/Vite, Pytest, OpenTelemetry or structured logging, Docker and GCP.

## Working principle

Ship a small, reliable prototype before adding scope. A claim like "Recall@5 = 90%" must come from a reproducible evaluation, not an invented sample. A fixture-backed demo must be visibly labeled as such.
