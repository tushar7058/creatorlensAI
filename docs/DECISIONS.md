# Engineering decision log

Record actual decisions using: date, context, alternatives, decision, tradeoffs, validation, status. The entries below are proposed starting decisions, not claims of implemented features.

| ID | Proposed decision | Rationale / trade-off |
|---|---|---|
| ADR-001 | Synthetic corpus first | Reproducible and lawful demo; not proof of real-world quality |
| ADR-002 | PostgreSQL + pgvector | Unified transactional and vector data; external vector DB unnecessary initially |
| ADR-003 | Exact vector search first | Understand correctness and filtered recall before approximate indexing |
| ADR-004 | Celery + persistent DB jobs/outbox | At-least-once durable workflow; extra worker/dispatcher ops |
| ADR-005 | Deterministic policy enforcement | Auditable guardrails; model permission prompts insufficient |
| ADR-006 | Fixture/live provider boundary | Repeatable offline tests; fixtures cannot prove semantic accuracy |
| ADR-007 | LangGraph optional P1 | Add orchestration after stable retrieval; prevent agent overengineering |
| ADR-008 | Python 3.12+ baseline | Fast dependency compatibility; evaluate 3.14 after tests |
| ADR-009 | Minimal UI | Spend more time on data, reliability, evaluation |

## AI-assisted development review log
For every meaningful AI-generated PR, record:
- Task and specification supplied.
- Proposed diff and tests.
- Issue identified in human review (if any), reproduction.
- Accepted/rejected reasoning and corrected patch.
- Verification commands and results.
- Remaining risk.

Do not invent a mistake or claim review without performing it. Example checklist: Does the proposed code hold a transaction across model I/O? Can retries duplicate rows? Can revoked data reach a model? Did the agent weaken a test to make it pass?

## ADR-010 · 2026-12-31 · Accepted
Phase 0 uses port 55432 for local Postgres because 5432 was already occupied.
Both services bind to loopback. Readiness checks both with a shared three-second
budget so broker failures take the API out of readiness even if SQL still works.
Liveness stays independent. Verified with Compose and FastAPI TestClient on macOS.
Linux verification is configured in CI and remains pending.
