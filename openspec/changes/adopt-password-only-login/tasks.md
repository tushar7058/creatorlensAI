# Tasks

## 1. Account storage and transition

- [x] 1.1 Add disposable migration tests for verified, disabled, privileged and Google-only accounts. Verify new accounts have no verification timestamp.
- [x] 1.2 Add the Alembic migration, update readiness checks and test retention of existing identities and password hashes.
- [x] 1.3 Test and implement a restricted password setup and recovery command with hidden input, account ID targeting, epoch invalidation and no role or disabled-state changes.

## 2. Password authentication

- [x] 2.1 Add API tests for explicit registration, duplicate races, normalization, incorrect credentials, disabled accounts and role injection in local and production modes.
- [x] 2.2 Implement viewer registration with immediate session creation and shared password sign-in using the existing credential schema and hashing controls.
- [x] 2.3 Enforce same-origin checks, shared attempt limits, cookie rotation, logout, role rechecks and safe dependency failures. Verify account persistence across restarts.
- [x] 2.4 Remove interactive code, OAuth and email-token paths and their configuration requirements. Test rejection of obsolete credentials and preserve production origin checks, YouTube and model access.

## 3. Dashboard and release

- [x] 3.1 Add browser tests for accessible registration, automatic sign-in, logout, returning sign-in, expiry and failure handling on Vite and built FastAPI.
- [x] 3.2 Replace both login screens with one email/password form. Retain role management and remove obsolete controls and token handling.
- [x] 3.3 Update README, API contracts, decisions, environment examples and Render settings. Document operator provisioning, account recovery, migration gates, rollback and superseded OpenSpec requirements.
- [x] 3.4 Run locked installs, lint, types, isolated integration tests, browser suites, production build and secret checks. Rehearse cutover locally and record outstanding hosted checks without deploying.
