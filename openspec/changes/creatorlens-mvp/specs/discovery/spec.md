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
