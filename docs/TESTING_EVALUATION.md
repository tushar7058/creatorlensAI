# Tests, evaluation and performance

## Test matrix
| Area | Critical cases |
|---|---|
| Validation | malformed manifest, unknown fields, invalid timestamp, overlength query, unknown dataset |
| Data | replay, update one record, conflicting duplicate, concurrent upsert, FK integrity, migration |
| Worker | duplicate delivery, transient retry, stale lease, crash between DB write and ack, outbox recovery |
| AI | malformed JSON, extra fields, nonexistent evidence ID, wrong substring, timeout, prompt injection content, fallback |
| Policy | unknown denied, content override deny, revoked creator, revoked after indexing, no unauthorized LLM context, no cached leak |
| Search | explicit filters, empty/no-match, ranking tie, only current vectors, vector dimension mismatch, lexical fallback |
| API | idempotency conflict, pagination, auth, errors, response schema, rate-limit behavior |
| Frontend | loading/empty/error, evidence rendering, fixture labels, admin protection |

Unit tests do not need network. Integration tests run real PostgreSQL+pgvector and Redis in disposable services; SQLite is not a substitute for vector/index tests. Fake provider is deterministic. Live model tests require explicit opt-in, authorized sample and configured budget. CI must not require paid API calls.

## Evaluation methodology
- Version corpus, queries, graded labels, extractor/embedding config, retrieval implementation and commit hash.
- Run lexical-only, vector-only, and hybrid under the same corpus, filters and query set. Record permitted relevant set.
- Recall@k = retrieved relevant / total eligible relevant; exclude no-match queries from recall denominator and report them separately.
- Precision@k = relevant retrieved / k for fixed k (document treatment of fewer returned).
- MRR = mean reciprocal rank of first relevant result, 0 when none.
- nDCG@k = DCG / ideal DCG using graded relevance and log discount; define zero-ideal case separately.
- Report no-match false positives, evidence validity rate, structured output pass rate (raw and after repair), policy leakage count and provider fallback rate.
- Use real embeddings for quality claims; fake embeddings test mechanics only. Avoid optimizing on final evaluation labels.

## Proposed, not achieved, targets
| Metric | Target |
|---|---|
| replay duplicate rows | zero |
| unauthorized evidence retrieval | zero in suite |
| valid structured live output after bounded repair | >= 99% on sufficiently sized evaluation |
| Recall@5 | >= 0.85 |
| nDCG@10 | >= 0.80 |
| retrieval P95 excluding external explanation | < 500 ms on stated environment |
| invalid evidence citations returned | zero |

Small samples have high uncertainty. Report sample counts, failure cases and limitations; targets are not launch guarantees.

## Benchmark procedure
1. Seed corpus and warm up queries, record host specs and DB config.
2. Run fixed query mix at concurrency 1, 5, 10; use bounded load on local environment only.
3. Measure HTTP p50/p95, DB retrieval p50/p95, end-to-end LLM explanation time separately, error and timeout rates, throughput.
4. Record actual usage/cost if available, separating ingestion and retrieval. If pricing or usage absent, say unknown.
5. Save results JSON/CSV and readable markdown summary with command, commit, timestamp, fixture/live mode and provider identifiers.
6. Use EXPLAIN ANALYZE in test DB for two representative searches; compare indexes if useful.

## Release gate
Clean install; migrations; fixture seed; tests pass; search works; denied data never returned; actual report generated; build succeeds; no secrets in diff. Record all failed or skipped checks.

## Phase 1 isolated integration suite
Use local Compose with an unused Redis database 14 and a fresh disposable database.
Run the following from the repository root with the workspace synced. Create the
database once. Tests persist synthetic jobs and data. Use a dedicated local instance.

```bash
docker compose exec -T postgres createdb -U creatorlens lens_phase1_test
(
  export DATABASE_URL="$(.venv/bin/python -c 'from creatorlens_core.config import Settings;print(str(Settings().database_url).rsplit("/",1)[0]+"/lens_phase1_test")')"
  uv run --no-sync alembic upgrade head &&
  RUN_INTEGRATION=1 RUN_INGESTION=1 RUN_DELIVERY=1 uv run --no-sync pytest -q
)
```

## Revision 003 index smoke check
On the local PostgreSQL 16 test database upgraded from 002 (60 versions),
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF) for the following predicate returned
11 rows via Bitmap Index Scan on versions_search followed by Bitmap Heap Scan
(two exact heap blocks, four shared hits overall). This warm-cache observation
only tests the index expression. It gives no end-to-end latency guarantee.

```sql
SELECT id FROM content_versions
WHERE to_tsvector('simple',title || ' ' || text_content)
      @@ plainto_tsquery('simple','python');
```

## Dashboard release checks
Run the isolated Python suite above after building the web app. Use Node 22.12+
and installed Chrome. Run from the repository root with port 5173 free.

```bash
npm --prefix apps/web ci
npm --prefix apps/web run lint
npm --prefix apps/web run build
npm --prefix apps/web test
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy packages apps/api apps/worker
```

For the live keyboard and 360px smoke check, run the isolated dashboard on
127.0.0.1:8014 with a matching Redis configuration, demo corpus and completed
benchmark (use --port 8014). Run node apps/web/walkthrough.mjs from the root.
Recording requires Playwright's ffmpeg (cd apps/web and run npx playwright
install ffmpeg). Adding --record from the root queues one replay and replaces
the local walkthrough assets. No login code is recorded.

The 20 frozen synthetic briefs map to external creator IDs. Missing judgments
are zero. Report fixed Precision@5, first relevant reciprocal rank within ten,
Recall@5 and nDCG@10 with exponential gains. Exclude zero-ideal cases from
recall and nDCG only. All modes use the same passage-token gate. Measurements
are for a single warm-up and 20 fresh loopback connections per concurrency level.
p95 is the nineteenth sorted observation. The retrieval timer includes embedding
and ranking. A failed request aborts the run. No live model, token, cost or
production throughput claims follow from these samples.
