# umAnI Threat Model and Risk Register

## Scope and method

This is a source-based threat model for the Flet desktop app, Supabase Auth,
Data API, Edge Functions, PostgreSQL, recovery callback, and external
providers. The related data-flow diagram and detailed STRIDE analysis are in
[`security-requirements-and-threat-model.md`](./security-requirements-and-threat-model.md).
This document is not a penetration test.

Threat actors include ordinary users attempting cross-account access,
compromised accounts or devices, malicious/buggy clients, misuse of privileged
functions, and external service compromise or outage. Ratings are qualitative
design estimates, not measured probabilities. Likelihood and impact use 1-5;
score is their product.

## Risk register

| ID | Risk | L | I | Score | Treatment/control | Repository verification evidence and gap |
|---|---|---:|---:|---:|---|---|
| R-01 | Farmer accesses another farmer's comparison. | 3 | 4 | 12 High | Mitigate with owner-scoped reads and write RPCs. | `tests/test_comparison_records.py` and S5 contract coverage exist. No hosted cross-account test is recorded. |
| R-02 | Unauthorized role assignment or escalation. | 2 | 5 | 10 High | Mitigate with Admin permission checks, no self-escalation, and last-Admin protection. | Static coverage in `tests/test_rbac_migration_contract.py`; no live role-change test recorded. |
| R-03 | Deactivated account retains protected access. | 2 | 4 | 8 Moderate | Mitigate with active-account checks in authorization boundaries. | `tests/test_authentication.py` and RBAC migration-contract coverage exist; hosted enforcement is not end-to-end tested. |
| R-04 | Password guessing or spraying compromises an account. | 3 | 5 | 15 High | Mitigate with generic failures, Supabase IP throttling, and a server-recorded five-failure/15-minute lockout scoped to normalized email and trusted client IP. | Focused client and Edge Function tests cover local behavior. Hosted migration/function deployment and forwarded-IP configuration are unverified; direct Auth API clients can bypass this shared app flow. |
| R-05 | Stolen session is reused after logout or expiry. | 2 | 4 | 8 Moderate | Mitigate with short JWT lifetime, refresh rotation, local logout, and database session checks. | Logout/recovery tests exist in `tests/test_authentication.py` and `tests/test_password_recovery.py`; no hosted replay test is recorded. |
| R-06 | Malformed input alters a query or comparison. | 2 | 4 | 8 Moderate | Mitigate with input validation and parameterized query/RPC APIs. | Local validation/repository tests exist. No dedicated live SQL-injection test is recorded. |
| R-07 | Stale or insufficiently authorized Admin session performs a privileged action. | 2 | 5 | 10 High | Mitigate with server-side permissions and recent signed password-authentication claims. | Static coverage in `tests/test_rbac_migration_contract.py`; no complete live Admin-operation test is recorded. |
| R-08 | Audit events are altered, deleted, or cannot be attributed. | 2 | 4 | 8 Moderate | Mitigate with redaction, audit triggers, and an HMAC-linked chain. | `tests/test_audit_chain_verifier.py` checks local tamper detection. Hosted key provisioning and live chain verification remain open. |
| R-09 | Buyer contact information is disclosed to an unauthorized reader. | 3 | 4 | 12 High | Mitigate with role checks, selected-field encryption, masking, and snapshot redaction. | Source and resource-service tests exist. Hosted key provisioning and full plaintext-copy cleanup are unverified. |
| R-10 | Desktop Gemini integration exposes its key or sends excess context. | 3 | 4 | 12 High | Partially mitigate with environment configuration and data minimization. A desktop-held key is accessible to its user. | No independent data-minimization review or server-side proxy verification is recorded. |
| R-11 | Vulnerable dependency is shipped. | 3 | 4 | 12 High | Mitigate with pinned dependencies and CI scans. | CI runs `pip-audit`; [`security-scan-findings.md`](./security-scan-findings.md) records unresolved `cryptography==44.0.3` advisories. |

## Risk ownership and review

The project team should assign an owner and target date for every open
mitigation. Re-score after production verification, after a material change to
authentication/data flows, or after an incident. Do not mark a risk closed
solely because source code or a mocked test exists.

## Current evidence limitation

The latest full local test run recorded 39 failures, 1,125 passes, and 3
skips. See [`test_and_pentest_report.md`](./test_and_pentest_report.md).
Therefore the test references above identify available test coverage; they
must not be read as a claim that the current full suite passed. No peer
penetration test has been evidenced.
