# Proposal

## Why
Researchers currently need API credentials and terminal commands to inspect matches. A browser walkthrough and repeatable benchmark will let reviewers verify what the synthetic pipeline does and where it fails.

## What Changes
- Build accessible discovery, evidence, ingestion and evaluation screens with protected same-origin access.
- Compare three retrieval strategies against frozen graded labels and publish verified local run summaries.
- Add repeatable release checks, failure reporting and a two-minute local walkthrough.

## Capabilities

### New Capabilities
- `creator-dashboard` covers authenticated browser access, search, evidence and job monitoring.
- `retrieval-evaluation` covers reproducible measurements and their presentation.

### Modified Capabilities

## Impact
Add apps/web, backend session and report handling, an offline evaluation runner, test fixtures, and release documentation. Retain the v1 API key flow for CLI clients. This scopes Phase 4 to local verification. Cloud deployment, live inference and contacting third parties require separate authorization.
