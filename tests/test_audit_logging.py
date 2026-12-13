from __future__ import annotations

from types import SimpleNamespace

import pytest

from security.audit_logging import (
    PermissionDeniedError,
    require_permission,
)


class FakeSupabase:
    def __init__(self, permissions: dict[str, bool]) -> None:
        self.permissions = permissions
        self.permission_checks: list[str] = []
        self.denial_audits: list[dict[str, object]] = []
        self.functions = SimpleNamespace(invoke=self._invoke)

    def rpc(self, _function_name: str, arguments: dict[str, str]):
        permission = arguments["target_permission_key"]
        self.permission_checks.append(permission)
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(
                data=self.permissions.get(permission, False)
            )
        )

    def _invoke(self, _function_name: str, arguments: dict[str, object]):
        self.denial_audits.append(arguments)
        return {"status": "success"}


def test_require_permission_accepts_legacy_dot_permission_key() -> None:
    supabase = FakeSupabase({"farmer.comparison.create_own": True})

    require_permission(supabase, "farmer.comparison:create_own")

    assert supabase.permission_checks == [
        "farmer.comparison:create_own",
        "farmer.comparison.create_own",
    ]
    assert supabase.denial_audits == []


def test_require_permission_prefers_current_permission_key() -> None:
    supabase = FakeSupabase({"farmer.comparison:create_own": True})

    require_permission(supabase, "farmer.comparison:create_own")

    assert supabase.permission_checks == ["farmer.comparison:create_own"]
    assert supabase.denial_audits == []


def test_require_permission_denies_when_both_key_formats_are_denied() -> None:
    supabase = FakeSupabase({})

    with pytest.raises(PermissionDeniedError):
        require_permission(supabase, "farmer.comparison:create_own")

    assert supabase.permission_checks == [
        "farmer.comparison:create_own",
        "farmer.comparison.create_own",
    ]
    assert len(supabase.denial_audits) == 1
