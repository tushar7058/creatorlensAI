# Design

## Context

The local dashboard uses a Redis code and role. Production uses PostgreSQL accounts, Argon2id, OAuth and email challenges. Revision 005 sets verified_at automatically. The API currently disables all auth routes outside production and readiness checks for revision 005. The pending MVP operations spec requires Google login and verified email. This proposal deliberately changes that requirement across both environments.

## Goals / Non-Goals

**Goals** — One two-field flow, persistent credentials and immediate sign-in after registration.

**Non-Goals** — Automatic signup on failed login, self-service password resets, public role selection, linking accounts by email, changes to AI or YouTube APIs.

## Decisions

1. Share one React form with Sign in as default and explicit Create account mode. Use email and current-password or new-password autocomplete, accessible validation, pending state and duplicate-submit protection. Retain authenticated role management. Remove code instructions, Google controls, recovery and fragment token handling.
2. Add POST /api/v1/auth/register and reuse POST /api/v1/auth/password. Accept only the existing email and 12–256 character password contract. Normalize email using existing validation and lowercase convention. Preserve password bytes without trimming. Reuse bounded off-thread Argon2id and dummy verification. Insert a viewer with a unique email in an explicit transaction. Return the existing Session shape on success. Use 409 for registration conflicts, generic 401 for failed sign-in, 422 for invalid input, 429 for throttling and 503 for unavailable dependencies. Include request IDs and no-store headers. Never log credentials.
3. Replace local role-only login with the account ID and epoch session path. Rotate opaque Redis IDs, enforce the existing 30-minute lifetime and check current privileges per request. Keep HttpOnly and SameSite strict, require Secure on Render and permit HTTP only on trusted loopback development origins. Apply existing origin, dashboard header, request size and shared authentication rate limits in both environments. On session creation failure after registration commits, allow retry via Sign in.
4. Add an Alembic revision making verified_at nullable without a default. Preserve historical timestamps, hashes, identity references, disabled flags and roles. Invalidate old sessions at cutover and retire code issuance, Google and mail endpoints. Keep unused historical tables intact. Update readiness for the new schema. Remove OAuth and mail requirements while retaining production HTTPS origin and demo-key restrictions. Keep the local API key outside interactive login.
5. Treat email as an account name. Registration never proves ownership. An administrator must independently identify an account before promoting it or replacing a password. Use a restricted maintenance command accepting an immutable account ID and hidden password prompt, never passwords in arguments. Update the hash and epoch atomically. Preserve disabled state. Document trusted first-admin and local operator provisioning without automatic first-user promotion.

## Risks / Trade-offs

- Unverified addresses can be claimed by another person → never grant trust from email alone. Duplicate signup can reveal that an identifier is occupied.
- Google-only users can lose access → inventory accounts lacking passwords and complete authorized setup before disabling old login. Block cutover until an enabled administrator has password access on existing hosted installations.
- Forgotten passwords require operator assistance → provide a documented recovery path without a public email-only reset endpoint.

## Migration Plan

Back up data and rehearse with a disposable database. Pause writes, apply the migration, complete required account setup and deploy matching API and dashboard. Verify sign-in, logout, permissions and provider-independent startup before reopening traffic. Keep local and hosted databases separate. Roll back only with compatible schema and binaries. Preserve new accounts and never fabricate verification timestamps. Reconcile pending authentication specs before archive.

## Open Questions

No blocking design questions. Confirm the passwordless account inventory and recovery operator before hosted cutover.
