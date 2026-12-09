# S6/S7 Field Classification

This inventory is based on the local umAnI migrations and application code.
It does not assert hosted-column verification.

| Table / field | Class | Reason |
|---|---|---|
| `auth.users.id` | Internal | Account identifier. |
| `auth.users.email` | Confidential | Personal account identifier and contact address. |
| `auth.users.encrypted_password` | Restricted | Supabase-managed credential; never read or log in application code. |
| `auth.users.*token*` | Restricted | Access, refresh, recovery, and invitation bearer secrets. |
| `auth.users.user_metadata` | Confidential/Internal | May contain full name, username, and role information. |
| `profiles.id` | Internal | Account/profile identifier. |
| `profiles.role` | Internal | Authorization role. |
| `profiles.is_active` | Internal | Account status. |
| `profiles.username` | Confidential | User identity. |
| `profiles.full_name` | Confidential | Personal identity. |
| `profiles.created_at` | Internal | Account lifecycle timestamp. |
| `roles.role_key`, `roles.display_name`, `roles.description` | Internal/Public | Authorization key and public role descriptions. |
| `permissions.permission_key`, `permissions.description` | Internal | Authorization metadata. |
| `user_roles.*`, `role_permissions.*` | Internal | Role and permission assignments. |
| `farmer_profiles.phone_number` | Confidential | Personal contact method. |
| `farmer_profiles.location`, `latitude`, `longitude` | Confidential | Personal location and precise coordinates. |
| `farmer_profiles.geocoding_status`, `created_at` | Internal | Operational and lifecycle metadata. |
| `buyer_profiles.business_name`, `business_type` | Public | Public business identity. |
| `buyer_profiles.address` | Confidential | Personal/commercial location. |
| `buyer_profiles.contact_number` | Confidential | Personal phone number; migration target. |
| `buyer_profiles.contact_number_encrypted` | Restricted | Fernet ciphertext. |
| `buyer_profiles.contact_number_key_id` | Internal | Fernet key-version metadata. |
| `buyer_profiles.contact_number_encryption_status` | Internal | Migration state. |
| `buyer_profiles.verification_status`, `rejection_reason` | Internal/Confidential | Administrative review state and possibly sensitive reasons. |
| `buyer_profiles.is_active`, `latitude`, `longitude`, timestamps | Internal/Confidential | Account state and precise location. |
| `buyer_offers.*` | Internal/Confidential | Commercial terms, requirements, review notes, and identifiers. |
| `comparisons.location`, origin coordinates | Confidential | Harvest origin information. |
| `comparisons.quantity_kg`, rank, score, timestamps | Internal | Commercial and derived comparison data. |
| `comparisons.buyer_results` | Confidential | JSON snapshot that previously copied phone numbers and location fields. New snapshots must omit phone numbers. |
| `comparison_results.*` | Internal | Comparison, Buyer, and offer relationships plus ranking. |
| `revoked_auth_sessions.session_id` | Restricted | Session identifier/bearer-session metadata. |
| `revoked_auth_sessions.user_id`, timestamps | Internal | Revocation ownership and lifecycle. |
| `audit_logs.*` | Confidential/Internal | Audit identifiers and old/new row snapshots. |
| `audit_events.*` | Internal/Confidential | Audit identity, resource, outcome, redacted details, and chain metadata. |
| `audit_chain_key_registry.*` | Restricted/Internal | Key identity and secret-vault name; never expose the secret. |

## Duplicated buyer contact information

When contact-number encryption is cut over, remove or mask:

- `comparisons.buyer_results.phone_number`
- Existing audit `old_values` and `new_values`
- Existing audit `details.old/new`
- Admin buyer RPC contact-number output unless the Python service decrypts it
- Farmer live Buyer repository contact-number output
- Buyer profile Flet dataclasses and profile views
- Any test fixture that displays a real phone number

New comparison snapshots must use an empty phone-number field or omit
`phone_number`. Existing comparison snapshots must be migrated to remove it.
