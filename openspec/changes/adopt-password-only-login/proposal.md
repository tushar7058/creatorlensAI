# Proposal

## Why

Register once with an email and password, open the dashboard immediately and use those credentials on future visits. Local and Render users should see the same two actions without a terminal, external identity provider or mailbox step.

## What Changes

- Add explicit Create account and Sign in actions everywhere. Preserve sessions, sign-out, existing password hashes and role restrictions.
- **BREAKING** Retire Google sign-in and linking, local login codes, verification and email recovery flows. Remove authentication-only Google and mail configuration. Keep Google AI and YouTube integrations independent.
- Treat new emails as unverified identifiers. Preserve existing accounts and provide a controlled transition for passwordless users before cutover. No self-service password replacement by email alone.
- This separate proposal supersedes the unfinished local-only approach and replaces the conflicting Google and verified-email requirement in the pending creatorlens-mvp operations change. Reconcile those plans before archiving. Leave their files untouched here.

## Capabilities

### New Capabilities

- `password-authentication` defines persistent email/password registration and login across environments, account migration and session access.

### Modified Capabilities

None. The repository currently has no archived baseline specs.

## Impact

FastAPI authentication routes and middleware, account migration, Redis sessions, local CLI, dashboard, Render configuration, documentation and tests. Reuse PostgreSQL, Redis and Argon2id. Existing noninteractive local benchmark credentials remain restricted to local tooling.
