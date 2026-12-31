# Design

## Context

Local discovery joins successful, publishable enrichment work to model-specific insights. Its dashboard and benchmark assume synthetic data. The product spec limits YouTube use to permitted metadata. A dedicated view avoids introducing real data into those assumptions.

## Goals / Non-Goals

**Goals** — Find channels through their public videos independently of ingestion, with predictable request costs and evidence links.

**Non-Goals** — No channel aggregation, subscriber enrichment, scraping, OAuth scopes, AI processing, persistence, pagination or multi-platform search.

## Decisions

- Add POST /api/v1/discovery/youtube with strict JSON containing only query (trimmed 1–200 characters). Reuse session checks, CSRF, request bounds and error envelopes. Explicitly require a browser session because ProtectedRoute also accepts local API keys. Return source, observed_at and items containing video_id, title, channel_id, channel_title, published_at and canonical links. Set Cache-Control to no-store.
- Load optional YOUTUBE_API_KEY as SecretStr on web only. Expose only a readiness flag in session options. Use one async HTTPX GET to the fixed YouTube Data API v3 search endpoint with part=snippet, type=video, maxResults=10, q and restricted fields. Pass the key via X-Goog-Api-Key. Disable redirects, environment proxies and request URL logging. Bound total time to three seconds and streamed bytes to 256 KiB. Validate IDs, timestamps and fields before constructing fixed-host URLs. Render escaped text. Fail the page on malformed results.
- Apply discovery limits plus an atomic Redis reservation shared across web instances before dispatch. Default YOUTUBE_DAILY_SEARCH_LIMIT to 80, configurable to the actual allocation. Use America/Los_Angeles date and expire after next midnight. Count attempted calls including failures. No retries. Provider quotas remain authoritative if Redis resets. Map invalid input to 422, denial to 401/403, quota to 429 YOUTUBE_QUOTA_EXCEEDED, disabled to 503 YOUTUBE_DISABLED, dependency failures to 503, invalid provider response to 502 and deadline to 504.
- Use a separate React form with explicit submission, no inherited filters, no auto-search and no browser persistence. Cancel stale work and remove the global synthetic badge in YouTube mode. Display approved YouTube branding, source links, privacy disclosure and terms. Follow [developer policies](https://developers.google.com/youtube/terms/developer-policies) and [search reference](https://developers.google.com/youtube/data/reference/rest/v3/search/list).

## Risks / Trade-offs

A channel can appear repeatedly. Preserving video order avoids distorting search results. Shared quota can run out early. Keep local discovery available and never substitute local matches silently.

## Migration Plan

Ship disabled without a key. Verify offline with mocked responses. Review privacy, branding, key restrictions and quota before enabling Render web. A separately authorized smoke test uses one non-sensitive query. Remove the key and restart web to roll back. No schema changes.

## Open Questions

Confirm the deployment's Google project allocation and other consumers before choosing the production budget.
