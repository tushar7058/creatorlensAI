# Spec Delta

## Purpose

Help signed-in researchers discover real creators through attributed public YouTube video matches.

## ADDED Requirements

### Requirement: Explicit source choice
Discover SHALL default to local search and disclose that submitting a separate YouTube query sends its keywords to Google. Only authenticated dashboard users with current viewer, operator or admin access MAY submit.

#### Scenario: Local use
- **WHEN** a user types, searches locally or changes sources
- **THEN** no external YouTube request occurs and no local brief transfers into the YouTube form

#### Scenario: Unauthorized submission
- **WHEN** a session is absent, expired or revoked, or a mutation fails origin or dashboard header checks
- **THEN** reject before external access or quota reservation

### Requirement: Source fidelity
A valid YouTube search SHALL show up to ten video matches in provider order with unchanged titles, channel names, publication dates, direct video and channel links, observation time and visible YouTube attribution.

#### Scenario: Empty local corpus
- **WHEN** a signed-in viewer searches YouTube and two videos from one channel match
- **THEN** both appear in order even with zero local creators, without synthetic labels, inferred claims or CreatorLens scores

#### Scenario: No matches
- **WHEN** YouTube returns a valid empty list
- **THEN** show a YouTube-specific empty state without fallback

### Requirement: Bounded and private access
The service SHALL keep credentials server-side, enforce shared budgets, and exclude queries and results from durable storage, logs, enrichment, embeddings and evaluation.

#### Scenario: Invalid or disabled request
- **WHEN** a query is blank or exceeds 200 characters, the key is missing, or the quota store is unavailable
- **THEN** return a documented error with request ID without contacting YouTube

#### Scenario: Concurrent requests
- **WHEN** two eligible searches compete for the final daily reservation
- **THEN** at most one contacts YouTube and the other receives HTTP 429

#### Scenario: Upstream failure
- **WHEN** the provider times out, rejects credentials, exhausts quota or returns malformed data
- **THEN** show a safe error distinct from empty results without exposing credentials, raw payloads or automatic retries

#### Scenario: Stale result
- **WHEN** the user changes source, signs out or supersedes a request
- **THEN** discard obsolete results and prevent delayed responses from repopulating the view
