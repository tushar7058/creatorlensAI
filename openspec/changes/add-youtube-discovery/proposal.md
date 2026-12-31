# Proposal

## Why

A campaign researcher can search only previously enriched local articles. Phase 6 lets them find real creators through public YouTube videos even when their local dataset is empty.

## What Changes

- Add an explicit YouTube source in Discover with a separate keyword form and attributed results linking to videos and channels.
- Use the official Data API through an authenticated, quota-limited backend. Keep the key on the web service.
- Preserve YouTube order and content. Keep results transient and separate from synthetic data, AI processing, ranking and benchmarks.
- Make unavailable service, exhausted quota and empty matches distinct. Preserve local search during outages.

## Capabilities

### New Capabilities

- `youtube-discovery` covers public video search, creator links, disclosure, access and quota protection.

### Modified Capabilities

None. Existing local search and ingestion contracts remain unchanged.

## Impact

FastAPI, shared settings, Redis counters, React Discover, Render web settings, documentation and tests. Reuse HTTPX. No database migration, worker changes, new infrastructure, private data, transcript downloads or persistent imports.
