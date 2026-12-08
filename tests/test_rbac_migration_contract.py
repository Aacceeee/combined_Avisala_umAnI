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
