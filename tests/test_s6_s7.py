from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from cryptography.fernet import Fernet

from data_protection import (
    DecryptionError,
    FernetKeyRing,
    encrypt_contact_number,
    decrypt_contact_number,
    mask_phone,
    mask_email,
)
from encryption_service import EncryptionService


ROOT = Path(__file__).resolve().parents[1]
S6_MIGRATION = ROOT / "supabase" / "migrations" / "20261216000000_s6_tamper_evident_audit.sql"
S7_MIGRATION = ROOT / "supabase" / "migrations" / "20261217000000_s7_buyer_contact_data_protection.sql"
PUBLIC_SIGNUP_MIGRATION = ROOT / "supabase" / "migrations" / "20261218000000_fix_public_signup_registration.sql"
G1_MIGRATION = ROOT / "supabase" / "migrations" / "20261210000000_add_rbac_g1_g4.sql"
G5_MIGRATION = ROOT / "supabase" / "migrations" / "20261211000000_implement_rbac_g5_g7.sql"


def test_s6_migration_contains_central_append_and_auditor_restrictions() -> None:
    sql = S6_MIGRATION.read_text(encoding="utf-8")
    assert "CREATE OR REPLACE FUNCTION public.append_audit_event" in sql
    assert "pg_advisory_xact_lock" in sql
    assert "extensions.hmac" in sql
    assert "vault.decrypted_secrets" in sql
    assert "REVOKE ALL ON FUNCTION public.append_audit_event" in sql
    assert "FROM PUBLIC, anon, authenticated" in sql
    assert "CREATE TRIGGER umani_audit_event_changes" in sql
    assert "source_class" in sql
    assert "verified_supabase_auth" in sql
    assert "client_observed" in sql
    assert "CREATE OR REPLACE FUNCTION public.auditor_read_events" in sql
    assert "REVOKE INSERT, UPDATE, DELETE, TRUNCATE" in sql
    assert "audit_canonical_json" in sql
    assert "audit_canonical_field" in sql
    assert "actor_identifier" in sql
    assert "canonical_details" in sql
    assert "backfill_key" in sql
    assert "source_table" in sql
    assert "source_id" in sql
    assert "audit_events_backfill_key_unique" in sql
    assert "Conflicting audit log backfill identity" in sql
    assert "SELECT COALESCE(MAX(sequence_no), 0)" in sql
    assert "WHERE backfill_key = 'audit_logs:'" in sql
    assert "CONTINUE;" in sql


def test_s6_replaces_legacy_triggers_without_disabling_audit_coverage() -> None:
    g1_sql = G1_MIGRATION.read_text(encoding="utf-8")
    g5_sql = G5_MIGRATION.read_text(encoding="utf-8")
    s6_sql = S6_MIGRATION.read_text(encoding="utf-8")
    trigger_function = s6_sql.split(
        "CREATE OR REPLACE FUNCTION public.capture_umani_audit_event()", 1
    )[1].split("$$;", 1)[0]

    assert "umani_audit_log_changes" in g1_sql
    assert "redact_legacy_audit_json" in g1_sql
    assert "rejection_reason" in g1_sql
    assert "rejection_reason" in g5_sql
    assert "mask_audit_identifier(normalized_identifier)" in g5_sql
    assert "DROP TRIGGER IF EXISTS umani_audit_log_changes ON public.%I" in s6_sql
    assert "CREATE TRIGGER umani_audit_event_changes" in s6_sql
    assert "IF auth.uid() IS NULL THEN" not in trigger_function
    assert "mask_audit_identifier(existing_event.actor_identifier)" in s6_sql
    assert "mask_audit_identifier(event_row.actor_identifier)" in s6_sql
    assert "redacted_actor_identifier := CASE" in s6_sql
    assert "'canonical_payload', event_row.canonical_payload" not in s6_sql


def test_s7_migration_encrypts_buyer_contact_and_removes_snapshot_phone() -> None:
    sql = S7_MIGRATION.read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS contact_number_encrypted" in sql
    assert "contact_number_key_id" in sql
    assert "get_own_buyer_contact" in sql
    assert "update_own_buyer_contact" in sql
    assert "left(new_contact_number_encrypted, 7) <> 'fernet:'" in sql
    assert "buyer_results" in sql
    assert "'phone_number'" in sql
    assert "REVOKE SELECT" in sql
    assert "REVOKE UPDATE" in sql


def test_public_signup_migration_allows_missing_optional_profile_fields() -> None:
    sql = PUBLIC_SIGNUP_MIGRATION.read_text(encoding="utf-8")
    trigger = sql.split(
        "CREATE OR REPLACE FUNCTION public.handle_new_user()", 1
    )[1]
    farmer_branch = trigger.split(
        "IF selected_role = 'farmer' THEN", 1
    )[1].split("ELSIF selected_role = 'buyer' THEN", 1)[0]
    buyer_branch = trigger.split(
        "ELSIF selected_role = 'buyer' THEN", 1
    )[1].split("END IF;", 1)[0]
    buyer_insert = buyer_branch.split(
        "INSERT INTO public.buyer_profiles", 1
    )[1]

    assert "ALTER COLUMN contact_number DROP NOT NULL" in sql
    assert "ALTER COLUMN phone_number DROP NOT NULL" in sql
    assert "ALTER COLUMN location DROP NOT NULL" in sql
    assert "public.handle_new_user()" in sql
    assert "phone_number" in farmer_branch
    assert "location" in farmer_branch
    assert "NEW.raw_user_meta_data ->> 'phone_number'" in farmer_branch
    assert "NEW.raw_user_meta_data ->> 'location'" in farmer_branch
    assert "contact_number" in buyer_insert
    assert "NULL" in buyer_insert.split("VALUES", 1)[1]
    assert "NEW.raw_user_meta_data ->> 'contact_number'" not in buyer_insert


def test_fernet_round_trip_and_wrong_key() -> None:
    key = Fernet.generate_key().decode("ascii")
    key_ring = FernetKeyRing(
        active_key_id="v1",
        keys={"v1": Fernet(key.encode("ascii"))},
    )
    encrypted = encrypt_contact_number("09171234567", key_ring)
    assert encrypted.startswith("fernet:v1:")
    assert decrypt_contact_number(encrypted, key_ring) == "09171234567"

    wrong_ring = FernetKeyRing(
        active_key_id="v1",
        keys={"v1": Fernet(Fernet.generate_key())},
    )
    with pytest.raises(DecryptionError):
        decrypt_contact_number(encrypted, wrong_ring)


def test_phone_and_email_masking() -> None:
    assert mask_phone("09171234567") == "***-***-4567"
    assert mask_phone("123") == "[REDACTED]"
    assert mask_email("person@example.com") == "p***@example.com"
    assert mask_email("not-an-email") == "[REDACTED]"


class FakeEncryptionSupabase:
    def __init__(self, *, active=True, allowed=True) -> None:
        self.active = active
        self.allowed = allowed
        self.user_id = "buyer-user"
        self.auth = SimpleNamespace(
            get_user=lambda _token: SimpleNamespace(
                user=SimpleNamespace(id=self.user_id)
            )
        )
        self.postgrest = SimpleNamespace(auth=lambda _token: None)

    def rpc(self, name, arguments=None):
        class Query:
            def execute(inner_self):
                if name == "current_user_access_status":
                    return SimpleNamespace(
                        data=[{"role_key": "buyer", "is_active": self.active}]
                    )
                if name == "has_permission":
                    return SimpleNamespace(data=self.allowed)
                if name == "get_own_buyer_contact":
                    return SimpleNamespace(
                        data=[
                            {
                                "contact_number_encrypted": "",
                                "contact_number_key_id": "",
                                "contact_number_encryption_status": "encrypted",
                            }
                        ]
                    )
                if name == "update_own_buyer_contact":
                    return SimpleNamespace(data=True)
                return SimpleNamespace(data=None)

        return Query()


@patch("encryption_service.create_client")
def test_encryption_service_rejects_inactive_account(create_client) -> None:
    fake = FakeEncryptionSupabase(active=False)
    create_client.return_value = fake
    key = Fernet.generate_key().decode("ascii")
    ring = FernetKeyRing(
        active_key_id="v1",
        keys={"v1": Fernet(key.encode("ascii"))},
    )
    service = EncryptionService(
        supabase_url="https://example.supabase.co",
        publishable_key="publishable-test-key",
        key_ring=ring,
    )

    with pytest.raises(PermissionError, match="inactive"):
        service.get_own_contact("test-token")


def test_encryption_service_denies_permission() -> None:
    key = Fernet.generate_key().decode("ascii")
    ring = FernetKeyRing(
        active_key_id="v1",
        keys={"v1": Fernet(key.encode("ascii"))},
    )
    service = EncryptionService(
        supabase_url="https://example.supabase.co",
        publishable_key="publishable-test-key",
        key_ring=ring,
    )
    fake = FakeEncryptionSupabase(allowed=False)
    with patch("encryption_service.create_client", return_value=fake):
        with pytest.raises(PermissionError, match="not permitted"):
            service.get_own_contact("test-token")
