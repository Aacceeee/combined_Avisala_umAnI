from __future__ import annotations

import pytest

import services.encryption_client
import services.encryption_service
import services.encryption_service as encryption_service
import data.supabase_client
import data.supabase_client as supabase_client


@pytest.fixture(autouse=True)
def configure_edge_function(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "development")
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_URL",
        "https://project.supabase.co",
    )
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_PUBLISHABLE_KEY",
        "publishable-test-key",
    )
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_ENVIRONMENT", "development")
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "publishable-test-key")


class FakeFunctions:
    def __init__(self, response: dict | None = None) -> None:
        self.response = response or {"status": "success"}
        self.calls = []

    def invoke(self, name: str, options: dict) -> dict:
        self.calls.append((name, options))
        return self.response


class FakeSupabase:
    def __init__(self, response: dict | None = None) -> None:
        self.functions = FakeFunctions(response)


def test_contact_protection_uses_supabase_configuration_not_render(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "publishable-test-key")
    monkeypatch.delenv("UMANI_ENCRYPTION_SERVICE_URL", raising=False)

    assert services.encryption_client.encryption_service_configured()
    services.encryption_client.ensure_encryption_service_available()


def test_contact_protection_requires_supabase_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "false")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setattr(supabase_client, "SUPABASE_URL", None)
    monkeypatch.setattr(supabase_client, "SUPABASE_PUBLISHABLE_KEY", None)

    assert not services.encryption_client.encryption_service_configured()
    with pytest.raises(
        services.encryption_client.EncryptionServiceUnavailable,
        match="not configured",
    ):
        services.encryption_client.ensure_encryption_service_available()


def test_contact_protection_uses_staging_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "staging")
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_STAGING_URL",
        "https://staging.supabase.co",
    )
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_STAGING_PUBLISHABLE_KEY",
        "staging-publishable-key",
    )
    monkeypatch.setenv("SUPABASE_ENVIRONMENT", "staging")
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_URL", "https://production.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "production-publishable-key")
    monkeypatch.setenv("SUPABASE_STAGING_URL", "https://staging.supabase.co")
    monkeypatch.setenv(
        "SUPABASE_STAGING_PUBLISHABLE_KEY",
        "staging-publishable-key",
    )

    assert services.encryption_client.encryption_service_configured()
    assert data.supabase_client._supabase_credentials() == (
        "https://staging.supabase.co",
        "staging-publishable-key",
    )


def test_get_own_contact_invokes_authenticated_edge_function() -> None:
    supabase = FakeSupabase(
        {"status": "success", "contact_number": "+639171234567"}
    )

    contact_number = services.encryption_client.get_own_contact_number(supabase)

    assert contact_number == "+639171234567"
    assert supabase.functions.calls == [
        (
            "buyer-contact-protection",
            {
                "body": {"action": "get_own"},
                "responseType": "json",
            },
        )
    ]


def test_update_own_contact_only_sends_to_edge_function() -> None:
    supabase = FakeSupabase()

    services.encryption_client.update_own_contact_number(supabase, "+639171234567")

    assert supabase.functions.calls[0][1]["body"] == {
        "action": "update_own",
        "contact_number": "+639171234567",
    }


def test_authorized_contact_operations_use_buyer_profile_id() -> None:
    supabase = FakeSupabase(
        {"status": "success", "contact_number": "+639171234567"}
    )

    assert (
        services.encryption_client.get_authorized_contact_number(
            supabase,
            "buyer-profile-id",
        )
        == "+639171234567"
    )
    services.encryption_client.update_authorized_contact_number(
        supabase,
        "buyer-profile-id",
        "+639171234567",
    )

    assert [call[1]["body"] for call in supabase.functions.calls] == [
        {
            "action": "get_authorized",
            "buyer_profile_id": "buyer-profile-id",
        },
        {
            "action": "update_authorized",
            "buyer_profile_id": "buyer-profile-id",
            "contact_number": "+639171234567",
        },
    ]


def test_submit_offer_with_contact_requires_success_and_offer_id() -> None:
    supabase = FakeSupabase(
        {"status": "success", "offer_id": "new-offer-id"}
    )

    offer_id = services.encryption_client.submit_buyer_offer_with_contact(
        supabase,
        price=23.75,
        max_quantity=2500,
        payment_method="Bank transfer",
        requirements="Clean and dry palay",
        contact_number="+639171234567",
    )

    assert offer_id == "new-offer-id"
    assert supabase.functions.calls[0][1]["body"] == {
        "action": "submit_offer",
        "new_price": 23.75,
        "new_max_quantity": 2500,
        "new_payment_method": "Bank transfer",
        "new_requirements": "Clean and dry palay",
        "contact_number": "+639171234567",
    }


def test_edge_function_failure_is_not_reported_as_success() -> None:
    supabase = FakeSupabase(
        {"status": "failed", "message": "Secure contact storage is unavailable."}
    )

    with pytest.raises(
        services.encryption_client.EncryptionServiceUnavailable,
        match="Secure contact storage is unavailable",
    ):
        services.encryption_client.get_own_contact_number(supabase)


def test_legacy_encryption_service_uses_render_host_and_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server_arguments = []

    class FakeServer:
        def __init__(self, address, handler) -> None:
            server_arguments.append((address, handler))

        def serve_forever(self) -> None:
            pass

    monkeypatch.setattr(
        encryption_service,
        "EncryptionService",
        lambda: object(),
    )
    monkeypatch.setattr(encryption_service, "ThreadingHTTPServer", FakeServer)
    monkeypatch.setenv("UMANI_ENCRYPTION_SERVICE_HOST", "0.0.0.0")
    monkeypatch.setenv("UMANI_ENCRYPTION_SERVICE_PORT", "8766")
    monkeypatch.setenv("PORT", "10000")

    services.encryption_service.main()

    assert server_arguments == [
        (("0.0.0.0", 10000), services.encryption_service.EncryptionRequestHandler)
    ]
