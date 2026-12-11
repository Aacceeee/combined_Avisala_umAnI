# Security Requirements Traceability and Threat Model

## Scope and evidence

This document maps the supplied course Section 5.3 risk names to umAnI's
security requirements and records a source-derived data-flow diagram and
STRIDE analysis. Risk names are used instead of OWASP category numbers, as
required by Section 5.3. Confirm that these names match the exact OWASP Top 10
edition specified by the course syllabus.

The analysis is based on this repository's application code, local Supabase
configuration, and prepared SQL/Edge Function sources. It is not a penetration
test or proof of production settings. The user reported applying the G1/G5/G3
login batch and Buyer permission hotfix to the original Supabase project; that
hosted state has not been independently inspected. S4/S5, S6/S7, and the
account-lockout SQL deployment are not confirmed as applied.

CIA abbreviations: **C** = Confidentiality, **I** = Integrity, **A** =
Availability. A status of "local" means source or tests exist in this
repository; it does not mean the control is active in production.

## Security requirements traceability

| ID | Security requirement | CIA | OWASP risk by name | Control and source evidence | Status / gap |
|---|---|---|---|---|---|
| SR-01 | Enforce authorization on the server for every protected record and operation; deny by default and verify resource ownership. | C, I | Broken Access Control | G1/G5 permission checks, active-account checks, RLS, and protected RPCs; S4/S5 adds resource-action permissions and ownership rules. See [`G1`](../supabase/migrations/20261210000000_add_rbac_g1_g4.sql), [`G5`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql), and [`S4/S5`](../supabase/migrations/20261215000000_implement_s4_s5_resource_crud.sql). | Core deployment was reported by the user; S4/S5 and live RLS behavior are not confirmed. |
| SR-02 | Never store application passwords in plaintext; protect confidential fields with encryption and keep cryptographic keys out of source control. | C, I | Cryptographic Failures | Passwords are handled by Supabase Auth; local password checks are in [`validation.py`](../src/validation.py). Fernet helpers and contact-field migration sources are in [`data_protection.py`](../src/data_protection.py) and the S7 migration. Environment examples contain blank values in [`.env.example`](../.env.example). | Local code exists; hosted encryption/key provisioning is unverified. A Gemini key placed in a desktop app environment is extractable by that device's user and must not be treated as a server secret. |
| SR-03 | Pass untrusted values as query/RPC parameters and validate inputs; never build executable SQL by concatenating user input. | C, I, A | Injection | Supabase query-builder and RPC interfaces are used by application repositories; shared input validation is in [`validation.py`](../src/validation.py), and Edge Function request validation is in the function sources. | Source-level controls exist, but no dedicated live SQL-injection test was found. Review any future raw SQL or dynamic query construction separately. |
| SR-04 | Use non-enumerating login errors, a strong password policy, bounded sessions, and throttling; enforce lockout state at the database access boundary. | C, A | Identification and Authentication Failures | Shared login handling is in [`authentication.py`](../src/authentication.py); local Supabase settings include a 12-character password floor, refresh-token rotation, one-hour JWT expiry, and an IP-based sign-in limit. The prepared [`account lockout SQL`](../production_account_login_lockout.sql) adds a five-failure/15-minute lock and makes access status deny locked accounts. | Local implementation exists; hosted SQL deployment is not confirmed. Failure reports are client-reported, direct Auth API failures may not increment the custom account counter, and the public failure RPC can be abused to temporarily lock a known email. Supabase's IP limit remains a separate control. |
| SR-05 | Record security-relevant authentication, authorization, and data changes; redact sensitive values and protect audit integrity. | C, I | Security Logging and Monitoring Failures | G5 audit functions and the prepared S6 HMAC-chain migration; see [`S6 notes`](./s6_audit_migration_notes.md) and the S6 migration. | Source and tests exist. S6 deployment, key provisioning, alerting, and live tamper verification are not confirmed. |
| SR-06 | Pin application dependencies and regularly identify known vulnerable or outdated packages. | C, I, A | Vulnerable and Outdated Components | Direct Python dependencies are pinned in [`requirements.txt`](../requirements.txt); CI runs Ruff and pytest in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). | Partial: the CI workflow does not currently run `pip-audit`; transitive dependency vulnerability scanning is not evidenced. |
| SR-07 | Use secure defaults: no default administrator password, no committed secrets, and no exposed debug configuration in production. | C, I, A | Security Misconfiguration | [`.env.example`](../.env.example) contains blank secret values; no default administrator password was found in the repository. Local Auth/API settings are in [`config.jsonc`](../supabase/config.jsonc). | Partial/unverified: `config.jsonc` refers to `./seed.sql`, but no seed SQL file is present. Hosted debug settings, Auth allowlists, and production secrets require independent review. |

## Risk register

Scores are an initial qualitative assessment of the repository's current
design, not measured incident probabilities. Re-score them after production
configuration and deployment are verified. Likelihood and impact use a 1-5
scale; score = likelihood x impact. Bands: 1-4 Low, 5-9 Moderate, 10-16 High,
17-25 Critical.

| ID | Risk event | Likelihood | Impact | Score | Treatment and control evidenced in code | Status / residual risk |
|---|---|---:|---:|---:|---|---|
| R-01 | A farmer reads or changes another farmer's comparison. | 3 | 4 | 12 High | **Mitigate:** filter reads by the authenticated farmer and require owner-scoped permissions for writes. [`comparison_records.py`](../src/farmer_portal/comparison_records.py) scopes reads to the authenticated user; the [`S4/S5 migration`](../supabase/migrations/20261215000000_implement_s4_s5_resource_crud.sql) adds owner checks to update/delete RPCs. | Owner enforcement exists locally; S4/S5 has not been applied to production. |
| R-02 | An account gains or changes a role without authorization. | 2 | 5 | 10 High | **Mitigate:** restrict role changes to Admin permissions, deny self-target changes, and protect the last active Admin. These checks are in the [`G5-G7 migration`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql) and Admin management function sources. | Local controls exist; live database and Edge Function enforcement are unverified. |
| R-03 | A deactivated account continues to read or mutate protected records. | 2 | 4 | 8 Moderate | **Mitigate:** require active-account status in authorization helpers and database policies. The [`G1-G4`](../supabase/migrations/20261210000000_add_rbac_g1_g4.sql) and [`G5-G7`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql) migrations define these checks. | Core deployment was user-reported, but hosted policies and behavior have not been independently verified. |
| R-04 | Password guessing or password spraying compromises an account. | 3 | 5 | 15 High | **Mitigate:** use a generic login rejection, Supabase's configured IP rate limit, and the local five-failure/15-minute lockout flow in [`authentication.py`](../src/authentication.py), [`config.jsonc`](../supabase/config.jsonc), and [`production_account_login_lockout.sql`](../production_account_login_lockout.sql). | IP throttling is configured locally; hosted settings and lockout SQL deployment are unverified. Lockout failures are client-reported and can be spoofed. |
| R-05 | A stolen session is reused after logout or beyond its intended lifetime. | 2 | 4 | 8 Moderate | **Mitigate:** configure one-hour JWTs and refresh-token rotation, locally sign out, and record revoked sessions through the [`G3 session migration`](../supabase/migrations/20261212000000_implement_g3_session_management.sql). | Configuration is local and G3 application was user-reported; immediate denial of a stolen access token depends on the hosted database checks being active. |
| R-06 | Malformed user input alters a query or produces invalid comparison data. | 2 | 4 | 8 Moderate | **Mitigate:** use Supabase query-builder/RPC parameters and validate values before use. Relevant controls include [`validation.py`](../src/validation.py) and the input checks in [`comparison_records.py`](../src/farmer_portal/comparison_records.py). | Source-level controls exist; no live injection test is evidenced. |
| R-07 | A privileged Admin operation is invoked with a stale or insufficiently authorized session. | 2 | 5 | 10 High | **Mitigate:** require an Admin permission and recent signed password-authentication claims; the database checks are in the [`G5-G7 migration`](../supabase/migrations/20261211000000_implement_rbac_g5_g7.sql), with corresponding checks in Edge Function sources. | Recent-auth checks exist locally; Edge Function deployment and live enforcement are unverified. |
| R-08 | Security events are altered, deleted, or cannot be attributed during investigation. | 2 | 4 | 8 Moderate | **Mitigate:** record events with audit triggers and add an HMAC-linked audit chain in the [`S6 migration`](../supabase/migrations/20261216000000_s6_tamper_evident_audit.sql). | Audit code exists; S6 deployment, signing-key provisioning, and monitoring/alerting are unverified. |
| R-09 | Buyer contact information is disclosed to an unauthorized reader. | 3 | 4 | 12 High | **Mitigate:** restrict buyer-profile access by permission and encrypt selected contact fields using [`data_protection.py`](../src/data_protection.py) and the [`S7 migration`](../supabase/migrations/20261217000000_s7_buyer_contact_data_protection.sql). | Encryption and permission controls exist locally; migration and key provisioning in the hosted project are unverified. |
| R-10 | The desktop Gemini integration exposes its API key or sends more user context than intended. | 3 | 4 | 12 High | **Mitigate (partial):** read the key from an environment variable rather than hard-coding it; see [`gemini_service.py`](../src/farmer_portal/gemini_service.py). | The key remains accessible to the desktop user and prompt/context is sent directly to Google. A server-side proxy and data-minimization review are not implemented. |
| R-11 | A vulnerable or outdated dependency is used in a release. | 3 | 4 | 12 High | **Mitigate (partial):** pin direct Python dependencies in [`requirements.txt`](../requirements.txt) and run automated tests/Ruff in [CI](../.github/workflows/ci.yml). | CI has no `pip-audit` or equivalent vulnerability scan, so known vulnerable versions may not be detected. |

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
local S4/S5 `admin_review_offer` RPC additionally rejects review when the
authenticated reviewer owns the offer; its owner-exclusion predicate is
covered by `test_s5_resource_mutations_are_owned_and_non_destructive_where_required`
in `tests/test_rbac_migration_contract.py`. This is a local source control,
not a verified production control: S4/S5 has not been applied to production.
The earlier G5 review RPC records the reviewer but does not contain this
owner-exclusion rule.

### Authentication status

Supabase Auth handles password hashing; local validation enforces the password
length/category policy and generic login errors. The five-failure/15-minute
account lockout exists in local code and SQL, but deployment is unverified and
failure reports are client-reported. Optional authenticator-app MFA is not
enabled in local Supabase config (`enroll_enabled` and `verify_enabled` are
false), and no app MFA enrollment/verification flow was found. See the [S2
status and limitations](./rbac_gate_check.md#s2-remaining-requirements).

The model is present in migration and application source, but hosted
enforcement is not fully verified. G1/G5/G3 deployment was reported by the
user; S4/S5, S6/S7, and Edge Function deployment remain unverified. See the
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
| TB-2: Desktop app to Supabase Auth/Data API | **S:** stolen bearer tokens are replayed. **T:** IDs or RPC parameters are altered to target another record. **R:** unauthenticated callers can submit client-reported login-failure events. **I:** incorrect RLS or grants expose protected records. **D:** password guessing or public API abuse consumes resources or triggers account lockout. **E:** direct RPC invocation bypasses hidden UI controls. | Supabase Auth issues JWTs; database permissions/RLS and RPCs are intended to enforce authorization. Local config sets IP throttling. The custom account lock depends on its SQL patch being deployed; client-reported failure events can be spoofed, and direct Auth calls do not necessarily update its counter. |
| TB-3: Edge Functions and privileged credentials | **S:** forged or mismatched caller claims are accepted. **T:** a privileged function performs an unapproved mutation. **R:** actor identity is missing from audit events. **I:** a service credential is exposed. **D:** expensive function calls exhaust resources. **E:** a confused-deputy flaw lets a caller misuse service-role authority. | Shared Edge RBAC checks caller claims and permissions and records audit events; Admin-sensitive operations check recent password authentication. These are source-level controls; deployment and hosted secrets are unverified. |
| TB-4: Supabase/application to external providers | **S:** a leaked provider key is abused. **T:** an untrusted provider response influences application state. **R:** a provider request cannot be correlated to an audit event. **I:** addresses, coordinates, or user prompts/context are disclosed to the provider. **D:** provider outage or quota exhaustion interrupts the feature. **E:** crafted provider output influences a privileged operation. | Geoapify keys are read by Edge Functions from environment settings; geocoding requests validate payloads and use bounded timeouts. The desktop Gemini integration sends prompt/context directly to Google using a local environment key and uses bounded retries/timeouts; review data minimization, quotas, and whether a server-side proxy is required. |
| TB-5: Supabase to email/provider services | **S:** a phishing or substituted email link impersonates a recovery flow. **T:** email content or provider responses are modified. **R:** invitation/reset delivery is disputed. **I:** account identifiers or recovery links are disclosed. **D:** email delivery is delayed, unavailable, or abused. **E:** a recovery link is replayed to take over an account. | Recovery uses Supabase Auth, an exact loopback redirect, short-lived in-memory state, and session validation. Hosted SMTP/template configuration and redirect allowlisting have not been independently verified. |
| TB-6: Email/browser to loopback callback | **S:** a malicious page attempts to impersonate the recovery browser flow. **T:** callback payload, Host, or Origin is altered. **R:** a password change is denied or disputed. **I:** URL-fragment tokens are exposed through browser history or referrers. **D:** port 8765 is occupied or local callback requests are flooded. **E:** a stale/replayed token changes a password. | The callback binds to loopback, checks Host/Origin, limits request size, uses no-store/no-referrer/CSP headers, validates the Supabase session, and consumes short-lived in-memory state. The same-device requirement and hosted redirect configuration remain operational dependencies. |

## Follow-up verification

1. Confirm the exact OWASP Top 10 edition required by the syllabus and retain
   the risk names from Section 5.3.
2. Verify which local migrations, account-lockout SQL, Edge Functions, Auth
   settings, and provider secrets are actually deployed in the original
   production project before changing any deployment status in this document.
3. Add `pip-audit` (or the course-approved equivalent) to CI and decide how to
   handle the missing local `seed.sql` reference.
4. Review the direct desktop Gemini key/data flow before distributing a
   packaged application.
