# S6 audit migration notes

## Legacy backfill ordering

Before S6, `audit_events` and G1 `audit_logs` are separate audit streams. The
backfill assigns sequence numbers to unchained `audit_events` in ID order, then
imports `audit_logs` in ID order. This is deterministic and preserves order
within each source, but it is **not a global chronological merge**. The assigned
sequence therefore records migration/source order; `created_at` remains the
event-time value. The requirements call for timestamps and a verifiable chain,
not proof of a total chronological order across independent legacy stores.
Consumers needing a timeline should order by `created_at` and treat equal-time
events from separate sources as unordered.

The migration intentionally does not infer that rows in the two sources are
duplicates. G1 and G5 can each have recorded the same protected mutation.
S6 preserves both records with separate `source_table`, `source_id`,
`backfill_key`, and provenance values. This may yield two historical chain
entries for one mutation, but avoids silently discarding an event based on
matching timestamps or fields. A repeated backfill recognizes each source key
and raises on mismatched legacy-log identity data.

After S6 installs its triggers, it removes G1's `umani_audit_log_changes`
triggers from the core tables and retains the S6 `umani_audit_event_changes`
triggers. Thus new changes are captured by the chained stream instead of
continuing to create plaintext legacy snapshots.

The S6 trigger also records changes made without an `auth.uid()` claim with a
NULL actor. It does not invent an authenticated identity; the trigger still
appends the event, and append failures abort the protected write.

## Redaction and chain integrity

G1 legacy rows are redacted when captured and when returned through the Auditor
reader. S6 also redacts details and masks pre-S6 `actor_identifier` values
before assigning the first HMAC; the central append function masks any new
identifier as well. It preserves each event row, ID, timestamp,
source identity, and order; `provenance` marks the redacted migration. Because
these rows have no S6 HMAC yet, the sanitized values are what the first chain
authenticates. After S6, changing a signed field requires a valid HMAC and is
detected by the verifier.

Legacy `audit_logs` rows are not rewritten or deleted. Their copies in the S6
chain are redacted; direct authenticated table reads are revoked, and the G1
Auditor RPC returns redacted old/new values. Database administrators can still
access the original legacy records and must protect that privileged access.

The deployment record lists S6 as applied to production. Signing-key
provisioning and live chain verification remain unconfirmed. The PostgreSQL
canonicalization test extracts the migration's function definitions and runs
them in a transaction against a disposable local PostgreSQL database when
`UMANI_LOCAL_POSTGRES_TEST_DSN` is configured. The test rejects non-local
database hosts and rolls back its temporary schema.
