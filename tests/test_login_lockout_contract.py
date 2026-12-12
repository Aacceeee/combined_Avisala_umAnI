from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261230000000_secure_client_scoped_login_lockout.sql"
)
ENFORCEMENT_MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261231000000_enforce_client_scoped_login_lockout.sql"
)
PRODUCTION_SQL = ROOT / "production_account_login_lockout.sql"
EDGE_FUNCTION = ROOT / "supabase" / "functions" / "login-lockout" / "index.ts"


def test_lockout_database_functions_are_service_role_only_and_client_scoped() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    failure_function = sql.split(
        "CREATE OR REPLACE FUNCTION public.record_account_login_failure(",
        1,
    )[1].split("$$;", 1)[0]
    clear_function = sql.split(
        "CREATE OR REPLACE FUNCTION public.clear_login_lockout(",
        1,
    )[1].split("$$;", 1)[0]
    authenticated_clear_check = sql.split(
        "CREATE OR REPLACE FUNCTION public.validate_login_lockout_clear()",
        1,
    )[1].split("$$;", 1)[0]

    assert "PRIMARY KEY (user_id, client_fingerprint)" in sql
    assert "interval '15 minutes'" in failure_function
    assert "existing.failed_attempts + 1 >= 5" in failure_function
    assert "target_client_fingerprint" in failure_function
    assert "public.mask_audit_identifier(normalized_identifier)" in failure_function
    assert "target_user_id" in clear_function
    assert "target_client_fingerprint" in clear_function
    assert "auth.role()" in failure_function
    assert "auth.role()" in clear_function
    assert "has_recent_password_authentication(300)" in authenticated_clear_check
    assert "DROP FUNCTION IF EXISTS public.login_lock_status(text)" in sql
    assert "DROP FUNCTION IF EXISTS public.record_login_failure_and_lock(text)" in sql
    assert (
        "GRANT EXECUTE ON FUNCTION public.record_account_login_failure(text, text)\n"
        "    TO service_role;"
    ) in sql
    assert (
        "GRANT EXECUTE ON FUNCTION public.clear_login_lockout(uuid, text)\n"
        "    TO service_role;"
    ) in sql
    assert (
        "GRANT EXECUTE ON FUNCTION public.validate_login_lockout_clear()\n"
        "    TO authenticated;"
    ) in sql
    assert "TO anon, authenticated;" not in sql
    access_status = sql.split(
        "CREATE OR REPLACE FUNCTION public.current_user_access_status()",
        1,
    )[1].split("$$;", 1)[0]
    assert "profile.is_active AS profile_is_active" in access_status
    assert "JOIN public.profiles AS profile ON profile.id = ur.user_id" in access_status
    assert "account_login_lockouts" not in access_status


def test_login_lockout_check_is_server_only_and_uses_client_scope() -> None:
    sql = ENFORCEMENT_MIGRATION.read_text(encoding="utf-8")
    check_function = sql.split(
        "CREATE OR REPLACE FUNCTION public.is_account_login_locked(",
        1,
    )[1].split("$$;", 1)[0]

    assert "auth.role()" in check_function
    assert "target_client_fingerprint !~ '^[0-9a-f]{64}$'" in check_function
    assert "lower(account.email) = normalized_identifier" in check_function
    assert "lockout.client_fingerprint = target_client_fingerprint" in check_function
    assert "lockout.locked_until > statement_timestamp()" in check_function
    assert (
        "REVOKE ALL ON FUNCTION public.is_account_login_locked(text, text)\n"
        "    FROM PUBLIC, anon, authenticated;"
    ) in sql
    assert (
        "GRANT EXECUTE ON FUNCTION public.is_account_login_locked(text, text)\n"
        "    TO service_role;"
    ) in sql


def test_legacy_production_lockout_file_fails_closed_and_points_to_deployment() -> None:
    sql = PRODUCTION_SQL.read_text(encoding="utf-8")

    assert "RAISE EXCEPTION" in sql
    assert (
        "supabase/migrations/20261230000000_secure_client_scoped_login_lockout.sql"
    ) in sql
    assert "supabase/functions/login-lockout/index.ts" in sql
    assert "CREATE TABLE" not in sql.upper()
    assert "CREATE OR REPLACE FUNCTION" not in sql.upper()
    assert "qkxndanevpgpednluixv" not in sql


def test_lockout_edge_function_hides_status_and_derives_client_fingerprint() -> None:
    source = EDGE_FUNCTION.read_text(encoding="utf-8")

    assert 'request.headers.get("x-forwarded-for")' in source
    assert "encoder.encode(`${email}\\0${ip}`)" in source
    assert 'env.get("LOGIN_LOCKOUT_HMAC_SECRET")' in source
    assert 'env.get("SUPABASE_SERVICE_ROLE_KEY")' in source
    assert "auth/v1/user" in source
    assert 'status: "recorded"' in source
    assert 'status: "failed"' in source
    assert "is_locked" not in source
    assert "retry_after_seconds" not in source
