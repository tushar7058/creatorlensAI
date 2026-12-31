# Spec Delta

## Purpose
Give authorized reviewers a keyboard-accessible workflow for finding fictional creators, checking evidence and tracking ingestion.

## ADDED Requirements

### Requirement: Protected browser access
The dashboard SHALL keep API keys server-side and restrict ingestion to authenticated operators.

#### Scenario: Unauthorized action
- **WHEN** a session is missing, expired, read-only or submits a cross-origin mutation
- **THEN** ingestion is refused without creating work and no administrative secret is exposed.

### Requirement: Evidence inspection
The dashboard SHALL present fixture mode, exact filters, ranks, citations, observed dates, unknowns and retrieval notices using only authorized API data.

#### Scenario: Search state changes
- **WHEN** a new brief supersedes an older request
- **THEN** only the latest response can populate results, and loading, no results, lexical fallback and retryable failure remain distinguishable.

#### Scenario: Access changes
- **WHEN** revalidation denies access or a session ends
- **THEN** clear affected detail and search evidence before rendering further results.

#### Scenario: Accessible navigation
- **WHEN** a keyboard user opens a match at a 360 pixel viewport
- **THEN** labelled controls, visible focus, announced status and return navigation work without horizontal page scrolling.

### Requirement: Reliable job monitoring
The dashboard SHALL distinguish ingestion completion from enrichment progress and unavailable historical counts.

#### Scenario: Ambiguous submission
- **WHEN** submission times out and the operator retries the same action
- **THEN** reuse the idempotency key and show only server-confirmed status and safe errors.

#### Scenario: Pending enrichment
- **WHEN** ingestion succeeds while enrichment is pending
- **THEN** continue bounded polling with backoff until completion or a visible pause, and cancel on navigation or logout.
