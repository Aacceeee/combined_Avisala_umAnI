from __future__ import annotations

import pytest

import encryption_client
import encryption_service


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self.body = body
        self.status = status

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_args) -> None:
        return None

    def read(self) -> bytes:
        return self.body


def test_encryption_health_check_requires_a_configured_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("UMANI_ENCRYPTION_SERVICE_URL", raising=False)
    monkeypatch.setattr(
        encryption_client,
        "urlopen",
        lambda *_args, **_kwargs: pytest.fail("No request expected."),
    )

    with pytest.raises(
        encryption_client.EncryptionServiceUnavailable,
        match="not configured",
    ):
        encryption_client.ensure_encryption_service_available()


def test_encryption_health_check_accepts_only_healthy_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UMANI_ENCRYPTION_SERVICE_URL", "https://encrypt.example/")
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return FakeResponse(b'{"status":"ok"}')

    monkeypatch.setattr(encryption_client, "urlopen", fake_urlopen)

    encryption_client.ensure_encryption_service_available()

    request, timeout = requests[0]
    assert request.full_url == "https://encrypt.example/health"
    assert request.get_header("Authorization") is None
    assert timeout == 3


def test_encryption_health_check_rejects_unhealthy_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UMANI_ENCRYPTION_SERVICE_URL", "https://encrypt.example")
    monkeypatch.setattr(
        encryption_client,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse(b'{"status":"starting"}'),
    )

    with pytest.raises(
        encryption_client.EncryptionServiceUnavailable,
        match="health check failed",
    ):
        encryption_client.ensure_encryption_service_available()


def test_encryption_service_uses_render_host_and_port(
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

    encryption_service.main()

    assert server_arguments == [
        (("0.0.0.0", 10000), encryption_service.EncryptionRequestHandler)
    ]
