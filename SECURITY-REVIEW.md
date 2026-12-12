# Security Review Summary

## Scope and status

This review covers the repository findings addressed during the current
security-hardening work. The fixes are present in the working tree, but have
not been deployed to the testing or production Supabase project. This is not
a hosted penetration-test report, and PT01-PT10 are not all verified.

## Findings

| # | Severity | File | Lines | Finding | Remediation status |
|---|----------|------|-------|---------|--------------------|
| 1 | HIGH | `supabase/migrations/20261229000000_allow_scoped_auditor_approval.sql` | 237-241 | Auditor approval could also assign the legacy Farmer role through profile-to-role synchronization. | Fixed locally with a transaction-scoped approval guard; hosted migration/retest pending. |
| 2 | HIGH | `supabase/migrations/20261230000000_secure_client_scoped_login_lockout.sql` | 249-260 | Public lockout RPC access exposed or allowed unauthenticated manipulation of lockout state. | Fixed locally: sensitive RPCs are service-role-only and status is handled by the Edge Function; hosted deployment/retest pending. |
| 3 | MEDIUM | `production_login_core_restore.sql` | 1-7 | Legacy manual SQL scripts contained a hard-coded production project target, creating a risk of applying changes to the wrong environment. | Fixed locally: the manual scripts fail closed and direct operators to migrations; no hosted SQL was run for this fix. |

## Verification

The following focused checks passed:

- `python -m pytest -q tests\test_rbac_migration_contract.py tests\test_retired_sql_scripts.py tests\test_login_lockout_contract.py tests\test_main_login_failure_messages.py` — 63 passed.
- `ruff check tests\test_rbac_migration_contract.py tests\test_retired_sql_scripts.py tests\test_main_login_failure_messages.py` — passed.
- `git diff --check` — passed.

A previous full-suite run reported 39 failures, 1,125 passed, and 3 skipped.
The full suite has not been rerun after these changes. Focused tests are local
or mocked and do not establish hosted Supabase behavior.

## Remaining release checks

1. Apply the pending migrations and deploy the `login-lockout` Edge Function
   only to the isolated testing project, after confirming the project ref and
   required `LOGIN_LOCKOUT_HMAC_SECRET` are set.
2. Retest the lockout behavior and the Auditor role/permission boundary in the
   hosted testing project.
3. Complete and record the remaining authorized PT01-PT10 cases. Do not claim
   a penetration test or production verification based on local tests.
