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

### Requirement: Verified production accounts
Production SHALL support Google sign-in and verified email/password accounts with revocable server-side sessions.

#### Scenario: Invalid identity
- **WHEN** a callback fails identity checks or a matching email belongs to an unlinked account
- **THEN** reject automatic sign-in to that account and require verified ownership before linking.

#### Scenario: Recovery and replay
- **WHEN** a reset succeeds
- **THEN** invalidate existing sessions and reject reused or expired tokens without disclosing account existence.

#### Scenario: Access boundaries
- **WHEN** a viewer requests ingestion, an operator requests role management, or a revoked account uses a prior session
- **THEN** deny the operation before any side effect.

#### Scenario: Production bypass
- **WHEN** a local login code, demo API key or cross-origin mutation is submitted in production
- **THEN** reject it, including when the session store is unavailable.

### Requirement: Render configuration
Production SHALL validate its trusted HTTPS origin, private service connections and required secrets before accepting traffic.

#### Scenario: Configuration failure
- **WHEN** required configuration or database compatibility is missing
- **THEN** fail startup or readiness without exposing credentials or silently entering local mode.

#### Scenario: Restart
- **WHEN** a worker or dispatcher restarts with outstanding work
- **THEN** persisted jobs remain recoverable and retries preserve idempotency and current access checks.
