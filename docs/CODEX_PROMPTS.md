# Codex implementation playbook

Copy each prompt separately into Codex after opening the extracted folder. Review the diff between steps. Do not ask a coding agent to build the entire system in one prompt.

## Prompt 0 — scaffold
```text
Read AGENTS.md, README.md, docs/PRODUCT_SPEC.md and docs/ARCHITECTURE.md, then the OpenSpec proposal/design/tasks. Inspect this repository and identify discrepancies. Implement only Phase 0: uv workspace scaffolding, package layout, FastAPI health endpoints, Docker Compose for Postgres/pgvector and Redis, .env.example, CI skeleton, Ruff/Pytest configuration, and a minimal smoke test. Use Python 3.12+ unless dependencies verify 3.14. No external paid services. Run available checks, report actual outcomes, and update only completed tasks. Pause before Phase 1.
```

## Prompt 1 — data + ingestion
```text
Read docs/DATABASE.md, DATASET.md, API_CONTRACTS.md and the ingestion OpenSpec. Implement the smallest complete ingestion slice: migrations, typed fixture manifest, 12 fictional creators and 60 records, deterministic hash and unique upserts, explicit demo permissions, persistent ingestion job/outbox and worker with bounded retries. Add tests for replay, one-record update, concurrent duplicate, validation rejects, duplicate delivery and default-deny. Use DB transaction boundaries correctly. Report actual tests and blockers; pause before enrichment.
```

## Prompt 2 — intelligence
```text
Read docs/AI_WORKFLOW.md and DATABASE.md. Implement Pydantic extraction contracts, deterministic fixture provider, evidence validation, policy gates, content-versioned insights, embedding adapter with configured dimension/model and profile aggregation. Include a live provider adapter only with safe configuration; no paid API calls unless separately authorized. Test malformed output, fake evidence, stale enrichment, revocation and provider timeout. Mark fixture results distinctly. Show actual test outcomes.
```

## Prompt 3 — retrieval
```text
Implement the discovery OpenSpec and API_CONTRACTS. Build exact vector and full-text candidate queries, hard policy/metadata filters, RRF, creator grouping and cited response. Test known ranking, tie-break, denied/current versions, explicit filters and unavailable provider fallback. Add deterministic query parser/response first; LangGraph is optional after retrieval works. Run real PostgreSQL pgvector integration tests, not SQLite. Report query plans and limitations where available.
```

## Prompt 4 — UI and evaluation
```text
Read FRONTEND.md and TESTING_EVALUATION.md. Build a minimal original React/Vite UI and evaluation harness comparing lexical/vector/hybrid on labeled queries. Show measured metrics only and distinguish fixture from real providers. Add no-match and denial tests. Implement build/lint and produce benchmark outputs with corpus hash, provider mode and commit. Run all feasible checks; document skipped checks.
```

## Prompt 5 — production readiness
```text
Perform a PR-style review against AGENTS.md, API spec, security and release gates. Look for evidence leaks, stale cache, worker races, broken migrations, secret exposure and fake metrics. Reproduce defects and fix with tests. Create deployment manifests/instructions for Docker and the GCP architecture in DEPLOYMENT.md, but do not provision cloud resources or incur cost without my approval. Report unresolved issues and exact verification commands.
```

## Prompt 6 — final reviewer
```text
Review only the existing diff first; do not edit until you list findings by severity. Focus on bugs, reliability, security, tests and API contracts. Cite file/line and reproduction for each finding. Distinguish verified bugs from risk. After my approval, implement narrowly scoped fixes and rerun tests.
```

## Human checkpoints
Read the tests before approving implementation. Run a duplicate ingestion, forced provider failure, denied search and normal discovery manually. Ask the agent to explain one SQL query, one transaction boundary, one retry path and one test. Build understanding, not just generated output.
