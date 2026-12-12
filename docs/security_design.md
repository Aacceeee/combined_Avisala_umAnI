# umAnI Security Design

## Purpose and scenario

umAnI is a Flet desktop application for a farmer-buyer marketplace. Farmers
review eligible buyer offers and compare them against harvest details. Buyers
maintain business profiles and offers. Admins manage accounts, verification,
and offer review. Auditors have read-only access to approved audit datasets.

The desktop client uses Supabase Auth and PostgreSQL APIs, with Edge Functions
for selected privileged operations and external integrations for email,
geocoding, and the Gemini assistant. This is a source-derived design; it does
not certify hosted configuration or runtime behavior.

**Course track declaration:** TBD by the project team using the exact track
name from the course instructions.

## Security requirements and traceability

| ID | Requirement | CIA | OWASP risk name | Main control/evidence |
|---|---|---|---|---|
| SR-01 | Enforce server-side authorization, deny by default, and verify resource ownership. | C, I | Broken Access Control | RBAC, RLS, permission-checked RPCs and owner checks; see [`rbac_gate_check.md`](./rbac_gate_check.md). |
| SR-02 | Protect credentials and confidential fields; keep cryptographic keys out of source control. | C, I | Cryptographic Failures | Supabase Auth password handling, selected Fernet contact encryption, environment/provider secret handling. Hosted key setup remains to verify. |
| SR-03 | Validate untrusted input and use parameterized database APIs. | C, I, A | Injection | Supabase query builder/RPC parameters and shared validation; no live injection test is evidenced. |
| SR-04 | Use generic login failures, bounded sessions, throttling, and account-access checks. | C, A | Identification and Authentication Failures | Shared Auth flow plus server-side, email/client-scoped lockout; one-hour JWT setting, refresh-token rotation, and IP throttling. Lockout deployment and trusted forwarded-IP configuration are unverified. |
| SR-05 | Record security events, redact sensitive data, and protect audit integrity. | C, I | Security Logging and Monitoring Failures | Audit functions, S6 HMAC-chain migration and verifier. Signing-key setup and live verification remain open. |
| SR-06 | Pin dependencies and identify vulnerable packages. | C, I, A | Vulnerable and Outdated Components | CI runs Ruff, pytest, Bandit and `pip-audit`; unresolved `cryptography==44.0.3` advisories remain. |
| SR-07 | Use secure defaults and avoid committed secrets or production debug settings. | C, I, A | Security Misconfiguration | Blank secret examples and local Supabase config; hosted settings require a separate check. |

Detailed evidence and remaining status are in
[`security-requirements-and-threat-model.md`](./security-requirements-and-threat-model.md).

## Architecture and data model

```mermaid
flowchart LR
    people["Farmer / Buyer / Admin / Auditor"] --> app["Flet desktop app"]
    app --> auth["Supabase Auth"]
    app --> api["Supabase Data API and RPC"]
    app --> edge["Supabase Edge Functions"]
    auth --> db["PostgreSQL: profiles, roles, offers, comparisons, audit"]
    api --> db
    edge --> db
    edge --> geo["Geoapify"]
    app --> gemini["Google Gemini API"]
    auth --> email["Configured Auth email provider"]
```

Core data entities include Auth identities and profiles; role and permission
assignments; Farmer and Buyer profiles; Buyer offers; Farmer comparisons and
comparison results; and audit/session records. `auth.users` is the identity
source. Exact foreign-key/cardinality relationships must be checked against
the current database migrations before publishing a formal ER diagram.

## Data classification

[`s6_s7_field_classification.md`](./s6_s7_field_classification.md) is the
current field inventory. It classifies personal contact and precise location
data as confidential, credentials/session tokens and encryption ciphertext
as restricted, and operational or authorization metadata as internal.

**Status: partial.** The inventory includes wildcard groups such as
`buyer_offers.*`, `audit_logs.*`, and `comparison_results.*`; it therefore does
not yet classify every individual database field. Expand those groups and
verify the list against the deployed schema before calling the inventory
complete.

## Access-control model, ownership, and separation of duties

The application uses role-based access control with resource-owner checks.
Farmer and Buyer operations are intended to be limited to their own records.
Admins manage accounts and review submissions under separate permissions.
Auditors are read-only. The full permission-by-role matrix is in
[`rbac_gate_check.md`](./rbac_gate_check.md#complete-role-permission-matrix).

Offer submission and review are separated. The S4/S5 `admin_review_offer`
control rejects review of an offer owned by the reviewer. The deployment
record includes S4/S5, but this ownership rule has not been independently
tested against the hosted database.

## Authentication, sessions, encryption, and key handling

- Supabase Auth handles password hashing and authentication.
- Local policy requires a 12-character minimum, character categories, generic
  login failures, one-hour JWT expiry, refresh-token rotation, and IP
  throttling. The custom account-lockout SQL is not verified as deployed.
- Sensitive Admin actions request reauthentication. Hosted enforcement for
  every action remains to be verified.
- The project has a Fernet buyer-contact encryption path. A hosted key must
  come from a restricted secret store, never source control. Key provisioning,
  contact-data cutover, and removal of old plaintext copies are not evidenced.
- A Gemini key available to a desktop process is accessible to that device's
  user; do not treat it as a server-only secret.
- HMAC audit-chain verification depends on the signing secret being provisioned
  safely. Its hosted provisioning and live verification remain open.

## Production evidence and open decisions

The project owner's deployment record reports production migrations through
`20261229000000` and an active, JWT-verified `admin-user-management` function.
This record was not freshly queried for this document. The latest known Auditor
request remained pending after the approval fix; the owner must retry approval
and confirm the resulting profile and read-only role.

Remaining decisions/evidence: course track name; complete field inventory;
verified ERD; account-lockout and key provisioning; live authorization tests;
production Auth/provider settings; and review of the unresolved dependency
advisories.
