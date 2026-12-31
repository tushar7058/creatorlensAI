# Change: CreatorLens MVP

## Why
Demonstrate a small, independently designed creator-data backbone: incremental ingestion, evidence-grounded extraction, hybrid retrieval, policy enforcement, reproducible evaluation.

## What Changes
Introduce a uv monorepo, FastAPI service, relational/vector schema, Celery ingestion worker, provider abstraction, deterministic search workflow, minimal React demo and tests.

Extend the local demo with opt-in Google Gemini and Groq text extraction, Google embeddings, verified accounts and Render configuration. Keep offline fixture runs reproducible.

## Capabilities
- ingestion: repeatable, validated, recoverable data pipeline.
- discovery: evidence-grounded and policy-aware retrieval.
- operations: production sign-in, role enforcement, tests and Render release guidance.

## Boundaries
No unauthorized scraping, commercial marketplace, real creator data without authorization, paid cloud provisioning without approval, fake performance claims or complexity beyond the MVP.

## Impact
Update the API, worker, dispatcher, dashboard and database through compatible migrations. Render is the sole hosting target for this phase. Exclude CI/CD, monitoring, alerting, multimedia and new orchestration. Actual deployment and live data transmission require separate authorization.
