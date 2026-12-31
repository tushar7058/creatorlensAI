# Spec Delta

## Purpose

Allow users to register once and sign in with email and password across local and hosted dashboards.

## ADDED Requirements

### Requirement: Explicit registration
The dashboard SHALL offer Create account and Sign in with only email and password in both environments. Registration SHALL create a persistent viewer account and sign the user in immediately without verification, OAuth, email delivery or login codes.

#### Scenario: First use
- **WHEN** a new user selects Create account and submits valid credentials
- **THEN** the dashboard opens with viewer permissions and no additional authentication step

#### Scenario: Duplicate registration
- **WHEN** concurrent registrations use the same normalized email
- **THEN** only one account is created and a duplicate cannot overwrite credentials, obtain a session or alter privileges

### Requirement: Returning users
Sign in SHALL authenticate only an existing enabled password account. Account data SHALL survive logout, session expiry and application restarts.

#### Scenario: Returning after logout
- **WHEN** a user returns after logout or restart and submits the original credentials
- **THEN** the same account and current authorized role are restored without registration

#### Scenario: Invalid credentials
- **WHEN** the email is unknown, the password is wrong or the account is disabled or passwordless
- **THEN** return the same generic authentication failure without creating or changing an account

### Requirement: Access and credential protection
The service SHALL store only password hashes, enforce server-side access checks, rate limits and same-origin submissions, and revoke expired, disabled or signed-out sessions.

#### Scenario: Revoked access
- **WHEN** a session is replayed after logout, password replacement or role revocation
- **THEN** protected endpoints reject it before performing work

#### Scenario: Unsafe request
- **WHEN** a client submits a role during registration, exceeds the attempt limit or submits credentials cross-origin
- **THEN** reject the request before writing an account or issuing a session

### Requirement: Password-only transition
Existing password users SHALL retain credentials and privileges. Retired sign-in methods SHALL grant no access. An unverified email SHALL confer no proof of ownership.

#### Scenario: Existing Google-only account
- **WHEN** someone tries to register an address belonging to a passwordless account
- **THEN** keep that account reserved and require an independently authorized password setup procedure

#### Scenario: Provider-free startup
- **WHEN** the web service starts locally or on Render without OAuth or mail credentials
- **THEN** registration and sign-in work, old callbacks, email tokens and local codes cannot authenticate, and YouTube and AI settings remain independent
