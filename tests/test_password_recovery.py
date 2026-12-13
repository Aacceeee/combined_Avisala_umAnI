from __future__ import annotations

import json
import warnings
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from services.password_recovery import (
    INVALID_RECOVERY_MESSAGE,
    RECOVERY_CALLBACK_URL,
    LocalRecoveryCallbackServer,
    RecoveryFlowError,
    RecoverySessionManager,
)
import data.supabase_client
import data.supabase_client as supabase_client


class FakeAuth:
    def __init__(self) -> None:
        self.user = SimpleNamespace(id="user-1", email="person@example.com")
        self.set_session_calls = []
        self.update_calls = []
        self.session_error = None
        self.update_error = None

    def set_session(self, access_token: str, refresh_token: str):
        self.set_session_calls.append((access_token, refresh_token))
        if self.session_error is not None:
            raise self.session_error
        return SimpleNamespace(user=self.user)

    def update_user(self, attributes: dict[str, str]):
        self.update_calls.append(attributes)
        if self.update_error is not None:
            raise self.update_error
        return SimpleNamespace(user=self.user)


class FakeClient:
    def __init__(self) -> None:
        self.auth = FakeAuth()


def _manager(*, clock=lambda: 100.0, ttl_seconds=900):
    client = FakeClient()
    manager = RecoverySessionManager(
        lambda: client,
        clock=clock,
        ttl_seconds=ttl_seconds,
    )
    return manager, client


def _establish(manager: RecoverySessionManager) -> str:
    result = manager.establish(
        access_token="access-token",
        refresh_token="refresh-token",
        recovery_type="recovery",
    )
    return result["recovery_id"]


def _establish_invitation(manager: RecoverySessionManager) -> dict[str, str]:
    return manager.establish(
        access_token="invite-access-token",
        refresh_token="invite-refresh-token",
        recovery_type="invite",
    )


def test_recovery_session_requires_recovery_type_and_verified_supabase_session() -> None:
    client = FakeClient()
    client.auth.session_error = RuntimeError("provider details and bearer token")
    manager = RecoverySessionManager(lambda: client)

    with pytest.raises(RecoveryFlowError) as raised:
        manager.establish(
            access_token="secret-access-token",
            refresh_token="secret-refresh-token",
            recovery_type="recovery",
        )

    assert raised.value.user_message == INVALID_RECOVERY_MESSAGE
    assert "secret" not in raised.value.user_message

    client.auth.set_session_calls.clear()
    with pytest.raises(RecoveryFlowError) as raised:
        manager.establish(
            access_token="access-token",
            refresh_token="refresh-token",
            recovery_type="signed_in",
        )

    assert raised.value.status == 401
    assert client.auth.set_session_calls == []


def test_recovery_session_updates_password_once_for_verified_account() -> None:
    manager, client = _manager()
    recovery_id = _establish(manager)
    password = "StrongPass123!"

    manager.update_password(
        recovery_id=recovery_id,
        email_confirmation=" PERSON@example.com ",
        password=password,
        password_confirmation=password,
    )

    assert client.auth.set_session_calls == [("access-token", "refresh-token")]
    assert client.auth.update_calls == [{"password": password}]
    with pytest.raises(RecoveryFlowError) as raised:
        manager.update_password(
            recovery_id=recovery_id,
            email_confirmation="person@example.com",
            password=password,
            password_confirmation=password,
        )
    assert raised.value.status == 401


def test_invitation_session_sets_auditor_first_password() -> None:
    manager, client = _manager()

    session = _establish_invitation(manager)
    flow_type = manager.update_password(
        recovery_id=session["recovery_id"],
        email_confirmation="person@example.com",
        password="StrongPass123!",
        password_confirmation="StrongPass123!",
    )

    assert session["flow_type"] == "invite"
    assert client.auth.set_session_calls == [
        ("invite-access-token", "invite-refresh-token")
    ]
    assert client.auth.update_calls == [{"password": "StrongPass123!"}]
    assert flow_type == "invite"


@pytest.mark.parametrize(
    ("email", "password", "confirmation"),
    [
        ("someone-else@example.com", "StrongPass123!", "StrongPass123!"),
        ("person@example.com", "Short1!", "Short1!"),
        ("person@example.com", "lowercase123!", "lowercase123!"),
        ("person@example.com", "NoSymbol12345", "NoSymbol12345"),
        ("person@example.com", "StrongPass123!", "DifferentPass123!"),
        ("person@example.com", "Aa1!" + ("é" * 35), "Aa1!" + ("é" * 35)),
    ],
)
def test_recovery_rejects_mismatched_email_password_policy_or_confirmation(
    email: str,
    password: str,
    confirmation: str,
) -> None:
    manager, client = _manager()
    recovery_id = _establish(manager)

    with pytest.raises(RecoveryFlowError):
        manager.update_password(
            recovery_id=recovery_id,
            email_confirmation=email,
            password=password,
            password_confirmation=confirmation,
        )

    assert client.auth.update_calls == []


def test_recovery_accepts_password_at_72_utf8_bytes() -> None:
    manager, client = _manager()
    recovery_id = _establish(manager)
    password = "Aa1!" + ("é" * 34)

    manager.update_password(
        recovery_id=recovery_id,
        email_confirmation="person@example.com",
        password=password,
        password_confirmation=password,
    )

    assert len(password.encode("utf-8")) == 72
    assert client.auth.update_calls == [{"password": password}]


def test_recovery_session_expires_and_cannot_update_password() -> None:
    now = [100.0]
    manager, client = _manager(clock=lambda: now[0], ttl_seconds=5)
    recovery_id = _establish(manager)
    now[0] = 106.0

    with pytest.raises(RecoveryFlowError) as raised:
        manager.update_password(
            recovery_id=recovery_id,
            email_confirmation="person@example.com",
            password="StrongPass123!",
            password_confirmation="StrongPass123!",
        )

    assert raised.value.user_message == INVALID_RECOVERY_MESSAGE
    assert client.auth.update_calls == []


def test_recovery_update_failure_discards_the_session() -> None:
    manager, client = _manager()
    client.auth.update_error = RuntimeError("sensitive provider error")
    recovery_id = _establish(manager)

    with pytest.raises(RecoveryFlowError) as raised:
        manager.update_password(
            recovery_id=recovery_id,
            email_confirmation="person@example.com",
            password="StrongPass123!",
            password_confirmation="StrongPass123!",
        )

    assert "sensitive provider error" not in raised.value.user_message
    with pytest.raises(RecoveryFlowError) as raised:
        manager.update_password(
            recovery_id=recovery_id,
            email_confirmation="person@example.com",
            password="StrongPass123!",
            password_confirmation="StrongPass123!",
        )
    assert raised.value.status == 401


def test_callback_server_startup_is_idempotent_and_serves_recovery_screen() -> None:
    server = LocalRecoveryCallbackServer(lambda: FakeClient(), port=0)
    server.start()
    try:
        assert server.is_running
        assert server.callback_url.startswith("http://127.0.0.1:")
        server.start()
        assert server.is_running
        with urlopen(server.callback_url, timeout=3) as response:
            html = response.read().decode("utf-8")
            assert response.status == 200
            assert response.headers["Cache-Control"] == "no-store"
            assert "frame-ancestors 'none'" in response.headers[
                "Content-Security-Policy"
            ]
        assert "window.location.hash" in html
        assert "password_confirmation" in html
        assert "history.replaceState" in html
    finally:
        server.close()
    assert not server.is_running


def test_recovery_callback_reads_supabase_tokens_from_url_fragment() -> None:
    server = LocalRecoveryCallbackServer(lambda: FakeClient(), port=0)
    server.start()
    try:
        with urlopen(server.callback_url, timeout=3) as response:
            html = response.read().decode("utf-8")
    finally:
        server.close()

    assert 'new URLSearchParams(window.location.hash.slice(1))' in html
    assert 'params.get("access_token")' in html
    assert 'params.get("refresh_token")' in html
    assert 'params.get("type")' in html
    assert "recovery_type: flowType" in html
    assert '"invite"' in html
    assert "Create a password for your invited account." in html
    assert 'history.replaceState(null, "", window.location.pathname)' in html


def test_callback_server_rejects_cross_origin_session_submission() -> None:
    factory_calls = []
    server = LocalRecoveryCallbackServer(
        lambda: factory_calls.append(True) or FakeClient(),
        port=0,
    )
    server.start()
    try:
        request = Request(
            server.callback_url.replace(
                "/auth/recovery",
                "/auth/recovery/session",
            ),
            data=json.dumps(
                {
                    "access_token": "access-token",
                    "refresh_token": "refresh-token",
                    "recovery_type": "recovery",
                }
            ).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": "http://attacker.example",
            },
            method="POST",
        )
        with pytest.raises(HTTPError) as raised:
            urlopen(request, timeout=3)
    finally:
        server.close()

    assert raised.value.code == 403
    assert factory_calls == []


def test_callback_server_establishes_session_and_completes_password_update() -> None:
    client = FakeClient()
    server = LocalRecoveryCallbackServer(lambda: client, port=0)
    server.start()
    origin = server.callback_url.rsplit("/auth/recovery", 1)[0]
    try:
        session_request = Request(
            server.callback_url.replace(
                "/auth/recovery",
                "/auth/recovery/session",
            ),
            data=json.dumps(
                {
                    "access_token": "access-token",
                    "refresh_token": "refresh-token",
                    "recovery_type": "recovery",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": origin},
            method="POST",
        )
        with urlopen(session_request, timeout=3) as response:
            session = json.loads(response.read())

        complete_request = Request(
            server.callback_url.replace(
                "/auth/recovery",
                "/auth/recovery/complete",
            ),
            data=json.dumps(
                {
                    "recovery_id": session["recovery_id"],
                    "email_confirmation": "person@example.com",
                    "password": "StrongPass123!",
                    "password_confirmation": "StrongPass123!",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": origin},
            method="POST",
        )
        with urlopen(complete_request, timeout=3) as response:
            result = json.loads(response.read())
    finally:
        server.close()

    assert session["email"] == "person@example.com"
    assert result == {"message": "Password updated."}
    assert client.auth.update_calls == [{"password": "StrongPass123!"}]


def test_callback_server_handles_invitation_and_reports_password_setup() -> None:
    client = FakeClient()
    server = LocalRecoveryCallbackServer(lambda: client, port=0)
    server.start()
    origin = server.callback_url.rsplit("/auth/recovery", 1)[0]
    try:
        session_request = Request(
            server.callback_url.replace(
                "/auth/recovery",
                "/auth/recovery/session",
            ),
            data=json.dumps(
                {
                    "access_token": "invite-access-token",
                    "refresh_token": "invite-refresh-token",
                    "recovery_type": "invite",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": origin},
            method="POST",
        )
        with urlopen(session_request, timeout=3) as response:
            session = json.loads(response.read())

        complete_request = Request(
            server.callback_url.replace(
                "/auth/recovery",
                "/auth/recovery/complete",
            ),
            data=json.dumps(
                {
                    "recovery_id": session["recovery_id"],
                    "email_confirmation": "person@example.com",
                    "password": "StrongPass123!",
                    "password_confirmation": "StrongPass123!",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": origin},
            method="POST",
        )
        with urlopen(complete_request, timeout=3) as response:
            result = json.loads(response.read())
    finally:
        server.close()

    assert session["flow_type"] == "invite"
    assert result == {"message": "Password created."}
    assert client.auth.update_calls == [{"password": "StrongPass123!"}]


def test_local_redirect_url_uses_loopback_callback_path() -> None:
    assert RECOVERY_CALLBACK_URL == "http://127.0.0.1:8765/auth/recovery"
    config = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "config.jsonc"
    ).read_text(encoding="utf-8")
    assert f'"{RECOVERY_CALLBACK_URL}"' in config


def test_supabase_client_keeps_pkce_default_and_allows_implicit_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "default")
    monkeypatch.setattr(supabase_client, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_PUBLISHABLE_KEY",
        "public-test-key",
    )
    monkeypatch.setattr(
        supabase_client,
        "create_client",
        lambda url, key, *, options: calls.append((url, key, options)) or "client",
    )

    assert data.supabase_client.get_supabase_client() == "client"
    assert data.supabase_client.get_supabase_client(flow_type="implicit") == "client"
    assert [call[2].flow_type for call in calls] == ["pkce", "implicit"]
    for _url, _key, options in calls:
        options.httpx_client.close()


def test_staging_uses_only_staging_supabase_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "staging")
    monkeypatch.setattr(supabase_client, "SUPABASE_URL", "https://production.supabase.co")
    monkeypatch.setattr(supabase_client, "SUPABASE_PUBLISHABLE_KEY", "production-key")
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_STAGING_URL",
        "https://staging.supabase.co",
    )
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_STAGING_PUBLISHABLE_KEY",
        "staging-key",
    )
    monkeypatch.setattr(
        supabase_client,
        "create_client",
        lambda url, key, *, options: calls.append((url, key, options)) or "client",
    )

    assert data.supabase_client.get_supabase_client() == "client"
    assert calls[0][:2] == ("https://staging.supabase.co", "staging-key")
    calls[0][2].httpx_client.close()


def test_staging_never_falls_back_to_production_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "staging")
    monkeypatch.setattr(supabase_client, "SUPABASE_URL", "https://production.supabase.co")
    monkeypatch.setattr(supabase_client, "SUPABASE_PUBLISHABLE_KEY", "production-key")
    monkeypatch.setattr(supabase_client, "SUPABASE_STAGING_URL", None)
    monkeypatch.setattr(supabase_client, "SUPABASE_STAGING_PUBLISHABLE_KEY", None)

    with pytest.raises(RuntimeError, match="staging environment variables"):
        data.supabase_client.get_supabase_client()


def test_supabase_client_configures_httpx_without_deprecation_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "default")
    monkeypatch.setattr(supabase_client, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_PUBLISHABLE_KEY",
        "public-test-key",
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        client = data.supabase_client.get_supabase_client()
        try:
            _ = client.postgrest
            _ = client.functions
            _ = client.storage
        finally:
            client.options.httpx_client.close()
