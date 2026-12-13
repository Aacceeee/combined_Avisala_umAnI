from __future__ import annotations

from pathlib import Path
import re

import pytest


MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261210000000_add_rbac_g1_g4.sql"
)
G5_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261211000000_implement_rbac_g5_g7.sql"
)
BUYER_GEOCODING_STATUS_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261224000000_return_buyer_geocoding_status.sql"
)
G3_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261212000000_implement_g3_session_management.sql"
)
USER_ACCESS_VERIFICATION_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261214000000_add_buyer_verification_to_user_access.sql"
)
S4S5_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261215000000_implement_s4_s5_resource_crud.sql"
)
BUYER_PERMISSION_HOTFIX = (
    Path(__file__).resolve().parents[1]
    / "production_buyer_permission_hotfix.sql"
)
ACCOUNT_LOGIN_LOCKOUT = (
    Path(__file__).resolve().parents[1]
    / "production_account_login_lockout.sql"
)
AUDIT_REDACTION_FIX = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261219000000_fix_legacy_audit_redaction_json.sql"
)


def test_migration_seeds_four_roles_and_at_least_twelve_permissions() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    role_seed = sql.split("INSERT INTO public.roles", 1)[1].split(
        "ON CONFLICT", 1
    )[0]
    permission_seed = sql.split("INSERT INTO public.permissions", 1)[1].split(
        "ON CONFLICT", 1
    )[0]

    roles = set(re.findall(r"\('([^']+)',\s*'[^']+'", role_seed))
    permissions = set(
        re.findall(r"\('([^']+)',\s*'[^']+'\)", permission_seed)
    )

    assert roles == {"farmer", "buyer", "admin", "auditor"}
    assert len(permissions) >= 12
    assert {
        "audit.farmer_records.read",
        "audit.buyer_records.read",
        "audit.buyer_offers.read",
        "audit.comparisons.read",
        "audit.logs.read",
    }.issubset(permissions)


def test_auditor_role_has_only_read_permissions_and_database_write_guards() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    role_permissions = sql.split("INSERT INTO public.role_permissions", 1)[1].split(
        "ON CONFLICT", 1
    )[0]
    auditor_permissions = re.findall(
        r"\('auditor',\s*'([^']+)'\)", role_permissions
    )

    assert auditor_permissions
    assert all(permission.endswith(".read") for permission in auditor_permissions)
    assert "public.has_permission(required_permission)" in sql
    assert "public.has_role('auditor')" in sql
    assert "rbac_auditor_no_insert" in sql
    assert "rbac_auditor_no_update" in sql
    assert "rbac_auditor_no_delete" in sql
    assert "public.enforce_rbac_mutation()" in sql


def test_pending_auditor_migration_keeps_requests_profileless_until_approval() -> None:
    sql = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "migrations"
        / "20261228000000_add_pending_auditor_registration.sql"
    ).read_text(encoding="utf-8")
    signup_handler = _function_definition(sql, "handle_new_user")
    access_status = _function_definition(sql, "current_user_access_status")
    approval = _function_definition(sql, "admin_approve_auditor_request")
    request_branch_match = re.search(
        r"(IF selected_role = 'auditor_request' THEN.*?RETURN NEW;\s*END IF;)",
        signup_handler,
        re.DOTALL,
    )
    assert request_branch_match is not None
    request_branch = request_branch_match.group(1)

    assert "auditor_access_requests" in signup_handler
    assert "INSERT INTO public.auditor_access_requests" in request_branch
    assert "INSERT INTO public.profiles" not in request_branch
    assert "RETURN NEW;" in request_branch
    assert "auditor_pending" in access_status
    assert "INSERT INTO public.profiles" in approval
    assert "public.admin_assign_user_role(target_user_id, 'auditor')" in approval
    assert "email_confirmed_at" in approval
    assert "GRANT EXECUTE ON FUNCTION public.admin_approve_auditor_request(uuid)" in sql


def test_admin_auditor_accounts_use_requests_instead_of_invitations() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "admin-user-management"
        / "index.ts"
    ).read_text(encoding="utf-8")

    assert 'if (role === "auditor")' in source
    assert "Auditor access must be requested through public registration." in source


def test_auditor_approval_uses_a_scoped_mutation_guard_exception() -> None:
    sql = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "migrations"
        / "20261229000000_allow_scoped_auditor_approval.sql"
    ).read_text(encoding="utf-8")
    mutation_guard = _function_definition(sql, "enforce_rbac_mutation")
    role_sync = _function_definition(sql, "sync_profile_role_to_user_roles")
    approval = _function_definition(sql, "admin_approve_auditor_request")

    assert "umani.auditor_approval_user_id" in mutation_guard
    assert "admin.roles:assign" in mutation_guard
    assert "request.status = 'pending'" in mutation_guard
    assert "account.email_confirmed_at IS NOT NULL" in mutation_guard
    assert "COALESCE(" in mutation_guard
    scoped_role_sync = role_sync.index(
        "current_setting('umani.auditor_approval_user_id', true)"
    )
    profile_role_assignment = role_sync.index(
        "INSERT INTO public.user_roles"
    )
    assert scoped_role_sync < profile_role_assignment
    assert "RETURN NEW;" in role_sync[scoped_role_sync:profile_role_assignment]
    assert "pg_catalog.set_config(" in approval
    assert approval.index("pg_catalog.set_config(") < approval.index(
        "INSERT INTO public.profiles"
    )
    assert "PERFORM public.admin_assign_user_role(target_user_id, 'auditor')" in approval


def test_auditor_record_projection_omits_unapproved_confidential_fields() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    reader = _function_definition(sql, "auditor_read_records")

    assert "SECURITY DEFINER" in reader
    assert "public.has_active_account()" in reader
    assert "public.has_permission(required_permission)" in reader
    assert "public.redact_legacy_audit_json(al.old_values)" in reader
    assert "public.redact_legacy_audit_json(al.new_values)" in reader

    confidential_fields = {
        "'phone_number'",
        "'location'",
        "'address'",
        "'contact_number'",
        "'rejection_reason'",
        "'buying_price_per_kg'",
        "'max_accepted_quantity_kg'",
        "'payment_method'",
        "'requirements'",
        "'status_note'",
        "'distance_km'",
        "'origin_latitude'",
        "'origin_longitude'",
        "'buyer_results'",
    }
    assert confidential_fields.isdisjoint(
        re.findall(r"'[^']+'", reader)
    )

    assert "'business_name', bp.business_name" in reader
    assert "'verification_status', bp.verification_status" in reader
    assert "'submitted_at', bo.submitted_at" in reader
    assert "'quantity_kg', c.quantity_kg" in reader
    assert "'rank', cr.rank" in reader


def test_audit_redaction_fix_encodes_redaction_marker_as_json_string() -> None:
    sql = AUDIT_REDACTION_FIX.read_text(encoding="utf-8")
    function = _function_definition(sql, "redact_legacy_audit_json")

    assert "THEN to_jsonb('[REDACTED]'::text)" in function
    assert "THEN '[REDACTED]'" not in function


def test_g1_rbac_backfill_fails_closed_for_unmapped_existing_profiles() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    assert "LEFT JOIN auth.users account ON account.id = p.id" in sql
    assert "WHERE account.id IS NULL" in sql
    assert "Every existing profile role must match a seeded RBAC role" in sql
    assert "FROM PUBLIC, anon, authenticated;" in sql
    assert (
        "REVOKE ALL ON TABLE public.audit_logs "
        "FROM PUBLIC, anon, authenticated;" in sql
    )


def test_g1_preflight_qualifies_information_schema_columns() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    preflight = sql.split("ALTER TABLE public.profiles", 1)[0]

    assert preflight.count(
        "FROM information_schema.columns AS cols"
    ) == 3
    assert "GROUP BY cols.table_schema, cols.table_name" in preflight
    assert re.search(
        r"(?m)^\s*(?:WHERE|AND|GROUP BY)\s+"
        r"(?:table_schema|table_name|column_name)\b",
        preflight,
    ) is None


def test_buyer_permission_hotfix_is_retired_in_favor_of_migration() -> None:
    retired_sql = BUYER_PERMISSION_HOTFIX.read_text(encoding="utf-8")
    migration_sql = S4S5_MIGRATION.read_text(encoding="utf-8")
    function = _function_definition(migration_sql, "has_permission")

    assert "RAISE EXCEPTION" in retired_sql
    assert "qkxndanevpgpednluixv" not in retired_sql
    assert "buyer.offer:create_own" in migration_sql
    assert "strpos(canonical_permission, ':') = 0" in function
    assert "public.has_active_account()" in function
    assert "public.has_recent_password_authentication()" in function
    assert "'admin.buyer_verification:review'" in function


def test_account_login_lockout_uses_server_side_client_scoped_migration() -> None:
    sql = ACCOUNT_LOGIN_LOCKOUT.read_text(encoding="utf-8")
    migration = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "migrations"
        / "20261230000000_secure_client_scoped_login_lockout.sql"
    ).read_text(encoding="utf-8")

    assert "RAISE EXCEPTION" in sql
    assert "qkxndanevpgpednluixv" not in sql
    assert "PRIMARY KEY (user_id, client_fingerprint)" in migration
    assert "failed_attempts BETWEEN 1 AND 5" in migration
    assert "interval '15 minutes'" in migration
    assert "ENABLE ROW LEVEL SECURITY" in migration
    assert "DROP FUNCTION IF EXISTS public.login_lock_status(text)" in migration
    assert (
        "REVOKE ALL ON FUNCTION public.record_account_login_failure(text, text)\n"
        "    FROM PUBLIC, anon, authenticated;" in migration
    )
    assert (
        "GRANT EXECUTE ON FUNCTION public.record_account_login_failure(text, text)\n"
        "    TO service_role;" in migration
    )
    assert (
        "REVOKE ALL ON FUNCTION public.clear_login_lockout(uuid, text)\n"
        "    FROM PUBLIC, anon, authenticated;" in migration
    )
    assert (
        "GRANT EXECUTE ON FUNCTION public.clear_login_lockout(uuid, text)\n"
        "    TO service_role;" in migration
    )
    clear_validation = _function_definition(
        migration, "validate_login_lockout_clear"
    )
    access_status = _function_definition(
        migration, "current_user_access_status"
    )
    assert "has_recent_password_authentication(300)" in clear_validation
    assert "account_login_lockouts" not in access_status


def _migration_text() -> str:
    return MIGRATION.read_text(encoding="utf-8") + "\n" + G5_MIGRATION.read_text(
        encoding="utf-8"
    )


def _role_permission_matrix() -> dict[str, set[str]]:
    matrix = {"farmer": set(), "buyer": set(), "admin": set(), "auditor": set()}
    for sql in (
        MIGRATION.read_text(encoding="utf-8"),
        G5_MIGRATION.read_text(encoding="utf-8"),
    ):
        for section in sql.split("INSERT INTO public.role_permissions")[1:]:
            values = section.split("ON CONFLICT", 1)[0]
            for role, permission in re.findall(
                r"\('([^']+)',\s*'([^']+)'\)", values
            ):
                matrix[role].add(permission)
    return matrix


def _function_definition(sql: str, function_name: str) -> str:
    match = re.search(
        rf"CREATE OR REPLACE FUNCTION public\.{re.escape(function_name)}\b"
        rf".*?\n\$\$;",
        sql,
        re.DOTALL,
    )
    assert match is not None, f"Missing database function {function_name}"
    return match.group(0)


def test_g5_g8_role_permission_matrix_covers_every_role_and_permission() -> None:
    expected = {
        "farmer": {
            "farmer.profile.create_own",
            "farmer.profile.read_own",
            "farmer.profile.update_own",
            "farmer.comparison.create_own",
            "farmer.comparison.read_own",
            "farmer.comparison.delete_own",
            "marketplace.buyer.read",
            "marketplace.offer.read",
            "account.profile.read_own",
        },
        "buyer": {
            "buyer.profile.create_own",
            "buyer.profile.read_own",
            "buyer.profile.update_own",
            "buyer.offer.read_own",
            "buyer.offer.submit_own",
            "buyer.offer.update_own",
            "account.profile.read_own",
        },
        "admin": {
            "admin.buyer_records.read",
            "admin.buyer_records.update",
            "admin.buyer_accounts.activate",
            "admin.buyer_verification.review",
            "admin.buyer_offers.read",
            "admin.buyer_offers.review",
            "admin.user_profiles.read",
            "admin.farmer_records.read",
            "admin.comparisons.read",
            "admin.users.read",
            "admin.users.create",
            "admin.users.set_active",
            "admin.users.reset_password",
            "admin.roles.assign",
            "admin.roles.revoke",
            "account.profile.read_own",
        },
        "auditor": {
            "audit.farmer_records.read",
            "audit.buyer_records.read",
            "audit.buyer_offers.read",
            "audit.comparisons.read",
            "audit.logs.read",
            "account.profile.read_own",
        },
    }

    assert _role_permission_matrix() == expected


def test_g5_database_permission_check_is_active_aware_and_deny_by_default() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    function = _function_definition(sql, "has_permission")

    assert "auth.uid() IS NOT NULL" in function
    assert "public.has_active_account()" in function
    assert "JOIN public.permissions" in function
    assert "p.permission_key = target_permission_key" in function
    assert "EXISTS (" in function


def test_g3_logout_revokes_the_signed_current_session_until_jwt_expiry() -> None:
    sql = G3_MIGRATION.read_text(encoding="utf-8")
    revoke_function = _function_definition(sql, "revoke_current_auth_session")
    active_function = _function_definition(sql, "has_active_account")

    assert "auth.uid()" in revoke_function
    assert "auth.jwt()" in revoke_function
    assert "session_id" in revoke_function
    assert "->> 'exp'" in revoke_function
    assert "INSERT INTO public.revoked_auth_sessions" in revoke_function
    assert "revoke_current_auth_session() TO authenticated" in sql
    assert "REVOKE ALL ON TABLE public.revoked_auth_sessions" in sql

    assert "public.current_user_access_status()" in active_function
    assert "public.revoked_auth_sessions" in active_function
    assert "revoked.user_id = auth.uid()" in active_function
    assert "revoked.session_id = auth.jwt() ->> 'session_id'" in active_function
    assert "revoked.expires_at > statement_timestamp()" in active_function


def test_g3_current_account_status_and_permissions_come_from_database() -> None:
    g1_g4_sql = MIGRATION.read_text(encoding="utf-8")
    g5_sql = G5_MIGRATION.read_text(encoding="utf-8")
    access_status = _function_definition(
        g1_g4_sql,
        "current_user_access_status",
    )
    permission_check = _function_definition(g5_sql, "has_permission")
    edge_helper = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "_shared"
        / "rbac.ts"
    ).read_text(encoding="utf-8")

    assert "FROM public.user_roles ur" in access_status
    assert "JOIN public.profiles p" in access_status
    assert "profile_is_active" in access_status
    assert "FROM public.buyer_profiles bp" in access_status
    assert "bp.is_active IS TRUE" in access_status
    assert "FROM public.user_roles ur" in permission_check
    assert "JOIN public.role_permissions rp" in permission_check
    assert "JOIN public.permissions p" in permission_check
    assert "auth.jwt() ->> 'role'" not in permission_check
    assert "app_metadata" not in permission_check
    assert 'ctx.supabase.rpc("has_permission"' in edge_helper


def test_sensitive_database_permissions_require_recent_password_authentication() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    auth_check = _function_definition(sql, "has_recent_password_authentication")
    permission_check = _function_definition(sql, "has_permission")

    assert "auth.jwt() -> 'amr'" in auth_check
    assert "method" in auth_check
    assert "timestamp" in auth_check
    assert "max_age_seconds integer DEFAULT 300" in auth_check
    for permission in (
        "admin.buyer_verification.review",
        "admin.buyer_accounts.activate",
        "admin.buyer_offers.review",
        "admin.buyer_records.update",
        "admin.users.create",
        "admin.users.set_active",
        "admin.roles.assign",
        "admin.roles.revoke",
    ):
        assert permission in permission_check
    assert "public.has_recent_password_authentication()" in permission_check


@pytest.mark.parametrize(
    ("function_name", "permission"),
    [
        ("admin_list_buyers", "admin.buyer_records.read"),
        ("admin_review_buyer", "admin.buyer_verification.review"),
        ("admin_set_buyer_active", "admin.buyer_accounts.activate"),
        ("admin_review_offer", "admin.buyer_offers.review"),
        ("submit_buyer_offer", "buyer.offer.submit_own"),
    ],
)
def test_direct_rpc_contracts_enforce_the_expected_permission(
    function_name: str,
    permission: str,
) -> None:
    function = _function_definition(
        G5_MIGRATION.read_text(encoding="utf-8"),
        function_name,
    )

    assert "SECURITY DEFINER" in function
    assert "SET search_path = ''" in function
    assert "public.has_permission" in function
    assert permission in function
    assert "USING ERRCODE = '42501'" in function


def test_offer_review_status_contract_does_not_add_rejected_to_live_rpc() -> None:
    function = _function_definition(
        G5_MIGRATION.read_text(encoding="utf-8"),
        "admin_review_offer",
    )

    assert "new_status NOT IN ('Verified', 'Needs Confirmation')" in function
    assert "'Rejected'" not in function


def test_admin_read_and_farmer_comparison_delete_policies_are_preserved() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")

    assert "rbac_admin_profiles_access" in sql
    assert "rbac_admin_farmer_profiles_access" in sql
    assert "rbac_admin_buyer_profiles_access" in sql
    assert "rbac_admin_buyer_offers_access" in sql
    assert "rbac_admin_comparison_results_access" in sql
    assert "rbac_admin_comparisons_access" in sql
    assert "public.has_permission('farmer.comparison.delete_own')" in sql
    assert "before_row ->> 'farmer_id' = auth.uid()::text" in sql


def test_g5_admin_policies_are_safe_to_reapply() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    policies = (
        ("rbac_admin_profiles_access", "public.profiles"),
        ("rbac_admin_farmer_profiles_access", "public.farmer_profiles"),
        ("rbac_admin_buyer_profiles_access", "public.buyer_profiles"),
        ("rbac_admin_buyer_offers_access", "public.buyer_offers"),
        ("rbac_admin_comparison_results_access", "public.comparison_results"),
        ("rbac_admin_comparisons_access", "public.comparisons"),
    )

    for policy, table in policies:
        drop = f"DROP POLICY IF EXISTS {policy} ON {table}"
        if table == "public.comparison_results":
            drop = f"DROP POLICY IF EXISTS {policy}"
        assert drop in sql
        assert sql.index(drop) < sql.index(f"CREATE POLICY {policy}")


def test_g5_exposes_sensitive_rpcs_only_to_authenticated_role() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    signatures = (
        ("admin_list_buyers", "()"),
        ("admin_review_buyer", "(uuid, text, text)"),
        ("admin_set_buyer_active", "(uuid, boolean)"),
        ("admin_review_offer", "(uuid, text, text)"),
        ("submit_buyer_offer", "(numeric, numeric, text, text)"),
    )

    for name, signature in signatures:
        revoke = f"REVOKE ALL ON FUNCTION public.{name}{signature}"
        grant = f"GRANT EXECUTE ON FUNCTION public.{name}{signature} TO authenticated"
        assert revoke in sql
        assert sql.index(revoke) < sql.index(grant)


def test_admin_buyer_list_returns_saved_geocoding_status() -> None:
    sql = BUYER_GEOCODING_STATUS_MIGRATION.read_text(encoding="utf-8")

    assert "DROP FUNCTION public.admin_list_buyers();" in sql
    assert "geocoding_status text" in sql
    assert "bp.geocoding_status" in sql
    assert "REVOKE ALL ON FUNCTION public.admin_list_buyers() FROM PUBLIC, anon" in sql
    assert "GRANT EXECUTE ON FUNCTION public.admin_list_buyers() TO authenticated" in sql


def test_g5_and_g3_order_guards_require_prior_migrations() -> None:
    g5_sql = G5_MIGRATION.read_text(encoding="utf-8")
    g3_sql = G3_MIGRATION.read_text(encoding="utf-8")

    assert "to_regprocedure('public.has_role(text)')" in g5_sql
    assert "to_regprocedure('public.current_user_access_status()')" in g5_sql
    assert "to_regprocedure('public.record_login_success()')" in g3_sql
    assert "to_regprocedure('public.record_login_failure(text)')" in g3_sql


def test_user_management_guards_self_escalation_and_last_active_admin() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    for name, permission in (
        ("admin_set_initial_user_role", "admin.users.create"),
        ("admin_set_user_active", "admin.users.set_active"),
        ("admin_assign_user_role", "admin.roles.assign"),
        ("admin_revoke_user_role", "admin.roles.revoke"),
    ):
        function = _function_definition(sql, name)
        assert permission in function
        assert "auth.uid() IS NULL" in function
    assert "target_user_id = auth.uid()" in sql
    assert "The last active Admin cannot be deactivated." in sql
    assert "The last active Admin cannot be demoted." in sql
    assert "The last active Admin role cannot be revoked." in sql
    assert "FOR UPDATE" in sql


def test_admin_account_lifecycle_and_role_changes_are_server_guarded() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    listed_access = _function_definition(sql, "admin_list_user_access")
    initial_role = _function_definition(sql, "admin_set_initial_user_role")
    account_status = _function_definition(sql, "admin_set_user_active")
    assign_role = _function_definition(sql, "admin_assign_user_role")
    revoke_role = _function_definition(sql, "admin_revoke_user_role")

    assert "public.has_permission('admin.users.read')" in listed_access
    assert "LEFT JOIN public.user_roles ur ON ur.user_id = p.id" in listed_access
    assert "array_agg(ur.role_key ORDER BY ur.role_key)" in listed_access
    assert "target_user_id = auth.uid()" in initial_role
    assert "target_role_key NOT IN ('farmer', 'buyer', 'admin', 'auditor')" in initial_role
    assert "DELETE FROM public.user_roles" in initial_role
    assert "INSERT INTO public.user_roles" in initial_role

    assert "FOR UPDATE" in account_status
    assert "UPDATE public.buyer_profiles" in account_status
    assert "UPDATE public.profiles" in account_status
    assert "The last active Admin cannot be deactivated." in account_status

    for role_function in (assign_role, revoke_role):
        assert "target_user_id = auth.uid()" in role_function
        assert "PERFORM 1 FROM public.roles WHERE role_key = 'admin' FOR UPDATE" in role_function
        assert "The last active Admin" in role_function
    assert "NOT EXISTS (" in assign_role
    assert "public.roles r WHERE r.role_key = target_role_key" in assign_role
    assert "DELETE FROM public.user_roles" in assign_role
    assert "INSERT INTO public.user_roles" in assign_role
    assert "DELETE FROM public.user_roles" in revoke_role


def test_user_access_verification_status_stays_permission_gated() -> None:
    sql = USER_ACCESS_VERIFICATION_MIGRATION.read_text(encoding="utf-8")

    assert "public.has_permission('admin.users.read')" in sql
    assert "buyer.verification_status::text" in sql
    assert "buyer_role.role_key = 'buyer'" in sql
    assert "GRANT EXECUTE ON FUNCTION public.admin_list_user_access() TO authenticated" in sql
    assert "REVOKE ALL ON FUNCTION public.admin_list_user_access() FROM PUBLIC, anon" in sql


def test_signup_restrictions_remain_farmer_and_buyer_only() -> None:
    g5 = G5_MIGRATION.read_text(encoding="utf-8")
    edge = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "admin-user-management"
        / "index.ts"
    ).read_text(encoding="utf-8")

    assert "handle_new_user" not in g5
    normalized_edge = " ".join(edge.split())
    assert (
        'const signupRole = role === "admin" || role === "auditor" ? "farmer" : role;'
        in normalized_edge
    )
    assert "inviteUserByEmail" in edge


def test_audit_schema_redacts_credentials_and_records_all_protected_tables() -> None:
    sql = G5_MIGRATION.read_text(encoding="utf-8")
    audit = _function_definition(sql, "redact_audit_json")

    for protected_key in (
        "'password'",
        "'access_token'",
        "'refresh_token'",
        "'credential'",
        "'secret'",
        "'contact_number'",
        "'rejection_reason'",
        "'email'",
    ):
        assert protected_key in audit
    assert "record_login_success" in sql
    assert "record_login_failure" in sql
    assert "record_permission_denial" in sql
    assert "event_type IN (" in sql
    for table in (
        "profiles",
        "farmer_profiles",
        "buyer_profiles",
        "buyer_offers",
        "comparisons",
        "comparison_results",
        "user_roles",
    ):
        assert f"'{table}'" in sql


def test_s4_migration_uses_resource_action_keys_and_preserves_legacy_callers() -> None:
    sql = S4S5_MIGRATION.read_text(encoding="utf-8")
    permission_check = _function_definition(sql, "has_permission")
    assert "strpos(canonical_permission, ':') = 0" in permission_check
    assert "strpos(canonical_permission, '.') > 0" in permission_check
    assert re.search(r"\|\|\s*':'\s*\|\|", permission_check)

    expected_grants = {
        ("farmer", "farmer.comparison:update_own"),
        ("buyer", "buyer.profile:delete_own"),
        ("buyer", "buyer.offer:create_own"),
        ("buyer", "buyer.offer:update_own"),
        ("buyer", "buyer.offer:delete_own"),
    }
    role_grants = sql.split("INSERT INTO public.role_permissions")[2].split(
        "ON CONFLICT", 1
    )[0]
    grants = set(
        re.findall(
            r"\(\s*'([^']+)'\s*,\s*'([^']+)'\s*\)",
            role_grants,
        )
    )
    assert grants == expected_grants


def test_s4_requires_g1_g5_g3_and_restricts_direct_offer_rpcs() -> None:
    sql = S4S5_MIGRATION.read_text(encoding="utf-8")

    for prerequisite in (
        "public.audit_events",
        "public.revoked_auth_sessions",
        "public.record_login_success()",
        "public.record_login_failure(text)",
        "public.revoke_current_auth_session()",
    ):
        assert prerequisite in sql

    for function, signature in (
        ("submit_buyer_offer", "(numeric, numeric, text, text)"),
        ("admin_review_offer", "(uuid, text, text)"),
    ):
        assert (
            f"REVOKE ALL ON FUNCTION public.{function}{signature}\n"
            "    FROM PUBLIC, anon;" in sql
        )


def test_s5_resource_mutations_are_owned_and_non_destructive_where_required() -> None:
    sql = S4S5_MIGRATION.read_text(encoding="utf-8")
    update_comparison = _function_definition(sql, "update_farmer_comparison")
    delete_comparison = _function_definition(sql, "delete_farmer_comparison")
    deactivate_buyer = _function_definition(sql, "deactivate_own_buyer_profile")
    archive_offer = _function_definition(sql, "archive_buyer_offer")
    submit_offer = _function_definition(sql, "submit_buyer_offer")
    review_offer = _function_definition(sql, "admin_review_offer")

    assert "WHERE id = target_comparison_id" in update_comparison
    assert "AND farmer_id = auth.uid()" in update_comparison
    assert "farmer.comparison:update_own" in update_comparison
    assert "AND farmer_id = auth.uid()" in delete_comparison
    assert "farmer.comparison:delete_own" in delete_comparison
    assert "SET is_active = FALSE" in deactivate_buyer
    assert "buyer.profile:delete_own" in deactivate_buyer
    assert "SET archived_at = statement_timestamp()" in archive_offer
    assert "AND offer.is_current IS TRUE" in archive_offer
    assert "buyer.offer:delete_own" in archive_offer
    assert "buyer.offer:create_own" in submit_offer
    assert "buyer.offer:update_own" in submit_offer
    assert "NOT EXISTS (" in review_offer
    assert "profile.user_id = auth.uid()" in review_offer
    assert "pg_trigger_depth() > 1" in sql
    assert "archived_at IS NULL" in sql
    assert "public.has_role('auditor')" in sql


def test_permission_denial_edge_endpoint_accepts_canonical_keys_only_for_known_resources() -> None:
    endpoint = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "audit-permission-denial"
        / "index.ts"
    ).read_text(encoding="utf-8")

    assert "KNOWN_LEGACY_PERMISSIONS" in endpoint
    assert "toLegacyPermission(permission)" in endpoint
    assert 'permission.lastIndexOf(":")' in endpoint
    assert "buyer.profile.update_own" in endpoint


def test_protected_edge_functions_use_the_central_permission_gate() -> None:
    root = Path(__file__).resolve().parents[1] / "supabase" / "functions"
    required = {
        "admin-update-buyer": "admin.buyer_records.update",
        "admin-retry-buyer-geocoding": "admin.buyer_records.update",
        "geocode-buyer-address": "buyer.profile.update_own",
        "geocode-farmer-location": "farmer.profile.update_own",
    }

    for function, permission in required.items():
        source = (root / function / "index.ts").read_text(encoding="utf-8")
        assert 'from "../_shared/rbac.ts"' in source
        assert "checkPermission(" in source
        assert permission in source


def test_sensitive_edge_operations_require_recent_password_authentication() -> None:
    root = Path(__file__).resolve().parents[1] / "supabase" / "functions"
    for function in (
        "admin-update-buyer",
        "admin-retry-buyer-geocoding",
        "admin-user-management",
    ):
        source = (root / function / "index.ts").read_text(encoding="utf-8")
        assert "checkRecentPasswordAuthentication" in source
        assert "Please verify your identity again to continue." in source
    user_management = (
        root / "admin-user-management" / "index.ts"
    ).read_text(encoding="utf-8")
    assert 'if (action !== "list")' in user_management


def test_admin_user_management_checks_permissions_before_service_role_invite() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "admin-user-management"
        / "index.ts"
    ).read_text(encoding="utf-8")

    assert "checkPermission(" in source
    assert "inviteUserByEmail" in source
    assert source.index("permissionResult.status !== \"allowed\"") < source.index(
        "inviteUserByEmail"
    )
    assert "admin_set_initial_user_role" in source


def test_password_reset_requires_admin_permission_and_uses_supabase_auth() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "admin-user-management"
        / "index.ts"
    ).read_text(encoding="utf-8")

    assert 'reset_password: "admin.users.reset_password"' in source
    assert "checkRecentPasswordAuthentication(ctx)" in source
    assert "ctx.supabaseAdmin.auth.admin.getUserById" in source
    assert "ctx.supabase.auth.resetPasswordForEmail(" in source
    assert "redirectTo: PASSWORD_SETUP_REDIRECT" in source
    assert (
        'const PASSWORD_SETUP_REDIRECT =\n'
        '  "http://127.0.0.1:8765/auth/recovery";'
    ) in source
    assert source.index("permissionResult.status !== \"allowed\"") < source.index(
        "resetPasswordForEmail"
    )
    assert "password: targetEmail" not in source
    assert "updateUserById" not in source


def test_admin_invitation_uses_auth_invite_and_password_setup_redirect() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "admin-user-management"
        / "index.ts"
    ).read_text(encoding="utf-8")
    normalized = " ".join(source.split())

    assert "auth.admin.inviteUserByEmail(" in source
    assert "redirectTo: PASSWORD_SETUP_REDIRECT" in source
    assert (
        'const PASSWORD_SETUP_REDIRECT = "http://127.0.0.1:8765/auth/recovery";'
        in normalized
    )
    assert "if (invited.error || !invitedUserId)" in source
    assert "The account invitation could not be created." in source
    assert "The invitation request was accepted by Supabase Auth." in source
    login_source = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "views"
        / "admin_portal"
        / "login.py"
    ).read_text(encoding="utf-8")
    assert "Email delivery is not " in login_source
    assert "confirmed; the recipient must use the setup link" in login_source


def test_user_management_mutations_are_permission_gated_before_execution() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "functions"
        / "admin-user-management"
        / "index.ts"
    ).read_text(encoding="utf-8")

    for action, permission in (
        ("create", "admin.users.create"),
        ("set_active", "admin.users.set_active"),
        ("reset_password", "admin.users.reset_password"),
        ("assign_role", "admin.roles.assign"),
        ("revoke_role", "admin.roles.revoke"),
    ):
        assert f'{action}: "{permission}"' in source
    permission_denial = source.index('permissionResult.status !== "allowed"')
    for operation in (
        "inviteUserByEmail",
        "resetPasswordForEmail",
        "admin_set_user_active",
        "admin_assign_user_role",
        "admin_revoke_user_role",
    ):
        assert permission_denial < source.index(operation)
