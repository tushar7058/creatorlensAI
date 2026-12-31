# Proposal

## Why
The ingestion pipeline now stores validated passages and vectors. Researchers still need a way to find creators from a brief and verify each match against current, permitted evidence.

## What Changes
- Implement the mandatory Phase 3 search and creator detail routes in the MVP plan.
- Combine full-text and exact vector ranks under identical explicit filters, with deterministic creator grouping and source citations.
- Handle revoked permissions, obsolete versions, empty results, incompatible spaces and vector outages explicitly.

## Capabilities

### New Capabilities
- `hybrid-retrieval` defines candidate selection, ranking, evidence and availability for the two read routes. It specializes the pending MVP discovery requirements without restating them as a second discovery spec.

### Modified Capabilities

## Impact
Extend FastAPI, retrieval and database packages, migrations after 002, tests and API documentation. Reuse the offline fixture provider. No live calls, new services, administrative mutations, optional parser, UI or deployment.
