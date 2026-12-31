# Spec Delta

## Purpose
Convert eligible text into traceable creator attributes while keeping revoked, obsolete and unsupported claims out of downstream results.

## ADDED Requirements

### Requirement: Authorized processing
The system SHALL require valid storage and analysis grants before extraction, and additionally discovery and evidence disclosure grants before embedding or publishing profile evidence.

#### Scenario: Missing or denied permission
- **WHEN** a required grant is absent, invalid, revoked or overridden by a content denial
- **THEN** the affected operation is skipped without transmitting the input.

#### Scenario: Change during inference
- **WHEN** a policy revision or current source version changes in flight
- **THEN** stale results are discarded and previously affected evidence is immediately ineligible.

### Requirement: Validated text evidence
The system SHALL label fixture outputs, treat source instructions as data, and accept only bounded, schema-valid topics, languages and formats with exact evidence from the same version.

#### Scenario: Invalid response
- **WHEN** output has extra fields, sensitive claims, invalid references or mismatched character ranges
- **THEN** at most one repair is allowed and persistent failure produces a safe error without publishing claims.

#### Scenario: Uncertain attribute
- **WHEN** no source passage supports a claim
- **THEN** it remains unknown and the system attaches only server-owned provenance to accepted evidence.

### Requirement: Durable outcomes
The system SHALL expose separate authenticated enrichment progress, bounded retries and idempotent effects without changing ingestion outcomes.

#### Scenario: Lost or repeated delivery
- **WHEN** delivery fails, a lease expires or the same version is processed concurrently
- **THEN** pending work is recoverable and each logical result and terminal failure counts at most once per job.

#### Scenario: Existing corpus
- **WHEN** an operator requests backfill or repeats it after completion
- **THEN** missing eligible results are scheduled and compatible completed results are reused.

### Requirement: Compatible vectors and current profiles
The system SHALL bind vectors to a versioned embedding space and aggregate only current eligible cited insights into reproducible profiles.

#### Scenario: Incompatible output
- **WHEN** a vector is nonfinite, zero, incorrectly sized or from another model space
- **THEN** it is excluded from indexing and comparison.

#### Scenario: Concurrent refresh
- **WHEN** an older profile build finishes after a newer revision
- **THEN** the older build cannot replace the newer profile or restore revoked evidence.
