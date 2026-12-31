## ADDED Requirements

### Requirement: Idempotent normalized ingestion
The system SHALL validate registered data sources and persist stable identity and content versions.

#### Scenario: Repeat unchanged batch
- **WHEN** the same fixture dataset is ingested twice
- **THEN** the second batch SHALL add no duplicate creator/content/version rows and report unchanged records.

#### Scenario: Update one item
- **WHEN** exactly one source record changes
- **THEN** only that item's current version SHALL change and old derived artifacts SHALL cease to be eligible.

#### Scenario: Invalid record
- **WHEN** a batch contains an invalid record
- **THEN** the invalid record SHALL be quarantined with a safe reason and valid records may proceed.

### Requirement: Recoverable asynchronous processing
The system SHALL persist job status and support bounded retries and duplicate delivery.

#### Scenario: Duplicate delivery
- **WHEN** a broker delivers an existing job twice
- **THEN** claims and idempotent writes SHALL prevent duplicate effects.

#### Scenario: Failed publish
- **WHEN** a job is committed but publication fails
- **THEN** the persisted outbox SHALL allow recovery without requiring a new ingestion request.
