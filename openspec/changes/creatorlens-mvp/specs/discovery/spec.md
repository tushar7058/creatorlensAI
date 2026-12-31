## ADDED Requirements

### Requirement: Evidence-grounded creator search
The system SHALL rank eligible creator content using lexical and vector retrieval and return supported creator-level matches.

#### Scenario: Relevant result
- **WHEN** a search matches eligible content
- **THEN** each returned creator SHALL have valid evidence from current source versions and an identifiable source URI.

#### Scenario: Explicit filters
- **WHEN** a request specifies language or topic filters
- **THEN** retrieval SHALL preserve those filters even when model parsing fails.

#### Scenario: No evidence
- **WHEN** there is no eligible supporting evidence
- **THEN** the result SHALL be empty or clearly insufficient; no fabricated match.

### Requirement: Deterministic access policy
The system SHALL deny unknown and revoked permissions before model calls, indexing and output.

#### Scenario: Revocation
- **WHEN** a creator or content grant is revoked
- **THEN** later discovery calls SHALL exclude its evidence even if a prior embedding exists.

#### Scenario: Invalid model output
- **WHEN** an explanation includes an invalid source ID
- **THEN** validation SHALL reject it and use eligible deterministic evidence or return no explanation.

### Requirement: Provider transparency
The system SHALL distinguish fixtures, live provider and degraded retrieval.

#### Scenario: Unavailable vector provider
- **WHEN** embeddings are unavailable and lexical fallback is configured
- **THEN** results SHALL include an explicit lexical-only notice.

### Requirement: Authorized live text extraction
Live extraction SHALL support configurable Google Gemini and Groq adapters, validate model capability and enforce destination-specific permissions.

#### Scenario: Provider outage
- **WHEN** Gemini times out
- **THEN** use Groq only if explicitly enabled and independently authorized for the input, otherwise terminate within the retry budget with a safe failure.

#### Scenario: Invalid or stale result
- **WHEN** evidence remains invalid after one repair or permissions or source versions change during processing
- **THEN** discard the result without publishing unsupported claims or switching to fixture data.

#### Scenario: Provider transparency
- **WHEN** authorized live work completes
- **THEN** record actual provider and model provenance and distinguish live processing, fallback and synthetic data in responses and displays.

### Requirement: Compatible Google embeddings
Live retrieval SHALL isolate fixture and live spaces and validate query and document compatibility before scoring.

#### Scenario: Unapproved campaign brief
- **WHEN** the brief lacks permission for external embedding
- **THEN** send no brief externally and return permitted lexical results with a notice or a safe failure when vectors are mandatory.

#### Scenario: Model transition
- **WHEN** the embedding model, revision or dimension changes
- **THEN** backfill current eligible documents separately and exclude mismatched, invalid and stale vectors before ranking.
