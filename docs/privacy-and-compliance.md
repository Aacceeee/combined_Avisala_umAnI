# Privacy and Compliance Mapping

## Purpose and scope

This document maps umAnI's documented data flows and local controls to the
privacy principles and security measures of the Philippine Data Privacy Act of
2012 (Republic Act No. 10173). It is a project compliance aid, not legal advice
or a certification of compliance. It describes repository evidence and does
not prove that a control or configuration is active in the hosted Supabase
project.

Before representing this mapping as a complete compliance assessment, the
project team must confirm the personal information controller and processor
roles, processing purposes and applicable lawful basis, privacy notice,
retention periods, designated privacy contact, provider terms, and hosted
configuration.

## Personal data and processing map

| Data | Examples in umAnI | Purpose and flow | Classification and current safeguards |
|---|---|---|---|
| Account and identity data | Email, username, full name, role, account status | Supabase Auth authenticates users; profile and role information supports account and access management. | Confidential/Internal. Supabase Auth is the credential authority. RBAC and active-account checks are present in local source and migrations; hosted enforcement must be verified. |
| Farmer profile and location data | Phone number, location, latitude/longitude | Profile display and location-aware comparison/geocoding features. Address or coordinate data may be sent to Geoapify through the configured geocoding flow. | Confidential. Apply owner-scoped access and collect only fields needed by enabled features. |
| Buyer profile and contact data | Business name/type, address, phone number, verification status | Profile management, Buyer verification, and marketplace comparison. | Address/contact data are Confidential. A Fernet-protected contact-number path exists locally, but the field inventory still identifies a legacy plaintext field and duplicated contact data for migration/cleanup. Do not claim all copies are encrypted until cutover is verified. |
| Buyer offers and comparison data | Prices, quantities, requirements, rankings, origin location | Offer submission/review and Farmer comparison features. | Internal/Confidential. Permissions and owner-scoped operations are present locally; avoid retaining unnecessary personal data in snapshots. |
| Authentication, authorization, and audit data | Login outcomes, actor/resource/action, session identifiers, audit details | Account security, access decisions, and incident investigation. | Internal/Confidential; session identifiers and signing secrets are Restricted. The deployment record includes S6; hosted key provisioning and live chain verification are unverified. |
| Provider-bound data | Recovery/invitation emails; address/coordinates; Gemini prompt/context | Supabase Auth email delivery, Geoapify geocoding, and the desktop Gemini integration. | Treat as a transfer outside the app's direct control. Verify provider configuration, terms, purpose, and data minimization before production use. A Gemini key in a desktop environment is accessible to that device's user. |

The detailed field inventory and known duplicated-contact issue are in
[`s6_s7_field_classification.md`](./s6_s7_field_classification.md). The
repository's source-derived data-flow diagram is in
[`security-requirements-and-threat-model.md`](./security-requirements-and-threat-model.md).

## Data Privacy Act principle mapping

| Principle or measure | umAnI control or practice | Evidence and status |
|---|---|---|
| Transparency | Explain collected data, purposes, recipients, retention, user rights, and how to contact the project before or when data is collected. | A complete user-facing privacy notice and approved contact are not evidenced in this repository. The team must provide and verify them; this document is not a substitute for notice. |
| Legitimate purpose | Collect and use information only for stated account, profile, marketplace, comparison, security, and support purposes. Review each new provider integration or secondary use before enabling it. | Feature purposes and provider flows are described in the threat model. The team's approved lawful basis and any additional-purpose approval are not established by code; confirm them with the instructor/project privacy contact. |
| Proportionality and data minimization | Request only information necessary for the feature; avoid copying contact details into comparison snapshots, prompts, logs, or audit details unless necessary and approved. | The field inventory requires new comparison snapshots to omit phone numbers and identifies old copies that need cleanup. Gemini prompt/context and provider-bound address/coordinate data require a data-minimization review. |
| Confidentiality and integrity | Use role/permission checks, owner checks, input validation, safe errors, redaction, and encryption for selected confidential fields. | The deployment record includes S4/S5 and S6/S7 migrations. Hosted behavior, HMAC/Fernet key provisioning, and the complete contact-data cutover are unverified. |
| Availability and accountability | Keep security-relevant audit records, define incident ownership, and maintain recovery arrangements appropriate to the service. | Local audit code exists, but live HMAC-chain verification and a tested backup/restore are not evidenced. The recovery plan and accountable role must be agreed by the team. |
| Retention and disposal | Retain personal data only for a documented purpose and period; securely dispose of data when no longer needed, subject to applicable obligations and legitimate recordkeeping needs. | A field-level retention schedule and verified deletion/disposal process are not documented. The project team must approve retention periods before claiming this control. |
| Data-subject requests | Provide a route for individuals to ask about or exercise applicable rights; verify identity, record the request, and respond under applicable requirements. | A designated contact and operational request procedure are not evidenced. Assign a responsible team contact and confirm the applicable rights and response deadlines before publication. |
| Third-party processing | Identify what is sent to Supabase, configured email providers, Geoapify, and Google Gemini; minimize data and review provider terms and configuration. | The local data-flow diagram identifies these integrations. Actual hosted provider settings, agreements, and transfer arrangements require team verification. |

## Short personal-data breach response procedure

1. **Report and contain.** A team member who suspects exposure, loss, unauthorized access, or alteration must promptly contact the designated project lead/privacy contact. Stop the affected disclosure or disable the affected credential/integration where safe to do so. Do not delete evidence or post personal data in chat.
2. **Preserve evidence.** Record the discovery time, affected system, actions taken, and relevant logs. Restrict access to evidence and avoid copying more personal data than needed for investigation.
3. **Assess and escalate.** Determine the data and people potentially affected, the likely consequences, whether access is continuing, and which providers or systems are involved. Escalate promptly to the project owner/instructor and the organization's designated privacy/security contact.
4. **Notify as required.** The designated privacy contact and project lead assess notification obligations with the institution's privacy officer or legal adviser. Where the breach is notifiable under applicable NPC rules, coordinate notification to the National Privacy Commission and affected individuals within the required deadline, including 72 hours from knowledge or reasonable belief where that deadline applies. Record the discovery/knowledge time and notification decisions. Confirm the applicable rule and contact chain before relying on this draft.
5. **Recover safely.** Revoke or rotate exposed credentials, correct the access/configuration issue, and restore service only after the risk is controlled. Any database restore must target an isolated recovery/test environment unless an approved recovery plan explicitly authorizes otherwise.
6. **Document and improve.** Keep a restricted incident record of the assessment, notifications, containment, recovery, and follow-up actions. Update controls and this mapping after review.

## Items requiring confirmation

- Identify the project/institution privacy contact and the person authorized to make breach-notification decisions.
- Confirm with the institution's privacy officer the applicable 72-hour notification trigger, escalation contacts, and who submits the NPC notification.
- Approve and publish a privacy notice, purposes/lawful basis, retention schedule, and data-subject request route.
- Verify provider settings and actual deployed Supabase policies and migrations.
- Complete and verify buyer-contact encryption cutover and removal/redaction of legacy copies before claiming end-to-end encryption.
- Verify hosted audit-key provisioning, audit-chain operation, and backup/recovery arrangements.
