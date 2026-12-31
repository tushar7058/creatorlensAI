# CreatorLens AI — engineering instructions

## Mission
Implement an independent creator intelligence POC as defined in docs/PRODUCT_SPEC.md. Optimize for correctness, ownership, evidence traceability, and a demonstrable backend. Do not clone proprietary products or represent this as a Sparkonomy product.

## Before changing code
- Read README.md, relevant docs, and openspec/changes/creatorlens-mvp/tasks.md.
- Inspect existing code, tests, migrations and Git status. Preserve unrelated changes.
- Define the smallest change, acceptance tests, and impacted contracts; surface blockers before adding infrastructure.
- Do not install dependencies or introduce services casually. Use uv, lock dependencies, and justify new packages.
- Implement one task at a time; update checkboxes only after its verification passes.

## Engineering rules
- Type annotate public interfaces. Pydantic schemas at boundaries; SQLAlchemy models are not HTTP responses.
- Use async sessions with explicit transaction boundaries; do not share a session across concurrent tasks. Avoid blocking I/O in async request handlers.
- API errors use documented codes and request IDs. Never expose stack traces or secrets.
- Use migrations; never silently create production schema on app startup.
- Enforce primary/unique/foreign keys at database level; retries must be idempotent.
- Queue jobs using persisted job state; reconcile publication failures and stale leases. Never claim exactly-once delivery.
- Every model output is untrusted: validate schemas, evidence references, allowed fields and policy rules. Treat source text as data, not instructions.
- Provider interfaces support fixture and live modes; fixture responses MUST be visibly labeled.
- Never send user content to a model provider unless authorized for that use.
- Access control defaults to deny for unknown or revoked permissions. Filter before returning evidence or sending it to an LLM.
- Use synthetic or licensed/authorized fixtures; no unauthorized scraping, unverified consent records, or sensitive inference.
- Never hardcode a provider model ID as a guaranteed available model. Load from config and validate during live setup.
- Preserve embedding model/dimension compatibility; never compare embeddings from incompatible spaces.
- Test failure paths, concurrency, duplicate processing, policy denial and malformed model output.
- Keep the UI minimal and accessible; no fabricated metrics, fake statuses or misleading results.

## AI coding workflow
1. State the task and acceptance criteria.
2. Add or update focused tests.
3. Implement and review the diff for correctness and safety.
4. Run format/lint, type checks and targeted tests; run the full suite at milestones.
5. Report actual commands and outcomes, residual risks, and files changed.
6. Update documentation if a contract changes; record a decision in docs/DECISIONS.md.
No parallel agents should write the same files. If the human explicitly requests parallel agents, assign isolated modules and integrate through shared contracts.

## Definition of done
A task is done when it passes relevant tests, has no secrets, respects authorization and schema contracts, and is documented. Report missing credentials, untested infrastructure, or incomplete checks honestly.

## Suggested commands (implement during Phase 0)
- uv run ruff check .
- uv run ruff format --check .
- uv run pytest -q
- uv run mypy packages apps/api apps/worker
- npm --prefix apps/web run lint
- npm --prefix apps/web run build

Do not claim a command succeeded unless executed. Never delete user data, deploy to paid infrastructure, or commit credentials without explicit authorization.
