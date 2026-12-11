# RBAC Gate Check — G1–G8

## Scope and evidence standard

This report covers G1–G8, including the S4/S5 resource-permission and
protected-resource work. The user reported manually applying the G1/G5/G3
login batch and Buyer permission hotfix to the original production project;
that hosted state was not independently inspected. S4/S5 have not been
applied; S6/S7 and Edge Function deployments remain unverified.

Other successor migrations described below are prepared locally and have not
been confirmed as applied to the original or staging Supabase project. Because
the hosted schema, policies, Auth configuration, and stored Auth users could
not be inspected, a gate is not marked PASS based only on application code or
a proposed migration.

## Gate status

| Gate | Status | Evidence and remaining limitations |
|---|---|---|
| G1 — Password storage | **PARTIAL** | `src/main.py` uses shared Supabase Auth sign-in and signup APIs; preview identities do not store passwords or implement local verification. Local config and `src/validation.py` require at least 12 characters, lowercase/uppercase letters, digits, a supported symbol, and no more than 72 UTF-8 bytes. Supabase Auth handles password hashing. Leaked/common-password blocking uses Supabase's HaveIBeenPwned protection, which is available on Pro and above; this project is on Free, and no supported local-config property enables it. No plaintext-password lookup or local substitute is used. |
| G2 — Login handling | **PARTIAL** | `src/authentication.py` uses the exact generic message for nonexistent emails, incorrect passwords, unconfirmed emails, and inactive accounts; it also checks the prepared account-lockout RPCs. `production_account_login_lockout.sql` adds the five-failure/15-minute lock and database access-status gate. `supabase/config.jsonc` configures Auth throttling at 30 sign-in/sign-up requests per IP per 5-minute interval. The lockout SQL deployment is not confirmed; client-reported failure events can be spoofed, and direct Auth requests do not necessarily update the custom counter. |
| G3 — Session or token | **PARTIAL** | `supabase/config.jsonc` sets a one-hour signed Supabase JWT expiry and refresh-token rotation; the JWT user identity is the Supabase `sub` claim. Logout first calls the no-argument `revoke_current_auth_session()` RPC, which stores the user/session IDs and JWT expiry taken from signed claims, then calls Supabase Auth local sign-out to clear local state and revoke the refresh session. The migration now requires the G1 and G5 login/audit dependencies before applying. It makes `has_active_account()` deny a revoked session and use the database-backed current account status; `has_permission()` continues to read current roles/permissions from tables. Supabase cannot revoke an already-issued access JWT at the Auth layer, so immediate replay denial depends on this migration being applied and the database policies/RPCs being in force. The user reported applying the G3 login batch, but this was not tested against a live database; hosted behavior is therefore unverified. |
| G4 — Roles and permissions as data | **PARTIAL** | `supabase/migrations/20261210000000_add_rbac_g1_g4.sql` defines `roles`, `permissions`, `user_roles`, `role_permissions`, permission helpers, an Auditor read endpoint, audit logging, and RLS/trigger enforcement. The backfill now aborts rather than silently skipping profiles without an Auth account or recognized role. `auth.users` remains the identity source; there is no duplicate authentication or public `users` table. Static migration-contract tests verify four role records, at least 12 permissions, and Auditor read-only assignments. The database objects and behavior have not been independently verified in a running database; hosted deployment status is unconfirmed. |
| G5 — Server-side enforcement | **PARTIAL** | `supabase/migrations/20261211000000_implement_rbac_g5_g7.sql` makes `has_permission()` active-account-aware and guards the five existing RPCs without changing their signatures, result shapes, or accepted offer-review statuses. Admin policies are safe to recreate, and SECURITY DEFINER RPC execution is explicitly restricted to intended roles. Sensitive Admin permissions additionally require a signed password-authentication AMR timestamp no older than five minutes. Edge Functions verify the same signed claim before service-role operations. The user reported applying the G5 login batch, but Edge Function deployment and live database authorization were not independently verified. |
| G6 — Admin safeguards | **PARTIAL** | The successor migration adds permission-checked account listing, invitation finalization, role assignment/revocation, activation/deactivation, and a dedicated password-reset permission. Admin password-reset requests use Supabase Auth and redirect to a loopback callback on the user's Windows device; the callback verifies the recovery session and applies a validated password through Supabase Auth. Self-target role changes are denied; Admin changes serialize on the Admin role row and protect the last active Admin. Runtime/database enforcement, Edge Function deployment, and hosted Auth redirect allowlisting remain unverified. |
| G7 — Audit trail | **PARTIAL** | The migration adds redacted `audit_events`, audit triggers, login success/failure RPCs, permission-denial recording, and Auditor access to authentication/authorization events. Edge service-role writes explicitly record the verified caller. Failed-login identifiers are client-reported; arbitrary direct RPC failures cannot persist an audit row in the same transaction that raises. Database behavior and deployment remain unverified. |
| G8 — Automated tests | **PARTIAL** | Static role-permission matrix and direct-RPC contract tests cover every seeded role/permission pair, guard clauses, Edge permission gates, self-escalation, last-Admin safeguards, and recent-auth requirements. Deno unit tests cover AMR timestamp acceptance, expiry, denial, and audit recording; Python tests cover reauthentication success/failure and Admin UI gating. These are source-contract and mocked/UI tests, not live database authorization tests. Supabase CLI and `psql` are unavailable locally. |
| S4 — Role/resource permissions | **PARTIAL** | The local `20261215000000_implement_s4_s5_resource_crud.sql` migration requires G1, G5, and G3 dependencies, converts stored permission keys to `resource:action`, retains compatibility for existing dotted callers, and adds grants for comparison updates, Buyer-profile deactivation, and Buyer-offer creation, version updates, and archival. Direct offer RPC execution is restricted to intended roles. The original four-role matrix and active-account/current-database checks are preserved. The migration is unapplied, so hosted permissions remain unverified. |
| S5 — Protected-resource CRUD | **PARTIAL** | Local service checks and database RPC/RLS/trigger enforcement cover Farmer comparisons, Buyer profiles, and Buyer offers. Comparison deletion is physical, owner-only, and preserves result-row cascade; Buyer-profile deletion deactivates the profile; Buyer-offer deletion archives the current offer. The local S4/S5 `admin_review_offer` RPC prevents an offer owner from reviewing that offer, and Auditor writes remain blocked. The owner-review guard is covered by a migration-contract test; S4/S5 is not applied to production, so hosted separation-of-duties enforcement is unverified. |
| S6 — Tamper-evident audit | **PARTIAL** | A prepared PostgreSQL migration adds centralized HMAC chain fields, HMAC-SHA256 append support, trigger integration, sequence checking, and read-only Auditor access. A standalone verifier and tests cover valid/modified/deleted/reordered/invalid-HMAC chains. Vault signing secret provisioning and live database verification remain required. |
| S7 — Data protection | **PARTIAL** | The project has Fernet helpers, a standalone Python encryption service, buyer-contact ciphertext RPCs, comparison snapshot redaction, masking helpers, and a migration utility. Hosted migration status and Python-service deployment are unverified. Fernet key provisioning and live workflow verification remain required. |

## S2 remaining requirements

| Requirement | Local status | Evidence and limitation |
|---|---|---|
| Minimum length, character categories, bcrypt input limit, Supabase hashing, and generic login failures | **IMPLEMENTED AND TESTED LOCALLY** | Shared validation enforces 12 characters, configured lower/upper/digit/symbol categories, and the 72-byte UTF-8 limit. Supabase Auth remains responsible for hashing and verification. Existing tests cover the four generic login rejection cases, including inactive Buyer profile handling. |
| Common or compromised password rejection | **BLOCKED BY PLAN** | Supabase's supported HaveIBeenPwned password protection is a hosted Auth feature on Pro and above. It is unavailable on the project's Free plan and is not a supported `supabase/config.jsonc` property. The app does not send plaintext passwords to a third party or claim that a local common-password list is comprehensive. The practical alternatives are password-manager guidance and enabling the Supabase feature only after an approved plan change. |
| Five consecutive failures and 15-minute per-account lockout | **IMPLEMENTED LOCALLY; HOSTED STATE UNVERIFIED** | `src/authentication.py` checks `login_lock_status`, reports failed attempts through `record_login_failure_and_lock`, and clears the count after successful authentication. `production_account_login_lockout.sql` stores the counter and makes `current_user_access_status()` deny locked accounts. The hosted SQL deployment is not confirmed. Attempts are still client-reported: direct Supabase Auth requests may not increment this counter, and a caller who knows an email can deliberately trigger a temporary lock. Keep the Supabase IP rate limit as an additional control. |
| Re-authentication for sensitive Admin actions | **IMPLEMENTED LOCALLY; DEPLOYMENT NOT VERIFIED** | The Admin UI asks for the current password before sensitive writes. Reauthentication uses Supabase Auth and verifies the user remains the same account. The prepared migration and Edge Functions validate the signed JWT password-authentication `amr.timestamp` within five minutes; stale/missing claims fail closed. Covered actions: user invitation, password-reset request, activation/deactivation, role assignment/revocation, buyer record/email updates, buyer activation, verification/rejection, offer review, and geocoding retry. This is not active in Supabase until the migration and functions are deployed. |
| Optional authenticator-app MFA (TOTP) | **NOT ENABLED; OPTIONAL** | Local `supabase/config.jsonc` sets TOTP enrollment and verification to `false`; no client enrollment/challenge/verify flow was found. The screenshot describes this as optional, so the existing sign-in flow does not require a second factor. Hosted MFA settings have not been independently checked. |

## Authentication and account protections

- Farmer, Buyer, Admin, and Auditor sign in through the shared Supabase Auth
  flow in `src/main.py`; the separate Buyer and Admin preview screens cannot
  authenticate or navigate to their dashboards after a sign-in attempt.
- Sample preview dashboards remain available as previews, but
  `src/farmer_portal/account_preview.py` has no password field, password hash,
  or local verifier.
- Supabase Auth receives registration passwords directly. The application does
  not save those passwords in its preview models or source configuration.
- Shared local password validation matches the configured 12-character and
  lower/upper/digit/symbol requirements, and enforces bcrypt's 72-byte input
  limit by measuring UTF-8 encoded length. Supabase's documented
  HaveIBeenPwned protection must be enabled in the hosted Auth settings; this
  change does not alter hosted settings or reject leaked passwords locally.
- Nonexistent email, incorrect password, unconfirmed email, deactivated account,
  and inactive Buyer profile rejections all use
  `The email or password is incorrect.` The local client and
  `production_account_login_lockout.sql` implement a database-backed
  five-attempt/15-minute lock, but hosted deployment is not confirmed.
  Failures are client-reported, so direct Auth requests may not count and the
  public failure RPC can be abused to temporarily lock a known email.
  Supabase Auth's configured IP rate limit remains additional protection.
- The Admin UI requests the current password before each sensitive Admin
  mutation. The password is transient input only; the prepared database and
  Edge Function checks enforce recent password authentication from the signed
  JWT, not from a client-supplied boolean, timestamp, or role. The check is
  limited to five minutes; hosted deployment of the complete checks is not
  verified.
- The Admin user-management screen can ask Supabase Auth to email a password
  reset link through a separately permission-gated, recent-auth Edge action.
  The application does not retrieve or store a user's password. Flet desktop
  starts a loopback-only recovery callback at
  `http://127.0.0.1:8765/auth/recovery`; the callback page verifies the
  Supabase recovery session, requires confirmation of the authenticated
  account email, and updates the password with Supabase Auth. It stores the
  short-lived recovery session only in process memory and clears the browser
  URL fragment before sending tokens to the local callback. The same Windows
  device must have umAnI running when the email link is opened.
- Admin invitations use Supabase Auth `inviteUserByEmail` with the same
  password-setup callback redirect. The callback accepts Supabase `invite` links,
  verifies the resulting Auth session, and lets the invitee set their own
  password under the shared password rules before signing in through the normal
  login screen. The Edge Function reports that Supabase Auth accepted an
  invitation request; this does not prove that the email reached the recipient.
  Hosted SMTP configuration and the Supabase invitation template must be
  functional, and the template must link to Supabase's
  `{{ .ConfirmationURL }}`. The hosted Auth Redirect URLs must allow
  `http://127.0.0.1:8765/auth/recovery`. The local callback is only reachable
  on the invitee's device while umAnI is running.
- The local `admin-user-management` function exists at
  `supabase/functions/admin-user-management/`, matching the invocation slug.
  A hosted HTTP 404 therefore means the configured `SUPABASE_URL` project does
  not expose that function; check that it is deployed to the same project the
  app is configured to call. The app project's URL and the repository's local
  Supabase CLI link were found to refer to different project references, so a
  deployment to the CLI-linked project would not make the function available
  to the app. Hosted deployment state was not queried, and neither project
  reference was changed.
- The local Supabase config allowlists the exact callback URL. The existing
  `site_url` remains `http://127.0.0.1:3000`; reset calls explicitly supply
  the callback URL. The updated `admin-user-management` Edge Function must be
  deployed before hosted Admin user-management actions can use it. No hosted
  setting has been changed.
- Desktop recovery is covered by `tests/test_password_recovery.py` and
  `tests/test_main_login_failure_messages.py`, including token/session
  validation, expiry and replay protection, password policy enforcement,
  callback origin checks, request handling, and non-enumerating reset-request
  errors. The focused recovery/auth/RBAC run passed **41 tests**; the full
  Python suite passed **932 tests with 2 skipped**. Ruff, Python compilation,
  `git diff --check`, and the four shared Deno RBAC tests passed. A standalone
  `deno check` of `admin-user-management/index.ts` remains unavailable because
  the repository has no Deno import map/config for that function and the
  `@supabase` runtime imports are not declared dependencies; hosted email
  delivery, callback allowlisting, and the deployed Edge Function were not
  integration-tested.
- Buyer deactivation is checked on login. The proposed migration also adds
  `profiles.is_active`, checks buyer activation, and blocks inactive users at
  the database layer for the covered application tables.
- Logout removes the local session first using Supabase Auth's `scope="local"`
  sign-out behavior; an error during server revocation is logged and shown on
  the login screen.
- Environment-backed Supabase credentials remain in `src/supabase_client.py`;
  no secrets or dependencies were added.

## Complete role-permission matrix

`auth.users` supplies identity; `profiles.role` is synchronized to
`user_roles`. `role_permissions` grants the listed permission keys, and
`has_permission()` is used by RLS policies, RPCs, mutation triggers, and
protected Edge Function operations. "No" means the role is not granted that
permission; it does not imply that unauthenticated access is allowed.

This is the intended canonical matrix after S4/S5 normalizes legacy dotted
keys to `resource:action`. `(S4/S5)` marks permissions written or normalized by the
local S4/S5 migration; that migration has not been applied to production.
The test `test_g5_g8_role_permission_matrix_covers_every_role_and_permission`
covers the G1/G5 role grants, not hosted deployment.

| Permission | Farmer | Buyer | Admin | Auditor | Why it is granted |
|---|---:|---:|---:|---:|---|
| `account.profile:read_own` | Yes | Yes | Yes | Yes | Each user can read their own account profile; it does not grant access to another user's profile. |
| `admin.buyer_accounts:activate` | No | No | Yes | No | Admin activates or deactivates buyer accounts as part of account administration. |
| `admin.buyer_records:read` | No | No | Yes | No | Admin needs buyer business records to perform verification and support duties. |
| `admin.buyer_records:update` | No | No | Yes | No | Admin corrects or updates buyer business details when authorized. |
| `admin.buyer_verification:review` | No | No | Yes | No | Admin reviews buyer verification and decides whether to approve or reject it. |
| `admin.buyer_offers:read` | No | No | Yes | No | Admin needs submitted offers to carry out offer review. |
| `admin.buyer_offers:review` | No | No | Yes | No | Admin verifies offers or requests confirmation; the permission separates review from buyer submission. |
| `admin.comparisons:read` | No | No | Yes | No | Admin may inspect comparison records to support authorized administration. |
| `admin.farmer_records:read` | No | No | Yes | No | Admin may inspect farmer records to support authorized administration. |
| `admin.roles:assign` | No | No | Yes | No | Admin assigns an approved role during account administration. |
| `admin.roles:revoke` | No | No | Yes | No | Admin removes a role when account access must change. |
| `admin.user_profiles:read` | No | No | Yes | No | Admin needs account-profile details for user-management tasks. |
| `admin.users:create` | No | No | Yes | No | Admin invites a user and assigns an initial role. |
| `admin.users:read` | No | No | Yes | No | Admin reviews account access records to manage users. |
| `admin.users:reset_password` | No | No | Yes | No | Admin can request a password-reset email without viewing or choosing the user's password. |
| `admin.users:set_active` | No | No | Yes | No | Admin disables or reactivates an account when operationally required. |
| `audit.buyer_offers:read` | No | No | No | Yes | Auditor reviews buyer offers and their statuses without changing them. |
| `audit.buyer_records:read` | No | No | No | Yes | Auditor reviews authorized buyer records for audit work. |
| `audit.comparisons:read` | No | No | No | Yes | Auditor reviews comparison records and their results. |
| `audit.farmer_records:read` | No | No | No | Yes | Auditor reviews authorized farmer records for audit work. |
| `audit.logs:read` | No | No | No | Yes | Auditor inspects security and audit logs; this is read-only. |
| `buyer.offer:create_own` (S4/S5) | No | Yes | No | No | Buyer creates the first offer for their own buyer account. |
| `buyer.offer:delete_own` (S4/S5) | No | Yes | No | No | Buyer archives their own current offer; history is retained. |
| `buyer.offer:read_own` | No | Yes | No | No | Buyer views only offers owned by their account. |
| `buyer.offer:submit_own` | No | Yes | No | No | Buyer submits an offer under their own account for review. |
| `buyer.offer:update_own` (S4/S5) | No | Yes | No | No | Buyer submits a new version of their own offer. |
| `buyer.profile:create_own` | No | Yes | No | No | Buyer creates their own profile during registration. |
| `buyer.profile:delete_own` (S4/S5) | No | Yes | No | No | Buyer deactivates their own profile without physically deleting the record. |
| `buyer.profile:read_own` | No | Yes | No | No | Buyer views their own profile. |
| `buyer.profile:update_own` | No | Yes | No | No | Buyer updates their own profile details. |
| `farmer.comparison:create_own` | Yes | No | No | No | Farmer creates a comparison associated with their own account. |
| `farmer.comparison:delete_own` | Yes | No | No | No | Farmer removes a comparison owned by their account. |
| `farmer.comparison:read_own` | Yes | No | No | No | Farmer views comparisons owned by their account. |
| `farmer.comparison:update_own` (S4/S5) | Yes | No | No | No | Farmer updates details of a comparison owned by their account. |
| `farmer.profile:create_own` | Yes | No | No | No | Farmer creates their own profile during registration. |
| `farmer.profile:read_own` | Yes | No | No | No | Farmer views their own profile. |
| `farmer.profile:update_own` | Yes | No | No | No | Farmer updates their own profile and location. |
| `marketplace.buyer:read` | Yes | No | No | No | Farmer reads eligible, verified buyer records to compare offers. |
| `marketplace.offer:read` | Yes | No | No | No | Farmer reads eligible, verified buyer offers for comparison. |

There are 35 permission keys in the G1/G5 source matrix. S4/S5 adds four
distinct permissions and canonicalizes the existing Buyer offer update
permission, for 39 distinct keys in the intended post-S4/S5 matrix. Auditor
has read-only permissions. `user_roles` and `role_permissions` are not
directly writable by `anon` or `authenticated`. Auditor's application route in
`src/auditor_portal/dashboard.py` contains read navigation only and calls a
permission-checked RPC that exposes selected fields without a mutation
operation.

## Database objects prepared

`supabase/migrations/20261210000000_add_rbac_g1_g4.sql`:

- Creates the four normalized RBAC tables and seeds Farmer, Buyer, Admin, and
  Auditor plus 24 operation-derived permissions.
- Reuses `auth.users` and `public.profiles`; it does not create a second user or
  password table.
- Adds a boolean `profiles.is_active` when absent and exposes
  `current_user_access_status()`, `has_role()`, `has_permission()`, and
  `has_active_account()`.
- Adds restrictive inactive-account and Auditor no-write policies, plus
  mutation triggers that check role permissions for the covered profile,
  buyer-offer, and comparison operations.
- Creates `audit_logs` with write triggers on farmer profiles, buyer profiles,
  buyer offers, comparisons, and comparison results. Historical changes are
  not backfilled.
- Stops with an explicit error if required application tables/columns are
  absent or if RLS is not already enabled on the existing application tables.
  Existing RLS policies and hosted security-definer RPCs still need review
  before anyone applies this migration.

`supabase/migrations/20261211000000_implement_rbac_g5_g7.sql`:

- Extends `has_permission()` to deny unauthenticated, inactive, unknown, and
  unassigned permission checks.
- Adds the required Admin read permissions for existing Farmer/profile and
  comparison data, and preserves Farmer-owned comparison deletion.
- Adds the permission guard to the five supplied live RPCs without changing
  their signatures or return contracts. `admin_review_offer` continues to
  accept only `Verified` and `Needs Confirmation`; the existing client-side
  `Rejected` mismatch is unchanged.
- Adds caller-authorized account listing, invitation finalization, role
  assignment/revocation, and activation/deactivation RPCs. The last active
  Admin is protected by a role-row lock and active-admin count; users cannot
  change their own roles.
- Leaves the live `handle_new_user()` trigger and its Farmer/Buyer-only signup
  restriction unchanged. Admin/Auditor invitations use Farmer as the allowed
  temporary signup role, then the authorized RPC assigns the requested role.
- Adds a redacted `audit_events` table, protected data/role triggers, login
  audit RPCs, permission-denial recording, and Auditor access to authentication
  and authorization events.
- Does not add broad authenticated table grants or expose audit-table writes
  to application clients.

`supabase/migrations/20261215000000_implement_s4_s5_resource_crud.sql`:

- Migrates each stored dotted key to `resource:action` and transfers its role
  grants atomically, while the central database permission helper continues to
  normalize legacy dotted callers.
- Adds the missing Farmer comparison update, Buyer-profile self-deactivation,
  and Buyer-offer create/update/archive permission grants.
- Adds owner-scoped comparison update/delete, Buyer profile deactivation, and
  Buyer offer archival RPCs; comparison deletes retain the database cascade.
- Enforces the Buyer offer archive state, hides archived offers from
  marketplace reads, preserves Auditor write denial, and blocks an Admin from
  reviewing an offer they own.
- Revises offer submission to create versioned rows under the proper
  create/update permission. The migration is local only and must be reviewed
  and applied before these database protections are active.

Edge and application changes:

- `supabase/functions/_shared/rbac.ts` centralizes Edge permission checks and
  actor-attributed audit writes.
- The existing Admin and Farmer/Buyer geocoding Edge Functions check caller
  permissions before service-role operations.
- `admin-user-management` adds Admin-only listing, invitations, role changes,
  and activation controls. The new user-management screen is linked only from
  the live Admin dashboard.
- Shared authentication records login events without sending passwords or
  tokens to the audit functions. Admin, Buyer, and Auditor RPC clients report
  permission-denial events after receiving a database denial.
- Admin buyer/offer load failures render an explicit unavailable state rather
  than presenting a failed query as an empty result.

No migration has been applied. No dependency was added, removed, or changed.

## Source and test evidence

Relevant source:

- `src/authentication.py`
- `src/main.py`
- `src/supabase_client.py`
- `src/farmer_portal/account_preview.py`
- `src/buyer_portal/login.py`
- `src/admin_portal/login.py`
- `src/auditor_portal/dashboard.py`
- `src/auditor_portal/repository.py`
- `supabase/config.jsonc`
- `supabase/migrations/20261210000000_add_rbac_g1_g4.sql`
- `supabase/migrations/20261211000000_implement_rbac_g5_g7.sql`
- `supabase/functions/_shared/rbac.ts`
- `supabase/functions/admin-user-management/index.ts`
- `supabase/functions/audit-permission-denial/index.ts`
- `supabase/functions/admin-update-buyer/index.ts`
- `supabase/functions/admin-retry-buyer-geocoding/index.ts`
- `supabase/functions/geocode-buyer-address/index.ts`
- `supabase/functions/geocode-farmer-location/index.ts`
- `src/audit_logging.py`
- `src/admin_portal/user_management.py`
- `src/farmer_portal/comparison_records.py`
- `src/farmer_portal/comparison_history.py`
- `src/farmer_portal/buyer_repository.py`
- `src/buyer_portal/resource_service.py`
- `src/buyer_portal/login.py`

Tests added or updated:

- `tests/test_authentication.py` covers same-message invalid credentials,
  successful role resolution, inactive-account rejection, local logout,
  absence of local preview credentials, and local Auth policy configuration.
- `tests/test_auditor_repository.py` covers the Auditor RPC dataset allowlist
  and invalid response handling.
- `tests/test_rbac_migration_contract.py` checks the permission matrix,
  direct-RPC guards, Admin safeguards, signup preservation, audit redaction,
  and Edge permission gates. These are static contract tests, not live database
  tests.
- `tests/test_admin_buyer_live_mode.py` no longer creates a preview password
  hash and verifies that the live dashboard exposes the new user-management
  action, including password-reset targeting and the missing-email disabled
  state, without changing existing buyer/offer navigation.
- `tests/test_supabase_buyer_repository.py` verifies user-access listing still
  uses the checked management Edge Function and password-reset requests use
  that same endpoint.
- `tests/test_buyer_geocoding_workflow.py` verifies the Admin geocoding
  function uses the central RBAC permission gate.
- `tests/test_comparison_records.py` checks permission gating and owner-scoped
  comparison update/delete RPC calls.
- `tests/test_buyer_resource_service.py` checks Buyer profile/offer read,
  update, deactivation, archival, and fail-closed permission behavior.
- `tests/test_buyer_offer_submission.py` and
  `tests/test_farmer_buyer_repository.py` cover permission preflights on offer
  submission and Farmer marketplace reads.

Validation results:

- `python -m pytest tests\test_rbac_migration_contract.py -q`
  — **34 passed**. Includes static checks for profile backfill guards,
  G5 policy idempotency, RPC execution grants, and migration ordering.
- `python -m pytest -q` — **1000 passed, 3 skipped**.
- `pytest -q tests/test_rbac_migration_contract.py tests/test_comparison_records.py tests/test_buyer_resource_service.py tests/test_buyer_offer_submission.py tests/test_farmer_buyer_repository.py`
  — **91 passed**.
- Ruff on all changed Python source and test files — **passed**.
- `python -m compileall -q src tests` — **passed**.
- `git diff --check` — **passed**.
- `deno check --cached-only --config supabase\functions\geocode-buyer-address\deno.json supabase\functions\audit-permission-denial\index.ts`
  — **passed**.
- `deno check --cached-only --config supabase\functions\geocode-buyer-address\deno.json supabase\functions\_shared\rbac.ts supabase\functions\admin-user-management\index.ts supabase\functions\audit-permission-denial\index.ts supabase\functions\admin-update-buyer\index.ts supabase\functions\admin-retry-buyer-geocoding\index.ts supabase\functions\geocode-buyer-address\index.ts supabase\functions\geocode-farmer-location\index.ts`
  — **passed**. No dependencies were installed.
- `deno test --cached-only --config supabase\functions\geocode-buyer-address\deno.json supabase\functions\_shared\rbac_test.ts`
  — **4 passed**.

The S4/S5 migration was not executed or linted against a database: the
Supabase CLI and `psql` are not available in this environment, and applying it
to a Supabase project was explicitly prohibited.

## Remaining limitations and approval boundary

1. Hosted Auth password policy, rate limiting, and actual password storage
   behavior need verification against the intended Supabase project.
2. Permission-denial events can be persisted by the application/Edge audit
   path. A direct unauthorized SQL RPC raises an exception that rolls back
   writes in its transaction; logging that denial durably requires a separate
   logger or routing direct RPC calls through a server endpoint. Calls through
   the shipped Admin/Buyer/Auditor clients submit the denial to the dedicated
   Edge audit endpoint.
3. Failed-login identifiers are reported by the client and marked
   `client_reported`; they are not independently authenticated evidence of a
   credential attempt. No password, access token, refresh token, or credential
   is recorded.
4. The desktop callback requires the app to be running on the same Windows
   device when the recovery link is opened. Hosted Auth must allow the exact
   loopback redirect URL; this setting and real email delivery were not tested.
5. Static/mocked tests cannot prove live RPC/RLS behavior, email delivery,
   last-Admin race protection, or direct service-role denial.
6. Applying the migrations, deploying Edge Functions, and running database
   integration/regression tests require your later approval. No dependency was
   installed, no environment or Supabase project setting was changed, and no
   commit or push was made.
