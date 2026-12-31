# Spec Delta

## Purpose
Let researchers discover eligible creators from a campaign brief and inspect the current evidence behind each recommendation.

## ADDED Requirements

### Requirement: Bounded search with hard filters
POST /api/v1/discovery/search SHALL accept a trimmed query of 1–500 characters, top_k of 1–20 and optional languages_any, topics_any and content_types filters. Each candidate SHALL satisfy every supplied category on the same item, with alternatives within each category.

#### Scenario: Exact topic
- **WHEN** the only topic is "Python for beginners" and topics_any contains only "Python"
- **THEN** neither branch includes that item. Unknown attributes also fail an explicit filter.

#### Scenario: Invalid brief
- **WHEN** the query is blank or top_k exceeds 20
- **THEN** return 422 with a safe error code and request ID before embedding.

### Requirement: Reproducible cited ranking
The service SHALL fuse lexical and compatible vector ranks per item, rank each creator by their best item and return at most top_k distinct creators with one to three distinct cited items each.

#### Scenario: Equal scores
- **WHEN** two creators tie on an unchanged corpus
- **THEN** repeated requests order them by creator ID and give stable evidence identifiers, source URIs, observed dates and exact excerpts.

#### Scenario: No support
- **WHEN** candidates have no verified relevant passage or only a hash collision
- **THEN** return an empty results array without invented reasons or probabilities.

### Requirement: Current authorized evidence
Both search and GET /api/v1/creators/{creator_id} SHALL exclude unknown, denied, revoked or stale evidence before ranking and disclosure.

#### Scenario: Revocation between ranking and response
- **WHEN** final validation finds a changed policy or source version
- **THEN** omit affected evidence and any unsupported claims, with no fallback to stored historical profiles.

#### Scenario: Inaccessible creator
- **WHEN** a creator is missing or has no discloseable evidence
- **THEN** detail returns the same safe 404 response shape and a request ID.

### Requirement: Transparent availability
The service SHALL identify fixture mode, applied filters and retrieval mode. It SHALL never compare vectors across incompatible spaces.

#### Scenario: Query embedding unavailable
- **WHEN** embedding fails validation or times out and fallback is enabled
- **THEN** return policy-filtered lexical matches with a lexical-only notice.

#### Scenario: Required dependency failure
- **WHEN** vectors are mandatory and unavailable, or database eligibility cannot be established
- **THEN** return 503 with a request ID and no candidate data.
