from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261220000000_secure_buyer_contact_offer_flow.sql"
)
FUNCTION_CONFIG = ROOT / "supabase" / "config.jsonc"


def test_authorized_contact_rpc_requires_current_eligible_offer_for_farmers() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    farmer_policy = sql.split(
        "IF profile_owner <> auth.uid() AND NOT can_read_as_admin THEN",
        1,
    )[1].split("    END IF;", 1)[0]

    assert "public.has_permission('marketplace.buyer:read')" in sql
    assert "can_read_marketplace := COALESCE(" in sql
    assert "bp.verification_status = 'Verified'" in farmer_policy
    assert "bp.is_active IS TRUE" in farmer_policy
    assert "offer.verification_status = 'Verified'" in farmer_policy
    assert "offer.is_current IS TRUE" in farmer_policy
    assert "offer.archived_at IS NULL" in farmer_policy


def test_offer_and_encrypted_contact_are_saved_in_one_rpc_transaction() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    function_sql = sql.split(
        "CREATE OR REPLACE FUNCTION public.submit_buyer_offer_with_contact(",
        1,
    )[1].split("$$;", 1)[0]

    assert "public.submit_buyer_offer(" in function_sql
    assert "UPDATE public.buyer_profiles" in function_sql
    assert "contact_number_encrypted = new_contact_number_encrypted" in function_sql
    assert "contact_number_key_id = new_contact_number_key_id" in function_sql
    assert "contact_number_encryption_status = 'encrypted'" in function_sql
    assert "buyer.offer:create_own" in function_sql
    assert "buyer.offer:update_own" in function_sql
    assert "GRANT EXECUTE ON FUNCTION public.submit_buyer_offer_with_contact(" in sql


def test_contact_edge_function_requires_user_jwt_verification() -> None:
    config = FUNCTION_CONFIG.read_text(encoding="utf-8")
    function = config.split('"buyer-contact-protection":', 1)[1].split(
        "    },",
        1,
    )[0]

    assert '"enabled": true' in function
    assert '"verify_jwt": true' in function
    assert (
        '"entrypoint": "./functions/buyer-contact-protection/index.ts"'
        in function
    )
