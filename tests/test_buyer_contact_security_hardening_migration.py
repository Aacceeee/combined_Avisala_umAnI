from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261221000000_redact_encrypted_buyer_contacts_in_audit.sql"
)
FIX_MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261222000000_fix_audit_redaction_json_literal.sql"
)


def test_forward_migration_redacts_encrypted_contact_values() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "public.redact_audit_json(jsonb)" in sql
    assert "'contact_number_encrypted'" in sql
    assert "CREATE OR REPLACE FUNCTION public.redact_audit_json" in sql
    assert "THEN to_jsonb('[REDACTED]'::text)" in sql


def test_fix_migration_encodes_redaction_marker_as_json_string() -> None:
    sql = FIX_MIGRATION.read_text(encoding="utf-8")

    assert "CREATE OR REPLACE FUNCTION public.redact_audit_json" in sql
    assert "THEN to_jsonb('[REDACTED]'::text)" in sql
