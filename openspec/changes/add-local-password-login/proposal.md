# Proposal

## Why

Local users currently need a terminal-generated code every time their session expires. A reusable account lets them register once and return with their email and password.

## What Changes

- Replace the local dashboard code form with explicit Create account and Sign in actions. Successful registration opens the dashboard immediately without mail or a verification step.
- Persist local credentials separately from production identities. Sign-out, session expiry and service restarts preserve the account.
- Default new accounts to viewer. Provide a one-time trusted local procedure to grant operator access for Jobs and Evaluation.
- Retain the local code API for existing CLI clients only. Keep Render Google sign-in, verified password accounts, recovery and access controls unchanged.

## Capabilities

### New Capabilities

- `local-password-login` covers registration, repeat login, role checks and environment isolation for the local dashboard.

### Modified Capabilities

None. The pending MVP production identity requirements remain in force.

## Impact

FastAPI session routes, PostgreSQL migration, Redis session handling, React login UI, tests and onboarding documentation. Reuse Argon2id and existing infrastructure. No new service, mail provider or Render credential.
