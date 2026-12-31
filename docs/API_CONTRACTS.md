# API contract v1

Base: /api/v1. JSON; RFC3339 UTC timestamps; UUID IDs. Use FastAPI-generated OpenAPI as source of executable contract. Use a demo API key for mutation/admin routes; server-side access controls for all nonpublic data. Never expose API key to browser bundle; use same-origin backend session or protected proxy for admin operations.

## Routes
| Method | Path | Status | Purpose |
|---|---|---|---|
| GET | /health/live | 200 | process health, no secrets |
| GET | /health/ready | 200/503 | DB connectivity and essential configured dependencies |
| POST | /api/v1/ingestions | 202 | create persisted ingestion job |
| GET | /api/v1/ingestions/{job_id} | 200 | state, counts, safe failure codes |
| GET | /api/v1/creators | 200 | cursor-paginated eligible profiles |
| GET | /api/v1/creators/{creator_id} | 200/404 | creator with authorized profile and evidence |
| POST | /api/v1/discovery/search | 200 | ranked evidence-grounded results |
| PATCH | /api/v1/admin/policies/{policy_id} | 200 | authenticated demo revocation/update |
| GET | /api/v1/admin/evaluations/latest | 200/404 | verified run summary |

## Ingestion create
Header Idempotency-Key required (bounded opaque string).
```json
{"source":"fixture","dataset":"demo","mode":"incremental"}
```
Dataset must be a registered identifier, not arbitrary file path/URL. Optional external adapter uses separately validated channel ID and explicit authorization.

```json
{"job_id":"11111111-1111-4111-8111-111111111111","status":"queued","status_url":"/api/v1/ingestions/11111111-1111-4111-8111-111111111111"}
```
A repeated key and identical request returns original job; conflicting payload returns 409. Job states: queued, running, retry_wait, succeeded, partial_success, failed, cancelled (only if cancellation implemented). Counters include seen, inserted, updated, unchanged, rejected, enrichment_failed. Document that inserted/updated/unchanged/rejected are mutually exclusive per record and enrichment_failed is independent.

## Search request
```json
{
  "query":"Beginner-friendly AI and Python educational creators",
  "filters":{"languages_any":["hi","en"],"topics_any":["AI tools for students","Python for beginners"],"content_types":["video","article"]},
  "top_k":5
}
```
Query 1–500 characters; top_k 1–20. Filter fields are optional; explicit filters are hard restrictions and must not be broadened by an LLM. Define topic matching as normalized exact topic labels for this endpoint. Unknown attributes do not satisfy a filter.

## Search response (illustrative synthetic example)
```json
{
  "request_id":"demo-request",
  "provider_mode":"fixture",
  "results":[
    {
      "creator_id":"22222222-2222-4222-8222-222222222222",
      "display_name":"Fictional Creator A",
      "rank":1,
      "ranking_score":0.0325,
      "explanation":"Relevant tutorial covers beginner Python.",
      "evidence":[{"evidence_id":"ev_demo_1","content_id":"33333333-3333-4333-8333-333333333333","excerpt":"An introductory Python variables tutorial.","source_uri":"https://example.invalid/demo/python","observed_at":"2026-12-31T00:00:00Z"}]
    }
  ],
  "notices":["Synthetic fixture data; ranking scores are not probabilities."],
  "retrieval_ms":18
}
```
All IDs, scores and timings above are examples. Explanations must cite eligible evidence IDs. Missing evidence means omit result or return explicit insufficient-evidence state. Never claim a numerical match probability without calibration.

## Error envelope
```json
{"error":{"code":"IDEMPOTENCY_CONFLICT","message":"Key already used with another request.","request_id":"demo-request"}}
```
400 invalid semantics, 401 unauthenticated, 403 denied, 404 missing/inaccessible resource, 409 conflict, 422 validation, 429 limit, 503 dependency unavailable. Normalize FastAPI validation errors or document a deliberate exception. No stack traces or raw provider responses.

## Security / limits
Bind local demo to loopback by default, restrict CORS to configured origins, impose request and media size limits, rate limit expensive endpoints, validate path/URL inputs, avoid SSRF (no arbitrary URL fetching), and never log tokens. For public deployment, expose read-only synthetic discovery and protect ingestion/admin via authenticated server routes.

## Phase 0 probes
GET /api/v1/health/live returns {"status":"live"} without contacting dependencies.
GET /api/v1/health/ready returns {"status":"ready"} after SELECT 1 and Redis PING.
A connectivity failure or expiry of the shared three-second timeout returns 503 with
DEPENDENCY_UNAVAILABLE and a generated UUID in the error envelope.

## Phase 1 ingestion
Both routes require X-API-Key matching ADMIN_API_KEY (minimum 32 characters).
Missing configuration disables access. POST accepts up to 4096 bytes and a
1–128 character printable ASCII Idempotency-Key without spaces. Only the registered
fixture/demo/incremental body above is supported. Both responses include source
"fixture", status_url, counters and nullable error_code.
Errors include UNAUTHORIZED (401), JOB_NOT_FOUND (404), IDEMPOTENCY_CONFLICT (409),
REQUEST_TOO_LARGE (413), INVALID_REQUEST (422), INVALID_FIXTURE or
DEPENDENCY_UNAVAILABLE (503). Job failures include CORPUS_CHANGED, INGEST_FAILED,
ATTEMPTS_EXHAUSTED and DELIVERY_EXHAUSTED. Inspect dependencies and manifest
before submitting a new key for a terminal failure.

## Phase 2 enrichment
The authenticated ingestion responses include an additive enrichment field. It is
null before work is linked and for historical jobs. Otherwise it contains mode
(fixture), pending (including running and reserved), succeeded, skipped and failed.
The original ingestion status can be succeeded while work remains pending.
counters.enrichment_failed mirrors failed independently of ingestion counters.
Analysis-only successes may lack vectors. Skipped includes denied and obsolete work.
Job progress describes historical processing and never grants evidence access.

## Phase 3 fixture discovery
POST /api/v1/discovery/search and GET /api/v1/creators/{creator_id} require
X-API-Key. No idempotency key is needed. The POST body is limited to 4096 bytes.
Use 1–500 nonblank query characters and an integer top_k of 1–20 (default 5).
Each supplied list accepts 1–20 labels of at most 100 characters. Omitted or
null categories impose no restriction. Match any normalized exact value within
each category and require all categories on one article. Unknown fields fail
validation. Query terms are separate from filters.

Responses include request_id and provider_mode. Search reports applied_filters,
retrieval_mode (hybrid or lexical), notices and measured retrieval_ms. Each
explanation references a version-scoped evidence_id. Detail returns creator_id,
display_name, up to three cited items and their topics, languages, formats and
unknowns. Missing and inaccessible creators both return 404 CREATOR_NOT_FOUND.
Empty matches return 200 with empty results. A failed query embedding or missing
compatible vectors for lexical hits produces a lexical-only notice by default.
REQUIRE_VECTORS=true makes these failures 503 VECTOR_UNAVAILABLE. Eligibility
database errors always fail closed. Request errors include 401, 413, 422 and 429.

## Dashboard sessions and reports
POST /api/v1/session with X-Login-Code consumes one random 120-second code
using Redis GETDEL. Successful sign-in sets a 30-minute HttpOnly SameSite=Strict
cookie (Secure on HTTPS). GET /api/v1/session returns the current role.
POST /api/v1/session/logout invalidates the cookie and Redis entry. Session
POSTs require matching Origin and X-Dashboard: 1. Use the documented loopback
hosts only. Login permits ten attempts per process per rolling minute.
Redis failures return 503. Expired sessions return 401. Viewer sessions can
search and inspect creators. Operators can also submit and inspect ingestion jobs
and read GET /api/v1/admin/evaluations/latest. Existing X-API-Key clients retain
their contract. A missing report returns 404 NOT_EVALUATED, invalid data returns
503 REPORT_UNAVAILABLE. Successful reports contain aggregate fixture measurements,
timings, sample counts and provenance. No browser route accepts a report path.

## Production authentication and live discovery

All paths below are under /api/v1. Use the configured HTTPS host and same-origin cookies. POST requests require matching Origin, X-Dashboard set to 1 and JSON. Auth POST bodies must provide Content-Length up to 4096 bytes. Redis limits authentication attempts to 20 per minute per observed client address. Discovery uses DISCOVERY_LIMIT per account per minute. Errors include a request ID. Rate limits return 429 and dependency outages return 503.

| Method and path | Request and result |
| --- | --- |
| GET session/options | Returns production boolean |
| POST auth/request/verify or auth/request/reset | Send email field. Returns generic 202. Mail contains a single-use 15-minute token in a URL fragment |
| POST auth/complete | Send token and password of 12–256 characters. Sign in again after reset |
| POST auth/password | Send email and password. Rotates the 30-minute secure HttpOnly session |
| POST auth/google/start | Returns url. Use ?link=true while authenticated to initiate explicit linking |
| GET auth/google/callback | Validates code and state. A matching unlinked address returns 409 LINK_REQUIRED |
| POST auth/google/confirm | Send {} from the initiating account to confirm a pending link |
| GET session or POST session/logout | Read role and AI mode or revoke the current cookie |
| POST auth/role | Admin sends email, role and disabled for another account. Revokes prior sessions |

Verified accounts start as viewers with discovery access. Operators can also manage ingestion and read fixture evaluation. Administrators can change access. Production rejects local codes and demo keys. POST discovery/search accepts optional boolean allow_google_embedding, default false. Live requests without authorization use lexical retrieval with a notice or return 503 when vectors are mandatory. Fixture reports remain synthetic regardless of current AI mode.

## YouTube discovery

GET /api/v1/session/options includes youtube, a boolean indicating key configuration only. POST /api/v1/discovery/youtube requires a current dashboard session, Origin and X-Dashboard header even locally. Demo keys alone are rejected. Send only {"query":"Python tutorial"} with 1–200 trimmed characters within 4096 bytes. A successful no-store response includes source "youtube", observed_at and items in provider order. Each item has video_id, title, channel_id, channel_title, published_at, video_url and channel_url. Timestamps include a time zone. An empty list indicates no matches.

Standard errors include request IDs. Expect 401/403 for access, 413 for size, 422 for invalid input, 429 RATE_LIMITED or YOUTUBE_QUOTA_EXCEEDED, 502 YOUTUBE_UNAVAILABLE for invalid upstream responses or rejected keys, 503 YOUTUBE_DISABLED or DEPENDENCY_UNAVAILABLE and 504 YOUTUBE_TIMEOUT. No automatic retries.

### Optional YouTube result fields

POST /api/v1/discovery/youtube keeps the existing request and required response fields. Items may include thumbnail_url and channel_avatar_url (validated HTTPS), duration_seconds (positive integer), view_count, like_count and subscriber_count (unsigned decimal strings), and embeddable (boolean). Treat absent and null as unknown. Preserve "0" and display channel subscriber counts as approximate. Only explicit true enables preview. Missing, delayed or invalid detail rows leave base matches in provider order. No client detail calls are required.
