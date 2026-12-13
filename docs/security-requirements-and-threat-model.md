# Security Requirements Traceability and Threat Model

## Scope and evidence

This document maps the supplied course Section 5.3 risk names to umAnI's
security requirements and records a source-derived data-flow diagram and
STRIDE analysis. Risk names are used instead of OWASP category numbers, as
required by Section 5.3. Confirm that these names match the exact OWASP Top 10
edition specified by the course syllabus.

The analysis is based on this repository's application code, local Supabase
configuration, and SQL/Edge Function sources. It is not a penetration test or
proof that every control works in production. The project owner's deployment
record reports production migrations through `20261229000000` and an active,
JWT-verified `admin-user-management` function. This record was not freshly
queried during this documentation update. The Auditor approval fix is deployed,
but the latest known request remains pending until the owner retries approval.
Hosted key provisioning, lockout SQL, provider settings, and end-to-end
authorization behavior still need verification.

Submission-facing summaries are also provided in
[`security_design.md`](./security_design.md) and
[`threat_model_and_risks.md`](./threat_model_and_risks.md).

CIA abbreviations: **C** = Confidentiality, **I** = Integrity, **A** =
Availability. A status of "local" means source or tests exist in this
repository; it does not mean the control is active in production.

## Security requirements traceability

| ID | Security requirement | CIA | OWASP risk by name | Control and source evidence | Status / gap |
|---|---|---|---|---|---|
| SR-01 | Enforce authorization on the server for every protected record and operation; deny by default and verify resource ownership. | C, I | Broken Access Control | G1/G5 permission checks, active-account checks, RLS, and protected RPCs; S4/S5 adds resource-action permissions and ownership rules. See [`G1`](../supabase/migrations/20261210000000_add_rbac_g1_g4.sql), [`G5`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql), and [`S4/S5`](../supabase/migrations/20261215000000_implement_s4_s5_resource_crud.sql). | Deployment history includes G1/G5 and S4/S5 migrations; live RLS and ownership behavior still require end-to-end verification. |
| SR-02 | Never store application passwords in plaintext; protect confidential fields with encryption and keep cryptographic keys out of source control. | C, I | Cryptographic Failures | Passwords are handled by Supabase Auth; local password checks are in [`validation.py`](../src/services/validation.py). Fernet helpers and contact-field migration sources are in [`data_protection.py`](../src/security/data_protection.py) and the S7 migration. Environment examples contain blank values in [`.env.example`](../.env.example). | Local code exists; hosted encryption/key provisioning is unverified. A Gemini key placed in a desktop app environment is extractable by that device's user and must not be treated as a server secret. |
| SR-03 | Pass untrusted values as query/RPC parameters and validate inputs; never build executable SQL by concatenating user input. | C, I, A | Injection | Supabase query-builder and RPC interfaces are used by application repositories; shared input validation is in [`validation.py`](../src/services/validation.py), and Edge Function request validation is in the function sources. | Source-level controls exist, but no dedicated live SQL-injection test was found. Review any future raw SQL or dynamic query construction separately. |
| SR-04 | Use non-enumerating login errors, a strong password policy, bounded sessions, and throttling; enforce lockout state in the shared login flow. | C, A | Identification and Authentication Failures | Shared login handling is in [`authentication.py`](../src/security/authentication.py); the [`login-lockout Edge Function`](../supabase/functions/login-lockout/index.ts) derives a keyed fingerprint from normalized email and the forwarded client IP. The [`lockout migration`](../supabase/migrations/20261230000000_secure_client_scoped_login_lockout.sql) stores five failures per email/client in 15 minutes and locks that pair for 15 minutes. Inactive users are rejected after valid credentials are checked and see a deactivation message; invalid credentials retain the generic response. | The user reports that both lockout migrations are applied, the updated function is deployed, and `LOGIN_LOCKOUT_HMAC_SECRET` is present. The secret length and deployed gateway header behavior remain unverified; re-test lockout consistency. Lockout details are not returned to callers. Direct Auth API clients can bypass this custom flow, so Supabase IP throttling remains a separate control. |
| SR-05 | Record security-relevant authentication, authorization, and data changes; redact sensitive values and protect audit integrity. | C, I | Security Logging and Monitoring Failures | G5 audit functions and the S6 HMAC-chain migration; see [`S6 notes`](./s6_audit_migration_notes.md) and the S6 migration. | Deployment history includes S6. Signing-key provisioning, alerting, and live tamper verification remain unconfirmed. |
| SR-06 | Pin application dependencies and regularly identify known vulnerable or outdated packages. | C, I, A | Vulnerable and Outdated Components | Direct Python dependencies are pinned; CI runs Ruff, pytest, Bandit, and `pip-audit` in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). [`security-scan-findings.md`](./security-scan-findings.md) records the current results. | Partial: `pip-audit` reports known advisories for `cryptography==44.0.3` in `requirements-encryption-service.txt`; the upgrade is unresolved. The app code imports `cryptography`, but the base `requirements.txt` does not pin it directly. |
| SR-07 | Use secure defaults: no default administrator password, no committed secrets, and no exposed debug configuration in production. | C, I, A | Security Misconfiguration | [`.env.example`](../.env.example) contains blank secret values; no default administrator password was found in the repository. Local Auth/API settings are in [`config.jsonc`](../supabase/config.jsonc). | Partial/unverified: `config.jsonc` refers to `./seed.sql`, but no seed SQL file is present. Hosted debug settings, Auth allowlists, and production secrets require independent review. |

## Risk register

Scores are an initial qualitative assessment of the repository's current
design, not measured incident probabilities. Re-score them after production
configuration and deployment are verified. Likelihood and impact use a 1-5
scale; score = likelihood x impact. Bands: 1-4 Low, 5-9 Moderate, 10-16 High,
17-25 Critical.

| ID | Risk event | Likelihood | Impact | Score | Treatment and control evidenced in code | Status / residual risk |
|---|---|---:|---:|---:|---|---|
| R-01 | A farmer reads or changes another farmer's comparison. | 3 | 4 | 12 High | **Mitigate:** filter reads by the authenticated farmer and require owner-scoped permissions for writes. [`comparison_records.py`](../src/views/farmer_portal/comparison_records.py) scopes reads to the authenticated user; the [`S4/S5 migration`](../supabase/migrations/20261215000000_implement_s4_s5_resource_crud.sql) adds owner checks to update/delete RPCs. | Deployment history includes S4/S5; hosted owner-isolation behavior has not been directly exercised. |
| R-02 | An account gains or changes a role without authorization. | 2 | 5 | 10 High | **Mitigate:** restrict role changes to Admin permissions, deny self-target changes, and protect the last active Admin. These checks are in the [`G5-G7 migration`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql) and Admin management function sources. | Local controls exist; live database and Edge Function enforcement are unverified. |
| R-03 | A deactivated account continues to read or mutate protected records. | 2 | 4 | 8 Moderate | **Mitigate:** require active-account status in authorization helpers and database policies. The [`G1-G4`](../supabase/migrations/20261210000000_add_rbac_g1_g4.sql) and [`G5-G7`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql) migrations define these checks. | Core deployment was user-reported, but hosted policies and behavior have not been independently verified. |
| R-04 | Password guessing or password spraying compromises an account. | 3 | 5 | 15 High | **Mitigate:** use a generic login rejection, Supabase's configured IP rate limit, and a server-recorded five-failure/15-minute lockout scoped to the normalized email and forwarded client IP. | Local SQL, Edge Function, and client changes exist; hosted deployment is unverified. Direct Auth API clients can bypass the shared app login flow; trusted forwarded-IP behavior must be confirmed for the deployed gateway. |
| R-05 | A stolen session is reused after logout or beyond its intended lifetime. | 2 | 4 | 8 Moderate | **Mitigate:** configure one-hour JWTs and refresh-token rotation, locally sign out, and record revoked sessions through the [`G3 session migration`](../supabase/migrations/20261212000000_implement_g3_session_management.sql). | Configuration is local and G3 application was user-reported; immediate denial of a stolen access token depends on the hosted database checks being active. |
| R-06 | Malformed user input alters a query or produces invalid comparison data. | 2 | 4 | 8 Moderate | **Mitigate:** use Supabase query-builder/RPC parameters and validate values before use. Relevant controls include [`validation.py`](../src/services/validation.py) and the input checks in [`comparison_records.py`](../src/views/farmer_portal/comparison_records.py). | Source-level controls exist; no live injection test is evidenced. |
| R-07 | A privileged Admin operation is invoked with a stale or insufficiently authorized session. | 2 | 5 | 10 High | **Mitigate:** require an Admin permission and recent signed password-authentication claims; the database checks are in the [`G5-G7 migration`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql), with corresponding checks in Edge Function sources. | Recent-auth checks exist locally; Edge Function deployment and live enforcement are unverified. |
| R-08 | Security events are altered, deleted, or cannot be attributed during investigation. | 2 | 4 | 8 Moderate | **Mitigate:** record events with audit triggers and add an HMAC-linked audit chain in the [`S6 migration`](../supabase/migrations/20261216000000_s6_tamper_evident_audit.sql). | Deployment history includes S6; signing-key provisioning and live chain/monitoring verification are unconfirmed. |
| R-09 | Buyer contact information is disclosed to an unauthorized reader. | 3 | 4 | 12 High | **Mitigate:** restrict buyer-profile access by permission and encrypt selected contact fields using [`data_protection.py`](../src/security/data_protection.py) and the [`S7 migration`](../supabase/migrations/20261217000000_s7_buyer_contact_data_protection.sql). | Deployment history includes S7; Fernet key provisioning, contact-data cutover, and hosted access behavior remain unverified. |
| R-10 | The desktop Gemini integration exposes its API key or sends more user context than intended. | 3 | 4 | 12 High | **Mitigate (partial):** read the key from an environment variable rather than hard-coding it; see [`gemini_service.py`](../src/services/farmer_portal/gemini_service.py). | The key remains accessible to the desktop user and prompt/context is sent directly to Google. A server-side proxy and data-minimization review are not implemented. |
| R-11 | A vulnerable or outdated dependency is used in a release. | 3 | 4 | 12 High | **Mitigate (partial):** pin direct Python dependencies in [`requirements.txt`](../requirements.txt) and run tests, Ruff, Bandit, and `pip-audit` in [CI](../.github/workflows/ci.yml). | `pip-audit` runs in CI but reports unresolved `cryptography==44.0.3` advisories; resolve or formally accept them before claiming this risk is controlled. |

## Access-control model

### Model applied

The application uses **RBAC with owner-scoped resource checks** (a hybrid
role-and-resource authorization model):

- The four business roles are Farmer, Buyer, Admin, and Auditor.
- `user_roles` assigns roles, `role_permissions` maps roles to permissions,
  and `has_permission()` is the central authorization helper.
- RLS policies, RPCs, and Edge Functions enforce permissions on the server.
  For own-record operations, the authenticated user identity must also match
  the target resource owner. Active-account checks and recent password
  authentication add context to selected decisions.
- This model fits the system because users have distinct work responsibilities,
  while farmers and buyers should normally operate only on their own records.
  Auditor is read-only and Admin operations are separately permission-gated.

This is **not DAC**: ordinary users cannot freely grant other users access.
It is **not formal MAC**: records do not carry mandatory security labels that
are compared against user clearances.

### Bell-LaPadula and Biba relationship

The authorization design provides **principle-level confidentiality
protection** similar to least-privilege/need-to-know: a user should read only
records allowed by role and ownership checks. This resembles the intent of
Bell-LaPadula's read restrictions, but it is **not a Bell-LaPadula
implementation** because the application has no confidentiality-label lattice
or formal no-read-up/no-write-down rules.

Integrity is supported by server-side write permissions, input validation,
Admin review actions, owner checks, and read-only Auditor access. These controls
are **inspired by integrity separation associated with Biba**, but are **not a
formal Biba implementation**: records and users have no integrity levels or
no-write-up/no-read-down lattice.

### Least privilege and permission rationale

The role-permission matrix in
[`rbac_gate_check.md`](./rbac_gate_check.md#complete-role-permission-matrix)
lists every permission, grant, and operational reason. Farmer and Buyer
permissions are scoped to their own records; marketplace reads exist to support
farmer comparisons; Admin permissions cover account, verification, and offer
administration; Auditor permissions are read-only and limited to audit duties.
The permission descriptions are also seeded in the RBAC migrations.

### Separation of duties

Offer submission and offer review are separate permissions and roles. The
S4/S5 `admin_review_offer` RPC additionally rejects review when the
authenticated reviewer owns the offer; its owner-exclusion predicate is
covered by `test_s5_resource_mutations_are_owned_and_non_destructive_where_required`
in `tests/test_rbac_migration_contract.py`. This is a local source control,
and the deployment record includes S4/S5, but the owner-exclusion behavior
has not been directly tested against the hosted database. The earlier G5
review RPC records the reviewer but does not contain this owner-exclusion rule.

### Authentication status

Supabase Auth handles password hashing; local validation enforces the password
length/category policy and generic login errors. The five-failure/15-minute
lockout flow uses an Edge Function and a keyed client fingerprint; deployment
is unverified. Direct public lockout RPC execution is revoked, and the function
does not disclose lock status or account existence. Optional authenticator-app MFA is not
enabled in local Supabase config (`enroll_enabled` and `verify_enabled` are
false), and no app MFA enrollment/verification flow was found. See the [S2
status and limitations](./rbac_gate_check.md#s2-remaining-requirements).

The model is present in migration and application source, and the deployment
record includes G1-G5 and S4-S7 migrations plus
`admin-user-management`. Hosted behavior, signing/encryption keys, and
remaining configuration are not fully verified. See the
[complete role-permission matrix](./rbac_gate_check.md#complete-role-permission-matrix).

## Data-flow diagram

The diagram shows flows found in source. It does not assert that every
Edge Function, provider credential, or hosted configuration is deployed.

```mermaid
flowchart LR
    subgraph TB1["TB-1: User device"]
        actor["Farmer / Buyer / Admin / Auditor"]
        app["umAnI Flet desktop app"]
        callback["Recovery callback<br/>127.0.0.1:8765"]
    end

    subgraph TB2["TB-2: Supabase public APIs"]
        auth["Supabase Auth"]
        api["Supabase Data API<br/>PostgREST and RPC"]
    end

    subgraph TB3["TB-3: Supabase privileged functions"]
        edge["Supabase Edge Functions"]
        secrets["Function environment secrets"]
    end

    subgraph TB4["TB-4: Supabase database"]
        db["PostgreSQL<br/>profiles, RBAC, offers,<br/>comparisons, audit"]
    end

    subgraph TB5["TB-5: External providers"]
        email["Configured Auth email provider"]
        geo["Geoapify"]
        gemini["Google Gemini API"]
    end

    subgraph TB6["TB-6: Email browser"]
        browser["User email client / browser"]
    end

    actor -->|"Credentials and business data"| app
    app -->|"HTTPS sign-in, signup, reset; publishable key"| auth
    auth -->|"Access and refresh session"| app
    app -->|"HTTPS queries/RPCs; publishable key plus JWT"| api
    api -->|"RLS and database RPCs"| db
    auth -->|"Auth identity and configured signup trigger"| db
    app -->|"JWT-authenticated function requests"| edge
    edge -->|"Authorized service-role operations"| db
    secrets -.->|"Server-side keys"| edge
    edge -->|"Address/coordinates"| geo
    app -->|"Prompt/context; local environment API key"| gemini
    auth -->|"Recovery/invitation email"| email
    email --> browser
    browser -->|"Opens recovery link on same device"| callback
    callback -->|"Validates recovery session and updates password"| auth
```

### Trust boundaries

| Boundary | Crossing |
|---|---|
| TB-1 | Human users and the local Windows device/application. The desktop client is user-controlled and cannot be trusted to enforce authorization. |
| TB-2 | Desktop client to Supabase Auth and the public Data API over the network. The publishable key identifies the project; the user JWT supplies the authenticated identity. |
| TB-3 | Edge Functions and their server-side secrets. These functions can use privileged credentials and must verify the caller and requested operation before privileged work. |
| TB-4 | Application/Edge Function operations to PostgreSQL, where RLS, permissions, triggers, and RPCs enforce data access. |
| TB-5 | umAnI/Supabase to email, geocoding, and AI providers. Data leaves the application's direct control at these integrations. |
| TB-6 | Email/browser content to the loopback recovery callback. A link opened in a browser can deliver short-lived recovery material to a local listener. |

## STRIDE analysis by boundary

STRIDE abbreviations: **S** Spoofing, **T** Tampering, **R** Repudiation,
**I** Information Disclosure, **D** Denial of Service, **E** Elevation of
Privilege.

| Boundary | Threat scenarios (S / T / R / I / D / E) | Existing controls and residual risk |
|---|---|---|
| TB-1: User/device to desktop app | **S:** stolen credentials impersonate a user. **T:** a user modifies the local app or submits altered fields. **R:** a user disputes an action performed by the client. **I:** local tokens, environment values, or displayed personal data are exposed. **D:** local failure or repeated attempts disrupt access. **E:** a modified client claims another role. | Supabase is the authorization authority; client-side role/UI checks are not sufficient. Recovery uses a loopback callback with host/origin checks and security headers. A Gemini API key available to a desktop process is not secret from that device's user. |
| TB-2: Desktop app to Supabase Auth/Data API | **S:** stolen bearer tokens are replayed. **T:** IDs or RPC parameters are altered to target another record. **R:** unauthenticated callers submit login-failure events. **I:** incorrect RLS or grants expose protected records. **D:** password guessing or public API abuse consumes resources or triggers account lockout. **E:** direct RPC invocation bypasses hidden UI controls. | Supabase Auth issues JWTs; database permissions/RLS and RPCs are intended to enforce authorization. Local config sets IP throttling. Lockout increments use a service-role-only RPC behind the Edge Function and are scoped by a keyed email/client fingerprint. The custom flow's SQL, function, trusted proxy-IP behavior, and server secret must be deployed/configured; direct Auth API clients can bypass the shared app flow. |
| TB-3: Edge Functions and privileged credentials | **S:** forged or mismatched caller claims are accepted. **T:** a privileged function performs an unapproved mutation. **R:** actor identity is missing from audit events. **I:** a service credential is exposed. **D:** expensive function calls exhaust resources. **E:** a confused-deputy flaw lets a caller misuse service-role authority. | Shared Edge RBAC checks caller claims and permissions and records audit events; Admin-sensitive operations check recent password authentication. `admin-user-management` deployment is recorded; other function behavior and hosted secrets require verification. |
| TB-4: Application/Edge Functions to PostgreSQL | **S:** a request is associated with an invalid or unintended user identity. **T:** altered IDs or parameters target another user's rows or change protected data. **R:** an action lacks reliable actor or outcome attribution. **I:** an incorrect RLS policy, grant, or RPC exposes data. **D:** expensive queries or contention interrupt database access. **E:** an over-permissive RPC, trigger, or policy grants unauthorized access. | Supabase query/RPC parameters, RLS, permission checks, owner checks, and audit functions provide local controls. Deployment history includes S4/S5 and S6; live RLS behavior and S6 signing-key verification remain outstanding. |
| TB-5: umAnI/Supabase to external providers | **S:** a provider credential is misused or a substituted email misleads a user. **T:** a provider response or email content is altered. **R:** an invitation, recovery, or provider request cannot be attributed. **I:** account identifiers, recovery links, addresses, coordinates, or prompts/context are disclosed. **D:** provider outage, abuse, or quota exhaustion interrupts a feature. **E:** a crafted provider response or replayed recovery link leads to an unauthorized action. | Geoapify keys are read by Edge Functions from environment settings; geocoding requests validate payloads and use bounded timeouts. The desktop Gemini integration sends prompt/context directly to Google using a local environment key, which is accessible to that device's user. Recovery uses Supabase Auth, an exact loopback redirect, short-lived in-memory state, and session validation. Hosted provider, SMTP/template, and redirect settings are not independently verified. |
| TB-6: Email/browser to loopback callback | **S:** a malicious page attempts to impersonate the recovery browser flow. **T:** callback payload, Host, or Origin is altered. **R:** a password change is denied or disputed. **I:** URL-fragment tokens are exposed through browser history or referrers. **D:** port 8765 is occupied or local callback requests are flooded. **E:** a stale/replayed token changes a password. | The callback binds to loopback, checks Host/Origin, limits request size, uses no-store/no-referrer/CSP headers, validates the Supabase session, and consumes short-lived in-memory state. The same-device requirement and hosted redirect configuration remain operational dependencies. |

## Follow-up verification

1. Confirm the exact OWASP Top 10 edition required by the syllabus and retain
   the risk names from Section 5.3.
2. Recheck the production migration history, account-lockout SQL, Edge
   Functions, Auth settings, signing/encryption keys, and provider secrets.
   The migration/function record above is owner-provided and was not freshly
   queried for this documentation update.
3. Resolve or formally accept the `cryptography==44.0.3` advisories recorded in
   [`security-scan-findings.md`](./security-scan-findings.md), and ensure direct
   runtime dependencies are pinned in the appropriate requirements file.
4. Decide how to handle the missing local `seed.sql` reference.
5. Review the direct desktop Gemini key/data flow before distributing a
   packaged application.
