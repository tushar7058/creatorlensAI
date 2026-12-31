# Tasks

## 1. YouTube response and quota

- [x] 1.1 Add contract tests in tests/test_youtube.py for existing clients, original images, repeated channels, invalid hosts, hidden counts, zero, large values, durations and unavailable playback.
- [x] 1.2 Extend the search field mask and typed optional response fields in youtube.py. Validate media origins, IDs and optional values independently.
- [x] 1.3 Test concurrent reservations, Pacific rollover, zero limit and Redis failures. Implement the separate shared detail budget in settings and the API.
- [x] 1.4 Test and implement parallel bounded video and channel batches, ID joins, partial failures and cancellation. Verify no calls on denial or empty results and no secrets, persistence or AI processing.

## 2. Accessible cards and previews

- [x] 2.1 Add Playwright coverage for 375, 800 and 1280px layouts, keyboard navigation, loading, reduced motion, broken images, direct links, old payloads and missing counts.
- [x] 2.2 Implement responsive cards in youtube.tsx and scoped styles with original thumbnails, avatars, duration, available counts and attribution. Preserve existing error and source-switch behavior.
- [x] 2.3 Test and implement click-only playback, focus restoration, Escape, teardown, blocked embeds, minimum player size, external playback and privacy disclosure.
- [x] 2.4 Update FastAPI dashboard security headers. Test the built site with intercepted media requests for permitted origins, iframe-only referrer handling, blocked untrusted hosts and zero player loads before activation.

## 3. Release verification

- [x] 3.1 Update README, API contracts, decisions, deployment guide, environment example and Render configuration with quota allocation, privacy, compatibility and rollback steps.
- [x] 3.2 Run locked installs, Ruff checks, mypy, isolated Python integration tests, frontend lint, production build, Playwright and secret scans. Verify local discovery and session regression tests.
- [ ] 3.3 Record release readiness and remaining gaps. With fresh quota authorization only, verify returned media, direct links and eligible playback on an approved origin. Keep hosted rollout and the open Phase 6 verification task separate.
