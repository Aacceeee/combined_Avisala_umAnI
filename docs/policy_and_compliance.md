# umAnI IT Security Policy and Compliance Mapping

## Purpose, scope, and status

This policy applies to team members who develop, test, configure, or administer
umAnI and to its Farmer, Buyer, Admin, and Auditor roles. It consolidates the
operating guidance in [`it-security-policy.md`](./it-security-policy.md) and
the privacy mapping in [`privacy-and-compliance.md`](./privacy-and-compliance.md).
It is a project draft, not legal advice or certification. The team must confirm
the organization, responsible privacy officer, and course-specific policy
requirements before submission or production use.

## Responsibilities

- **Every contributor:** protect credentials and personal information; report
  suspected compromise or disclosure promptly; do not put secrets or personal
  data in source control, screenshots, or ordinary logs.
- **Project lead:** coordinate access, releases, incident containment, and
  verification of hosted settings. Name: **TBD**.
- **Privacy/security contact or DPO:** assess privacy incidents, determine
  notification obligations with the institution, and coordinate notices.
  Name and contact route: **TBD**.
- **System administrator:** restrict Supabase, provider, and encryption-key
  access; maintain and test approved recovery arrangements. Named owner: **TBD**.

## Access, authentication, and data handling

- Grant only role permissions needed for documented duties. Farmer and Buyer
  actions must be owner-scoped; Admin operations must use server-side
  permissions; Auditor remains read-only.
- Supabase Auth is the credential authority. The local design uses a
  12-character password floor, character categories, generic login errors,
  one-hour JWTs, refresh-token rotation, and IP throttling. The custom account
  lockout flow is server-mediated and scoped to the normalized email/client-IP
  pair. Hosted migration/function deployment, the server-only HMAC secret, and
  trusted forwarded-IP configuration must be verified.
- Treat email, names, phone numbers, addresses, precise locations, offers, and
  audit records according to the field inventory. The current inventory has
  wildcard groups and is not yet a field-by-field-complete classification.
- Do not log passwords, tokens, Fernet keys, or unnecessary personal data.
  Review all provider-bound data and minimize what is sent to Geoapify and
  Gemini.
- Use approved secret storage. A value accessible to the desktop process is
  accessible to that device's user; do not treat a desktop Gemini key as a
  server secret.
- Keep data only for an approved purpose and retention period. Retention and
  deletion schedule: **TBD for team approval**.

## Secure development, logging, and monitoring

CI runs Ruff, pytest, Bandit, and `pip-audit`. The latest scan record identifies
unresolved advisories for `cryptography==44.0.3`; do not call the dependency
review clean until the team fixes or formally accepts the risk. Run and record
tests before release, and distinguish mocked/static tests from live tests.

Capture security-relevant authentication, authorization, role, and protected
data changes where configured. Restrict audit access and redact credentials and
personal values. The S6 deployment record does not prove that the HMAC signing
key is provisioned or the chain has passed a live verification.

## DPA principle mapping

| Principle/measure | Project practice | Status/evidence |
|---|---|---|
| Transparency | Explain collected data, purposes, recipients, retention, rights, and contact route. | Complete user-facing privacy notice and approved contact are not evidenced. |
| Legitimate purpose | Use data for approved account, marketplace, comparison, security, and support purposes. | Team-approved lawful basis and purposes require confirmation. |
| Proportionality | Collect only required fields; minimize comparison snapshots, prompts, logs, and provider transfers. | Field inventory identifies old buyer-contact copies and Gemini/provider data for review. |
| Confidentiality and integrity | Use permissions, ownership checks, safe errors, redaction, and selected encryption. | Migrations are in the owner-reported deployment record; hosted behavior, key provisioning, and contact cutover remain to verify. |
| Availability and accountability | Maintain audit records, assign incident ownership, and prepare recovery. | Live audit verification and tested backup/restore are not evidenced. |
| Retention and disposal | Approve retention periods and securely dispose of data when no longer needed. | Schedule and verified disposal process are not documented. |
| Data-subject requests | Provide an identity-verified route to submit requests and track responses. | Responsible contact and operational procedure are TBD. |
| Third-party processing | Identify provider-bound data and review provider configuration and terms. | Source-derived flows exist; hosted settings and agreements need team verification. |

## Incident and personal-data breach response

1. A staff member who discovers suspected exposure, loss, unauthorized access,
   or alteration promptly informs the project lead and privacy/security
   contact. Record the discovery time and do not destroy evidence.
2. Contain the exposure where safe: restrict access, revoke/rotate affected
   credentials, or pause the affected integration. Preserve relevant logs in a
   restricted location.
3. The privacy/security contact and project lead assess affected data,
   individuals, likely consequences, continuing exposure, and provider
   involvement. Escalate promptly to the institution's privacy officer/DPO.
4. Where notification is required under applicable NPC rules, the designated
   responsible person coordinates notification to the National Privacy
   Commission and affected individuals within the applicable deadline,
   including the 72-hour deadline from knowledge or reasonable belief where
   that requirement applies. Record the trigger time, decision, notifications,
   and rationale. Confirm the applicable rule and escalation chain with the
   institution's privacy officer before relying on this draft.
5. Recover from a verified clean source in an isolated test/recovery
   environment first. Do not restore or alter production without explicit
   authorization and an approved plan.
6. Document remediation and lessons learned; update the risk register, policy,
   and recovery plan.

**Required before approval:** fill in responsible names/contact channels,
verify applicable notification rules with the institution, publish the privacy
notice, approve retention periods, and document provider and hosted-setting
reviews.
