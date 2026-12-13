from __future__ import annotations

from types import SimpleNamespace

import pytest

from services.buyer_portal import resource_service


class FakeQuery:
    def __init__(self, data) -> None:
        self.data = data
        self.operations = []

    def select(self, columns: str):
        self.operations.append(("select", columns))
        return self

    def eq(self, column: str, value):
        self.operations.append(("eq", column, value))
        return self

    def is_(self, column: str, value: str):
        self.operations.append(("is", column, value))
        return self

    def update(self, values: dict):
        self.operations.append(("update", values))
        return self

    def maybe_single(self):
        self.operations.append(("maybe_single",))
        return self

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeRpc:
    def __init__(self, *, allowed: bool = True) -> None:
        self.allowed = allowed
        self.rpc_calls = []
        self.functions = SimpleNamespace(
            invoke=lambda *_args, **_kwargs: {"status": "success"}
        )

    def rpc(self, name: str, arguments=None):
        self.rpc_calls.append((name, arguments))

        class FakeRpcQuery:
            def execute(inner_self):
                if name == "has_permission":
                    return SimpleNamespace(data=self.allowed)
                if name == "deactivate_own_buyer_profile":
                    return SimpleNamespace(data="profile-id")
                if name == "archive_buyer_offer":
                    return SimpleNamespace(data=arguments["target_offer_id"])
                raise AssertionError(f"Unexpected RPC {name!r}")

        return FakeRpcQuery()


class FakeSupabase(FakeRpc):
    def __init__(self, *, allowed: bool = True) -> None:
        super().__init__(allowed=allowed)
        self.profile_query = FakeQuery({"user_id": "user-id"})
        self.offer_query = FakeQuery({"id": "offer-id"})
        self.tables = []

    def table(self, name: str) -> FakeQuery:
        self.tables.append(name)
        return {
            "buyer_profiles": self.profile_query,
            "buyer_offers": self.offer_query,
        }[name]


def test_load_own_profile_requires_permission_and_scopes_to_user() -> None:
    from unittest.mock import patch

    supabase = FakeSupabase()

    with patch.object(resource_service, "contact_number_storage_available", return_value=False):
        profile = resource_service.load_own_profile(supabase, "user-id")

    assert profile == {"user_id": "user-id", "contact_number": ""}
    assert supabase.rpc_calls == [
        ("has_permission", {"target_permission_key": "buyer.profile:read_own"})
    ]
    assert ("eq", "user_id", "user-id") in supabase.profile_query.operations


def test_load_own_profile_continues_when_edge_contact_lookup_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(
        resource_service,
        "contact_number_storage_available",
        lambda: True,
    )

    def unavailable(_supabase):
        raise resource_service.EncryptionServiceUnavailable(
            "Edge Function unavailable."
        )

    monkeypatch.setattr(resource_service, "get_own_contact_number", unavailable)
    supabase = FakeSupabase()

    profile = resource_service.load_own_profile(supabase, "user-id")

    assert profile == {"user_id": "user-id", "contact_number": ""}
    assert "continuing without contact" in caplog.text


def test_update_own_profile_requires_permission_and_confirms_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    monkeypatch.setattr(
        resource_service,
        "contact_number_storage_available",
        lambda: False,
    )
    resource_service.update_own_profile(
        supabase,
        "user-id",
        business_name="Rice Mill",
        business_type="Mill",
        address="Town",
        contact_number="",
    )

    assert supabase.rpc_calls == [
        (
            "has_permission",
            {"target_permission_key": "buyer.profile:update_own"},
        )
    ]
    assert (
        "update",
        {
            "business_name": "Rice Mill",
            "business_type": "Mill",
            "address": "Town",
        },
    ) in supabase.profile_query.operations
    assert ("eq", "user_id", "user-id") in supabase.profile_query.operations


def test_update_own_profile_without_encryption_rejects_contact_without_plaintext_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("UMANI_ENCRYPTION_SERVICE_URL", raising=False)
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "false")
    supabase = FakeSupabase()

    with pytest.raises(
        resource_service.EncryptionServiceUnavailable,
        match="was not saved",
    ):
        resource_service.update_own_profile(
            supabase,
            "user-id",
            business_name="Rice Mill",
            business_type="Mill",
            address="Town",
            contact_number="09170000000",
        )

    assert not any(
        operation[0] == "update"
        and "contact_number" in operation[1]
        for operation in supabase.profile_query.operations
    )


def test_load_current_offer_excludes_archived_records() -> None:
    supabase = FakeSupabase()

    offer = resource_service.load_current_offer(supabase, "profile-id")

    assert offer == {"id": "offer-id"}
    assert supabase.rpc_calls == [
        ("has_permission", {"target_permission_key": "buyer.offer:read_own"})
    ]
    assert ("eq", "buyer_id", "profile-id") in supabase.offer_query.operations
    assert ("eq", "is_current", True) in supabase.offer_query.operations
    assert ("is", "archived_at", "null") in supabase.offer_query.operations


def test_buyer_deactivation_and_offer_archive_use_trusted_rpcs() -> None:
    supabase = FakeSupabase()

    assert resource_service.deactivate_own_profile(supabase) == "profile-id"
    assert resource_service.archive_own_offer(supabase, "offer-id") == "offer-id"
    assert supabase.rpc_calls == [
        (
            "has_permission",
            {"target_permission_key": "buyer.profile:delete_own"},
        ),
        ("deactivate_own_buyer_profile", None),
        (
            "has_permission",
            {"target_permission_key": "buyer.offer:delete_own"},
        ),
        ("archive_buyer_offer", {"target_offer_id": "offer-id"}),
    ]


def test_denied_permission_prevents_profile_mutation() -> None:
    supabase = FakeSupabase(allowed=False)

    with pytest.raises(PermissionError, match="not permitted"):
        resource_service.update_own_profile(
            supabase,
            "user-id",
            business_name="Rice Mill",
            business_type="Mill",
            address="Town",
            contact_number="09170000000",
        )

    assert supabase.tables == []
    assert supabase.rpc_calls == [
        (
            "has_permission",
            {"target_permission_key": "buyer.profile:update_own"},
        ),
        (
            "has_permission",
            {"target_permission_key": "buyer.profile.update_own"},
        ),
    ]
