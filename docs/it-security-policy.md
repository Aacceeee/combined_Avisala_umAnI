# umAnI IT Security Policy

## Purpose and scope

This policy describes security practices for the umAnI application and its
development team. It is written against the repository's local source,
configuration, and tests. It does not certify hosted production settings.
Where a control is implemented locally but deployment is unverified, this
policy says so rather than claiming that the control is active.

It applies to team members who develop, test, configure, or administer umAnI
and to the Farmer, Buyer, Admin, and Auditor application roles.

## Responsibilities

- **Project team members** protect account credentials, device access, source
  code, and any personal data they handle; report suspected security or privacy
  incidents promptly.
- **The project lead** coordinates access, releases, incident handling, and
  verification of hosted settings.
- **A designated privacy/security contact** coordinates privacy requests and
  breach assessment. The team must identify this person before production use;
  this document does not assign that responsibility to a named individual.

## Account and authentication controls

- User credentials are handled by Supabase Auth; the application does not
  implement its own password-hashing algorithm.
- Local password validation requires at least 12 characters, lowercase and
  uppercase letters, a digit, a supported symbol, and no more than 72 UTF-8
  bytes. Supabase Auth configuration also sets a 12-character minimum and
  character-category requirements.
- Login failures use a generic user-facing message. Local Supabase
  configuration sets a sign-in/sign-up IP rate limit of 30 requests per
  five-minute interval.
- The shared app login flow uses a server-side five-failure/15-minute lockout
  scoped to normalized email and a keyed client-IP fingerprint. Hosted SQL and
  Edge Function deployment, the server-only HMAC secret, and trusted forwarded
  IP configuration are not verified. Direct Auth API clients may bypass this
  custom flow; retain Supabase Auth IP throttling.
- Local Auth configuration sets one-hour JWT expiry and refresh-token
  rotation. Session-revocation checks depend on the relevant database migration
  being deployed.
- Sensitive Admin actions have local reauthentication checks. Hosted database
  and Edge Function enforcement is not independently verified.
- Common/compromised-password blocking is not enabled. Optional TOTP MFA is
  disabled in local configuration; do not describe MFA as enforced.

Evidence: [`validation.py`](../src/services/validation.py),
[`authentication.py`](../src/security/authentication.py),
[`config.jsonc`](../supabase/config.jsonc), and
[`rbac_gate_check.md`](./rbac_gate_check.md).

## Authorization and least privilege

- Use the four defined roles: Farmer, Buyer, Admin, and Auditor. Grant only the
  permissions required for the role's documented duties.
- Treat the UI as a convenience, not an authorization boundary. Protected
  operations must rely on server/database permission checks and owner checks.
- Auditor access is read-only. Do not grant Auditor write or administration
  permissions.
- Admin role/account changes must use the guarded management flow, including
  self-escalation and last-active-Admin safeguards.
- The project owner's deployment record reports G1-G5 and S4/S5 migrations
  applied. This policy update did not re-query the hosted database; live
  ownership and separation-of-duties behavior still need verification.

Evidence: [`rbac_gate_check.md`](./rbac_gate_check.md), the RBAC migrations,
and [`security-requirements-and-threat-model.md`](./security-requirements-and-threat-model.md).

## Personal and confidential data

- Handle account identifiers, phone numbers, addresses, precise locations,
  offer details, and audit records as confidential unless the field inventory
  explicitly classifies them otherwise.
- Collect, display, transmit, and retain only the information needed for an
  approved feature. Do not put passwords, bearer tokens, Fernet keys, or
  unnecessary personal data in logs, screenshots, test fixtures, or source
  control.
- The application has a Fernet buyer-contact encryption path. Do not claim all
  buyer contact data is encrypted until hosted key provisioning, migration,
  and removal/redaction of legacy copies are verified.
- Keep secrets out of source control. Use the approved local/environment or
  provider secret store and restrict access. A key available to a desktop
  process, including the Gemini integration key, is accessible to that
  device's user and must not be treated as a server-only secret.
- Review data sent to Supabase, email providers, Geoapify, and Google Gemini.
  Avoid sending personal data to an external provider unless required by the
  feature and approved for that purpose.

Evidence: [`.env.example`](../.env.example),
[`data_protection.py`](../src/security/data_protection.py), and
[`s6_s7_field_classification.md`](./s6_s7_field_classification.md).

## Secure development and changes

- Validate user input at the application boundary and pass database values
  through Supabase query-builder or RPC parameters. Do not construct executable
  SQL from user-controlled strings or evaluate user input as code.
- Show short, safe error messages to users. Keep diagnostic details in
  restricted logs and redact credentials and personal data.
- Pin direct Python dependencies in the checked-in requirements files. CI runs
  Ruff, Bandit, pytest, and `pip-audit`. The current `pip-audit` finding for
  `cryptography==44.0.3` is unresolved; see
  [`security-scan-findings.md`](./security-scan-findings.md). Do not claim a
  clean dependency audit until the finding is resolved or formally accepted.
- Run the relevant tests and lint checks before proposing a release. Record
  failures accurately; do not describe a failed or skipped check as passed.
- Review changes to authentication, RBAC, encryption, migrations, provider
  integrations, and secrets separately from UI-only changes. Do not apply
  database migrations or restore a database to production as part of routine
  testing.

Evidence: [CI workflow](../.github/workflows/ci.yml),
[`requirements.txt`](../requirements.txt), and
[`requirements-dev.txt`](../requirements-dev.txt).

## Logging, audit, and incident reporting

- Record security-relevant authentication, authorization, role, and protected
  data changes through the application's audit mechanisms where configured.
- Do not log passwords, access/refresh/recovery tokens, cryptographic keys, or
  unredacted confidential values.
- An HMAC audit-chain migration and verifier exist. The deployment record
  includes S6, but signing-key provisioning and live chain verification are
  not confirmed.
- Report suspected account compromise, exposure, unauthorized access, or
  tampering promptly to the project lead and designated privacy/security
  contact. Follow the response procedure in
  [`privacy-and-compliance.md`](./privacy-and-compliance.md).
- Where a personal-data breach is notifiable under applicable rules, the
  designated privacy contact must coordinate notification to the NPC and
  affected individuals within the applicable deadline, including the 72-hour
  notification deadline where required. See
  [`policy_and_compliance.md`](./policy_and_compliance.md); the named contact
  and project-specific escalation chain are still TBD.

## Enforcement and review

This policy is a team operating standard; it does not itself enforce controls
in software or prove production deployment. The project lead should review it
when authentication, data flows, providers, or hosted controls change and
before a release. Any exception or unverified control must be recorded with
its owner and resolution status rather than represented as implemented.
