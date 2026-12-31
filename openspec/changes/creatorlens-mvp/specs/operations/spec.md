## ADDED Requirements

### Requirement: Reproducible demo
The project SHALL provide reproducible local setup, synthetic corpus and executable tests.

#### Scenario: Fresh environment
- **WHEN** documented setup is followed with prerequisites installed
- **THEN** migrations, seed, API and worker SHALL run without paid provider credentials.

### Requirement: Observable failures
The system SHALL report safe job and retrieval diagnostics without credentials or raw unauthorized content.

#### Scenario: Provider failure
- **WHEN** model calls exceed retry limits
- **THEN** a safe failure state and correlated structured log SHALL be recorded.

### Requirement: Honest evaluation
The project SHALL report measured metrics with corpus, model mode, configuration, run timestamp and limitations.

#### Scenario: No evaluation run
- **WHEN** no benchmark has been executed
- **THEN** UI and documentation SHALL show not evaluated rather than generated numbers.
