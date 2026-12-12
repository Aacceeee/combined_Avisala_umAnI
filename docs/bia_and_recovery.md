# umAnI Business Impact Analysis and Recovery Plan

## Status and assumptions

This is a recovery-planning draft. The repository does not evidence the
production backup configuration, backup schedule, restore test, service
contract, or business-approved recovery targets. Do not assume that a hosted
provider's default backup feature is enabled or sufficient. Values marked
**TBD** require approval by the project owner and service provider.

## Critical functions and impact

| Critical function | Why it matters | Main dependencies | Maximum tolerable downtime | RTO | RPO |
|---|---|---|---|---|---|
| User authentication and account/role access | Users need secure access; unauthorized access must remain blocked during recovery. | Supabase Auth, profiles/RBAC tables, app configuration, recovery email. | TBD | TBD | TBD |
| Buyer profile, verification, and offer workflows | Buyers submit business details/offers; Admins verify and review them. | Supabase database/API, Edge Functions, encryption service/key, email. | TBD | TBD | TBD |
| Farmer marketplace and comparison workflows | Farmers review eligible offers and save comparisons. | Supabase database/API, farmer/buyer records, geocoding provider where used. | TBD | TBD | TBD |

The project owner must confirm criticality ranking and business impact by
recording the impact of data loss, service outage, delayed offers, and
unauthorized access for each function.

## Backup strategy

| Item | Approved value |
|---|---|
| Database backup method and provider | TBD; verify current Supabase plan/configuration |
| Backup frequency and retention | TBD |
| Encryption and access control | TBD; identify responsible administrators and key handling |
| Configuration/code recovery source | Git repository and approved secret/configuration store; verify access and recovery procedure |
| Backup monitoring and failure escalation | TBD |
| Backup owner and alternate | TBD |

Never store database credentials or encryption keys in backup documentation.
Backups containing personal data must have restricted access and an approved
retention/disposal schedule.

## Recovery procedure

1. Declare the incident and identify affected functions, data, and provider
   dependencies. Notify the project lead and privacy/security contact.
2. Preserve available logs and current system state. Revoke exposed credentials
   and isolate affected systems when safe.
3. Select a known-good backup and restore it to a separate recovery
   environment. Do not overwrite production during validation.
4. Verify schema/migration state, Auth and RBAC behavior, protected reads and
   writes, encryption/key access, audit-chain integrity, and representative
   application workflows.
5. Obtain explicit owner approval before any production cutover. Record the
   recovery start/end, data-loss window, decisions, and remaining risks.
6. Reconcile records created after the restore point and notify affected users
   or authorities where required.

## Restore test record

**No restore test evidence was found in the repository.** Complete one before
claiming recovery capability.

| Test date | Environment | Backup identifier/time | Test owner | Result | Measured RTO/RPO | Evidence location | Follow-up |
|---|---|---|---|---|---|---|---|
| TBD | Isolated recovery environment | TBD | TBD | Not performed/evidenced | TBD | TBD | Schedule an authorized restore test |

## Approval checklist

- [ ] Approve the three critical functions and impact ratings.
- [ ] Set maximum tolerable downtime, RTO, and RPO for each.
- [ ] Confirm backup frequency, retention, encryption, and responsible owners.
- [ ] Perform and record an isolated restore test.
- [ ] Review the plan after major architecture/provider changes and incidents.
