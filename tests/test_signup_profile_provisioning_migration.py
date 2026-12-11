from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261223000000_restore_signup_profile_provisioning.sql"
)
FARMER_PROFILE_BACKFILL = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261225000000_backfill_missing_farmer_profiles.sql"
)
COMPARISON_FARMER_REFERENCE = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261226000000_align_comparison_farmer_reference.sql"
)


def test_signup_trigger_is_restored_and_existing_signup_profiles_are_backfilled() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users" in sql
    assert "CREATE TRIGGER on_auth_user_created" in sql
    assert "EXECUTE FUNCTION public.handle_new_user()" in sql
    assert "account.raw_user_meta_data ->> 'role' IN ('farmer', 'buyer')" in sql
    assert "NULLIF(btrim(account.raw_user_meta_data ->> 'username'), '') IS NOT NULL" in sql
    assert "NULLIF(btrim(account.raw_user_meta_data ->> 'full_name'), '') IS NOT NULL" in sql
    assert "INSERT INTO public.buyer_profiles" in sql
    assert "INSERT INTO public.farmer_profiles" in sql
    assert "ON CONFLICT DO NOTHING" in sql


def test_missing_farmer_profiles_are_backfilled_from_canonical_profiles() -> None:
    sql = FARMER_PROFILE_BACKFILL.read_text(encoding="utf-8")

    assert "FROM public.profiles AS profile" in sql
    assert "profile.role::text = 'farmer'" in sql
    assert "JOIN auth.users AS account ON account.id = profile.id" in sql
    assert "farmer.user_id = profile.id" in sql
    assert "account.raw_user_meta_data ->> 'role'" not in sql
    assert "ON CONFLICT DO NOTHING" in sql


def test_comparison_foreign_key_matches_the_farmer_auth_user_id() -> None:
    sql = COMPARISON_FARMER_REFERENCE.read_text(encoding="utf-8")

    assert "farmer_profiles.user_id must be unique" in sql
    assert "Existing comparison rows do not reference farmer_profiles.user_id" in sql
    assert "DROP CONSTRAINT IF EXISTS comparisons_farmer_id_fkey" in sql
    assert "REFERENCES public.farmer_profiles(user_id)" in sql
    assert "ON DELETE CASCADE" in sql
