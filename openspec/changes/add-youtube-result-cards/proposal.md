# Proposal

## Why

Researchers must open individual videos to judge which creators are worth exploring. Showing the original thumbnail, creator and public metrics together makes scanning the existing YouTube results faster.

## What Changes

- Present up to ten matches in an accessible responsive grid with clickable original thumbnails, channel pictures, video duration, publication date and available views, likes and subscriber counts.
- Keep direct video and channel links. Add an explicit, click-to-load YouTube preview with a direct playback fallback.
- Fetch optional details in two bounded batches with graceful degradation. Preserve order, attribution, authentication, quota controls and the separation from local AI processing.
- Include skeleton loading, keyboard focus and reduced-motion support. Never invent metrics, rewrite headlines or generate replacement artwork.

## Capabilities

### New Capabilities

- `youtube-result-cards` covers the optional public metadata, card presentation and embedded playback experience built on the pending Phase 6 discovery capability.

### Modified Capabilities

None. No archived base specs exist. The existing search request and required response fields remain compatible.

## Impact

FastAPI YouTube adapter, dashboard security headers, React YouTube view, styles, Redis budgets, settings, tests and Render documentation. Requires existing YouTube Data API access and additional detail quota. No migration, new credentials, new services or persisted results.
