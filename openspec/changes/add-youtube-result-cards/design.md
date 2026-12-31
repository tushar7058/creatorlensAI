# Design

## Context

Phase 6 POST /api/v1/discovery/youtube returns ten or fewer ordered video records. The current field mask omits images. The React view aborts obsolete searches. FastAPI serves a self-only content policy and no-referrer header. Phase 6 destination verification remains open and independent of this plan.

## Goals / Non-Goals

**Goals** — Preserve useful results under quota pressure, minimize extra calls and make playback an explicit choice.

**Non-Goals** — No title generation, thumbnail editing, transcripts, media proxy, channel aggregation, derived metrics, ranking, database storage or AI processing.

## Decisions

1. Extend search.list with snippet.thumbnails. Keep query and required response fields unchanged. Add nullable thumbnail_url, channel_avatar_url, duration_seconds, view_count, like_count, subscriber_count and embeddable. Use decimal strings for counts to preserve precision and format with BigInt. Treat subscriber counts as approximate and show only when hiddenSubscriberCount is explicitly false. Parse supported ISO 8601 durations into seconds and omit invalid or unknown live durations.
2. Deduplicate validated IDs for videos.list (contentDetails,statistics,status) and channels.list (snippet,statistics). Use restricted field masks and one concurrent batch per resource. Match by exact requested ID, ignore unknown and duplicate detail rows, and iterate the original search list. Validate optional fields independently. Preserve HTTPX transport, response caps, no redirects, secret headers and sanitized errors. Skip empty batches. Allow three seconds for search and at most one second for both detail calls within the five-second discovery deadline. Cancel unfinished calls, retaining completed data.
3. Preserve the Phase 6 search counter. Add YOUTUBE_DAILY_DETAIL_LIMIT default 160 requests, zero disables batches. Atomically reserve both slots before dispatch in a separate Pacific-day Redis counter with expiry. If insufficient or unavailable after successful search, skip both. Count failed calls. Confirm allocation with the project owner at release. No new service or per-card API requests.
4. Prefer original high then medium then default thumbnails. Allow HTTPS URLs only on exact i.ytimg.com and yt3.ggpht.com or yt3.googleusercontent.com hosts, without credentials or nonstandard ports. Reject untrusted URLs and use a neutral fallback. Load lazily with no referrer, fixed aspect containers and object-fit contain. Scope CSS to YouTube. Use three columns from 1100px, two from 700px and one below. Keep duration outside imagery, preserve title text, and pair subtle hover feedback with focus-visible and reduced-motion styles.
5. Use a native modal dialog with one titled privacy-enhanced iframe created only on explicit preview when embeddable is true. Construct https://www.youtube-nocookie.com/embed/ from validated video ID. Keep native controls unobstructed, no autoplay, a minimum 200 by 200 player, visible external link and close button. Unmount on close and navigation. Never rely on cross-origin iframe load to infer playback success.
6. Extend dashboard CSP img-src only for self and the approved image hosts and frame-src only for the player origin. Keep script, connection and framing restrictions intact. Override no-referrer only on the iframe with strict-origin-when-cross-origin for player identification. Disclose image requests when viewing results and the additional player connection before activation. Keep attribution and privacy links visible. See [YouTube player requirements](https://developers.google.com/youtube/terms/required-minimum-functionality) and [player parameters](https://developers.google.com/youtube/player_parameters).

## Risks / Trade-offs

Provider counts can be hidden or rounded. Missing metadata reduces detail without removing matches. Browser privacy controls can block media. Direct links remain usable. Browser tests must exercise the built FastAPI site because Vite alone misses production headers.

## Migration Plan

Release the additive API before the dashboard. Check old responses against the new client and the reverse. Roll back the dashboard and CSP together, disable optional batches with a zero limit and retain Phase 6 search. No migration or new API key.

## Open Questions

No blocking design decisions. Hosted quota headroom and real playback require release-time verification.
