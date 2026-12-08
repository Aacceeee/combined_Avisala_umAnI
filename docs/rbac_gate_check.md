# RBAC Gate Check — G1–G8

## Scope and evidence standard

This report covers G1–G8. G1–G4 are the previously implemented baseline;
G5–G8 are implemented locally in source and a prepared migration. No migration
or Edge Function has been deployed.

The migration described below is prepared locally and has **not** been applied
to the original or staging Supabase project. Because the hosted schema, policies,
Auth configuration, and stored Auth users could not be inspected, a gate is not
marked PASS based only on application code or a proposed migration.

## Gate status

| Gate | Status | Evidence and remaining limitations |
|---|---|---|
| G1 — Password storage | **PARTIAL** | `src/main.py` uses shared Supabase Auth sign-in and signup APIs; preview identities do not store passwords or implement local verification. Local config and `src/validation.py` require at least 12 characters, lowercase/uppercase letters, digits, a supported symbol, and no more than 72 UTF-8 bytes. Supabase Auth handles password hashing. Leaked/common-password blocking uses Supabase's HaveIBeenPwned protection, which is available on Pro and above; this project is on Free, and no supported local-config property enables it. No plaintext-password lookup or local substitute is used. |
| G2 — Login handling | **PARTIAL** | `src/authentication.py` uses the exact generic message for nonexistent emails, incorrect passwords, unconfirmed emails, and inactive accounts; the shared login also uses it for inactive Buyer profiles. `supabase/config.jsonc` configures Auth throttling at 30 sign-in/sign-up requests per IP per 5-minute interval. Per-account lockout is not implemented: Free-plan managed Auth provides no trusted failed-password hook, and the client-reported failure-audit RPC cannot enforce it. |
| G3 — Session or token | **PARTIAL** | `supabase/config.jsonc` sets a 3,600-second JWT expiry and refresh-token rotation. Logout calls Supabase Auth with local-session removal and reports a remote revocation failure to the user. The proposed migration adds active-account checks to the current account-status RPC, RLS policies, and mutation triggers. It is not deployed; the definitions and active-account handling of existing hosted security-definer RPCs were not available for review. |
| G4 — Roles and permissions as data | **PARTIAL** | `supabase/migrations/20261210000000_add_rbac_g1_g4.sql` defines `roles`, `permissions`, `user_roles`, `role_permissions`, permission helpers, an Auditor read endpoint, audit logging, and RLS/trigger enforcement. `auth.users` remains the identity source; there is no duplicate authentication or public `users` table. Static migration-contract tests verify four role records, at least 12 permissions, and Auditor read-only assignments. The database objects and behavior are not verified in a running database because the migration was not applied. |
| G5 — Server-side enforcement | **PARTIAL** | `supabase/migrations/20261211000000_implement_rbac_g5_g7.sql` makes `has_permission()` active-account-aware and guards the five existing RPCs without changing their signatures, result shapes, or accepted offer-review statuses. Sensitive Admin permissions additionally require a signed password-authentication AMR timestamp no older than five minutes. Edge Functions verify the same signed claim before service-role operations. The migration and Edge Functions remain undeployed; direct database authorization was not exercised. |
| G6 — Admin safeguards | **PARTIAL** | The successor migration adds permission-checked account listing, invitation finalization, role assignment/revocation, and activation/deactivation RPCs. Self-target role changes are denied; Admin changes serialize on the Admin role row and protect the last active Admin. A live Admin user-management screen and Edge Function use caller-scoped RPCs, while Auth invitations use service role only after the permission check. Runtime/database behavior remains unverified. |
| G7 — Audit trail | **PARTIAL** | The migration adds redacted `audit_events`, audit triggers, login success/failure RPCs, permission-denial recording, and Auditor access to authentication/authorization events. Edge service-role writes explicitly record the verified caller. Failed-login identifiers are client-reported; arbitrary direct RPC failures cannot persist an audit row in the same transaction that raises. Database behavior and deployment remain unverified. |
| G8 — Automated tests | **PARTIAL** | Static role-permission matrix and direct-RPC contract tests cover every seeded role/permission pair, guard clauses, Edge permission gates, self-escalation, last-Admin safeguards, and recent-auth requirements. Deno unit tests cover AMR timestamp acceptance, expiry, denial, and audit recording; Python tests cover reauthentication success/failure and Admin UI gating. These are source-contract and mocked/UI tests, not live database authorization tests. Supabase CLI and `psql` are unavailable locally. |

## S2 remaining requirements

| Requirement | Local status | Evidence and limitation |
|---|---|---|
| Minimum length, character categories, bcrypt input limit, Supabase hashing, and generic login failures | **IMPLEMENTED AND TESTED LOCALLY** | Shared validation enforces 12 characters, configured lower/upper/digit/symbol categories, and the 72-byte UTF-8 limit. Supabase Auth remains responsible for hashing and verification. Existing tests cover the four generic login rejection cases, including inactive Buyer profile handling. |
| Common or compromised password rejection | **BLOCKED BY PLAN** | Supabase's supported HaveIBeenPwned password protection is a hosted Auth feature on Pro and above. It is unavailable on the project's Free plan and is not a supported `supabase/config.jsonc` property. The app does not send plaintext passwords to a third party or claim that a local common-password list is comprehensive. The practical alternatives are password-manager guidance and enabling the Supabase feature only after an approved plan change. |
| Five consecutive failures and 15-minute per-account lockout | **BLOCKED BY AUTH ARCHITECTURE/PLAN** | Managed Auth exposes no trusted per-password-failure event to this Free-plan project. `record_login_failure(target_identifier)` accepts client-reported events and is not authoritative; using it for a counter would allow spoofing. An app-side counter would be restartable and direct Auth requests would bypass it. Keep Supabase's IP-based rate limit as the safe available control; do not describe it as per-account lockout. |
| Re-authentication for sensitive Admin actions | **IMPLEMENTED LOCALLY; DEPLOYMENT NOT VERIFIED** | The Admin UI asks for the current password before sensitive writes. Reauthentication uses Supabase Auth and verifies the user remains the same account. The prepared migration and Edge Functions validate the signed JWT password-authentication `amr.timestamp` within five minutes; stale/missing claims fail closed. Covered actions: user invitation, activation/deactivation, role assignment/revocation, buyer record/email updates, buyer activation, verification/rejection, offer review, and geocoding retry. This is not active in Supabase until the migration and functions are deployed. |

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
  `The email or password is incorrect.` Supabase Auth's configured IP rate
  limit remains additional protection; no per-process or client-reported
  counter is treated as an account lockout.
- The Admin UI requests the current password before each sensitive Admin
  mutation. The password is transient input only; the prepared database and
  Edge Function checks enforce recent password authentication from the signed
  JWT, not from a client-supplied boolean, timestamp, or role. The check is
  limited to five minutes and is not deployed.
- Buyer deactivation is checked on login. The proposed migration also adds
  `profiles.is_active`, checks buyer activation, and blocks inactive users at
  the database layer for the covered application tables.
- Logout removes the local session first using Supabase Auth's `scope="local"`
  sign-out behavior; an error during server revocation is logged and shown on
  the login screen.
- Environment-backed Supabase credentials remain in `src/supabase_client.py`;
  no secrets or dependencies were added.

## Permission matrix

The G1–G4 migration seeds 24 permission records and the successor adds 10.
`auth.users` supplies identity;
`profiles.role` is synchronized to `user_roles` for existing and newly created
profiles. The permission helper functions are used by the Auditor RPC, RLS
policies, and mutation triggers.

| Role | Granted permissions |
|---|---|
| Farmer | `farmer.profile.create_own`, `farmer.profile.read_own`, `farmer.profile.update_own`, `farmer.comparison.create_own`, `farmer.comparison.read_own`, `farmer.comparison.delete_own`, `marketplace.buyer.read`, `marketplace.offer.read`, `account.profile.read_own` |
| Buyer | `buyer.profile.create_own`, `buyer.profile.read_own`, `buyer.profile.update_own`, `buyer.offer.read_own`, `buyer.offer.submit_own`, `buyer.offer.update_own`, `account.profile.read_own` |
| Admin | The six existing buyer/offer permissions plus `account.profile.read_own`, `admin.user_profiles.read`, `admin.farmer_records.read`, `admin.comparisons.read`, `admin.users.read`, `admin.users.create`, `admin.users.set_active`, `admin.roles.assign`, and `admin.roles.revoke` |
| Auditor | `audit.farmer_records.read`, `audit.buyer_records.read`, `audit.buyer_offers.read`, `audit.comparisons.read`, `audit.logs.read`, `account.profile.read_own` |

Together the migrations seed 34 permissions. Auditor receives no write, approval, rejection, activation, deactivation, role
assignment/revocation, or settings permissions. `user_roles` and
`role_permissions` are not directly writable by `anon` or `authenticated`.
Auditor's application route in `src/auditor_portal/dashboard.py` contains read
navigation only and calls a permission-checked RPC. The RPC exposes selected
record fields and audit logs; it does not offer a mutation operation.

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
  action without changing existing buyer/offer navigation.
- `tests/test_supabase_buyer_repository.py` verifies user-access listing still
  uses the checked management Edge Function.
- `tests/test_buyer_geocoding_workflow.py` verifies the Admin geocoding
  function uses the central RBAC permission gate.

Validation results:

- Targeted RBAC, authentication, Auditor, Admin repository, and Admin UI suite
  — included in the full test run below.
- `.venv\Scripts\python.exe -m pytest -q` — **886 passed, 2 skipped**.
- `.venv\Scripts\ruff.exe check` on changed Python files — **passed**.
- `.venv\Scripts\python.exe -m compileall -q src tests` — **passed**.
- `git diff --check` — **passed**.
- `deno check --cached-only --config supabase\functions\geocode-buyer-address\deno.json supabase\functions\_shared\rbac.ts supabase\functions\admin-user-management\index.ts supabase\functions\audit-permission-denial\index.ts supabase\functions\admin-update-buyer\index.ts supabase\functions\admin-retry-buyer-geocoding\index.ts supabase\functions\geocode-buyer-address\index.ts supabase\functions\geocode-farmer-location\index.ts`
  — **passed**. No dependencies were installed.

The Supabase migration was not executed or linted against a database: the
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
4. Static/mocked tests cannot prove live RPC/RLS behavior, email rollback,
   last-Admin race protection, or direct service-role denial.
5. Applying the migrations, deploying Edge Functions, and running database
   integration/regression tests require your later approval. No dependency was
   installed, no environment or Supabase project setting was changed, and no
   commit or push was made.
