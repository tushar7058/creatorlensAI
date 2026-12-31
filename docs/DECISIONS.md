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

## ADR-011 · 2026-12-31 · Fixture ingestion
Use one atomic batch transaction and a PostgreSQL advisory lock for the small
registered corpus. This serializes fixture writes and bounds the supported batch
to 1000 items. Current version pointers determine eligibility. Synthetic creator
grants seed once. Replays never restore revoked policies. The database controls
subsequent grants and item overrides. Changed manifest policies require explicit
review before reuse. No external content or analysis is enabled.

Commit job and outbox together. The dispatcher reserves for 60 seconds before
publishing only the job ID. Unacknowledged reservations can publish again up to
eight times. A row lock and attempt number protect a 90-second worker lease.
Retry after five seconds with at most three claims. Completion closes the outbox
in the same transaction as content changes. A changed corpus fails closed.
The isolated suite exercises replay, lease expiry, duplicate delivery, conflicts
and a real worker. Broker outage duration, capacity and hosted CI remain unverified.

## ADR-012 · 2026-12-31 · Offline evidence enrichment
Use one durable work item for extraction and optional embedding per immutable
version, policy fingerprint and pipeline. This preserves the Phase 1 outbox
constraint and allows multiple ingestion jobs to share one result. A transient
embedding failure can repeat extraction. Three claims, eight reservations and
one persisted repair bound retries. Fixture token usage is unavailable.
The database records elapsed processing time and the immutable version carries
the canonical input hash. Live adapters and external transmission remain disabled.

Use a controlled fixture vocabulary and Unicode code-point offsets into text_content.
Source URIs come from the database. Unverified formats stay unknown. Profile builds
serialize on the creator, reread eligible work and preserve version-scoped citations.
Consumers must use current_profile rather than historical rows. Revocation blocks
future use but cannot recall already transmitted input. Fixture vectors use pgvector
with a fixed 64-dimensional space. Changing dimension requires a new migration.

## ADR-013 · Phase 3 fixture discovery
Use simple full-text OR terms and exact cosine over compatible 64-dimensional
vectors. Each branch returns at most 100 eligible work IDs, ordered by score
then item UUID. Sum 1/(60 + one-based rank) across branches. Group by creator,
take the strongest item score and break ties by creator UUID. Verify the
shortlist again under READ COMMITTED and rerank surviving creators. A changed
work identity cannot substitute a newer version into an old rank. Responses
are uncached. A revocation after the final check cannot retract bytes sent.

Require a meaningful shared query token in a validated excerpt because hashed
fixture vectors can collide. This limits paraphrase recall. Scores are ranking
signals only. Lexical eligibility is independent of embedding availability.

## ADR-014 · Local reviewer access and measurements
Use Redis single-use codes and same-origin session cookies to avoid shipping an
administrator key. Use React and Vite with TypeScript for the four documented
views, Biome for lint and Playwright with local Chrome for regression and recording.
No hosted service or frontend data cache is required. Jobs reuse idempotency keys
for unconfirmed submissions and poll until enrichment completes.

The fixture comparison uses the existing candidate functions inside a repeatable
read transaction. Validate source ownership and passages, record eligibility
before and after the run, then atomically replace a fixed local report. The
report is historical and local files must remain trusted. Synthetic labels,
hash collisions and the shared token requirement limit interpretation. In the
recorded run all modes tied, and one of four no-match briefs returned a match.
An automated formatting pass removed a retry effect dependency during development.
The explicit retry callback and Chrome regression test now cover that failure.

## Phase 5 — live processing and Render

Use explicit destination grants and separate query consent. Version pipeline work by model settings and grants so a newly authorized backfill can run after a denial. Keep Google vectors in dimension-checked spaces alongside historical fixtures. Use Google OIDC or verified passwords with Resend delivery, PostgreSQL account epochs and Redis sessions. Role changes require fresh sign-in. Run one Render web instance with a persistent reports disk and independent worker and dispatcher processes. Live provider, identity, mail and hosted smoke checks remain release gates.

## YouTube discovery

A separate session-only keyword form protects local campaign briefs and preserves YouTube search order, repeated channels and attribution. Public metadata access grants no AI processing rights. Do not persist results, join them into local rankings or enqueue enrichment. Reserve quota before dispatch even if the user navigates away. Use the [official icon](https://developers.google.com/static/site-assets/logo-youtube.svg) unmodified and linked to YouTube.

## YouTube cards

Join the two optional batches by exact IDs while preserving search order and repeated creators. Reserve both requests atomically and retain partial data on timeout. This keeps latency and quota use independent of card count. Use direct original imagery, explicit preview activation, a privacy-enhanced iframe and external links. The player alone receives the dashboard origin. Keep synthetic rankings, AI and persistent storage separate.

## Password-only dashboard authentication

The adopt-password-only-login decision supersedes the Google and verification requirements in the pending creatorlens-mvp operations change and the unfinished add-local-password-login proposal. Reconcile those earlier plans before archive. Both environments use explicit registration, Argon2id password checks and account-backed sessions. Email identifies an account without proving mailbox ownership. Privilege grants and recovery require independent identity checks. Historical verification timestamps and identities remain preserved. YouTube and AI credentials are independent.
