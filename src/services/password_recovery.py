from __future__ import annotations

import atexit
import json
import secrets
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

import services.validation


RECOVERY_CALLBACK_HOST = "127.0.0.1"
RECOVERY_CALLBACK_PORT = 8765
RECOVERY_CALLBACK_PATH = "/auth/recovery"
RECOVERY_CALLBACK_URL = (
    f"http://{RECOVERY_CALLBACK_HOST}:{RECOVERY_CALLBACK_PORT}"
    f"{RECOVERY_CALLBACK_PATH}"
)
RECOVERY_SESSION_TTL_SECONDS = 900
MAX_RECOVERY_SESSIONS = 16
MAX_REQUEST_BYTES = 16 * 1024

INVALID_RECOVERY_MESSAGE = (
    "This account link is invalid, expired, or already used. Request a new link."
)
UPDATE_RECOVERY_MESSAGE = (
    "The password could not be updated. Request a new account link and try again."
)


class RecoveryFlowError(RuntimeError):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.user_message = message
        self.status = status


@dataclass
class _PendingRecovery:
    client: Any
    user_id: str
    email: str
    flow_type: str
    expires_at: float
    expiry_timer: threading.Timer | None = None


class RecoverySessionManager:
    def __init__(
        self,
        client_factory: Callable[[], Any],
        *,
        ttl_seconds: int = RECOVERY_SESSION_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client_factory = client_factory
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._lock = threading.RLock()
        self._sessions: dict[str, _PendingRecovery] = {}

    def establish(
        self,
        *,
        access_token: str,
        refresh_token: str,
        recovery_type: str,
    ) -> dict[str, str]:
        if (
            not isinstance(access_token, str)
            or not isinstance(refresh_token, str)
            or not isinstance(recovery_type, str)
            or recovery_type not in {"recovery", "invite"}
            or not access_token
            or not refresh_token
            or len(access_token) > 8192
            or len(refresh_token) > 4096
        ):
            raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401)

        try:
            client = self._client_factory()
            response = client.auth.set_session(access_token, refresh_token)
        except Exception:
            raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401) from None

        user = getattr(response, "user", None)
        user_id = getattr(user, "id", None)
        email = getattr(user, "email", None)
        if (
            not isinstance(user_id, str)
            or not user_id
            or not isinstance(email, str)
            or not email
        ):
            raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401)

        now = self._clock()
        recovery_id = secrets.token_urlsafe(32)
        with self._lock:
            self._remove_expired(now)
            if len(self._sessions) >= MAX_RECOVERY_SESSIONS:
                raise RecoveryFlowError(
                    "Too many recovery sessions are active. Try again shortly.",
                    429,
                )
            expiry_timer = threading.Timer(
                self._ttl_seconds,
                self._discard,
                args=(recovery_id,),
            )
            expiry_timer.daemon = True
            self._sessions[recovery_id] = _PendingRecovery(
                client=client,
                user_id=user_id,
                email=email,
                flow_type=recovery_type,
                expires_at=now + self._ttl_seconds,
                expiry_timer=expiry_timer,
            )
            expiry_timer.start()

        return {
            "recovery_id": recovery_id,
            "email": email,
            "flow_type": recovery_type,
        }

    def update_password(
        self,
        *,
        recovery_id: str,
        email_confirmation: str,
        password: str,
        password_confirmation: str,
    ) -> str:
        if (
            not isinstance(recovery_id, str)
            or not isinstance(email_confirmation, str)
            or not isinstance(password, str)
            or not isinstance(password_confirmation, str)
            or not recovery_id
            or len(recovery_id) > 128
        ):
            raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401)

        with self._lock:
            pending = self._sessions.get(recovery_id)
            if pending is None:
                raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401)
            if pending.expires_at <= self._clock():
                self._discard(recovery_id)
                raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401)

        if email_confirmation.strip().casefold() != pending.email.strip().casefold():
            raise RecoveryFlowError(
                "Enter the email address shown for this account link.",
                422,
            )

        valid_password, password_error = services.validation.password(password)
        if not valid_password:
            raise RecoveryFlowError(password_error or "Enter a valid password.", 422)

        valid_confirmation, confirmation_error = services.validation.confirm_password(
            password,
            password_confirmation,
        )
        if not valid_confirmation:
            raise RecoveryFlowError(
                confirmation_error or "The passwords do not match.",
                422,
            )

        with self._lock:
            if (
                self._sessions.get(recovery_id) is not pending
                or pending.expires_at <= self._clock()
            ):
                self._discard(recovery_id)
                raise RecoveryFlowError(INVALID_RECOVERY_MESSAGE, 401)
            self._sessions.pop(recovery_id, None)
            if pending.expiry_timer is not None:
                pending.expiry_timer.cancel()

        try:
            response = pending.client.auth.update_user({"password": password})
        except Exception:
            raise RecoveryFlowError(UPDATE_RECOVERY_MESSAGE, 401) from None

        updated_user = getattr(response, "user", None)
        updated_user_id = getattr(updated_user, "id", None)
        if updated_user_id != pending.user_id:
            raise RecoveryFlowError(UPDATE_RECOVERY_MESSAGE, 401)
        return pending.flow_type

    def _discard(self, recovery_id: str) -> None:
        with self._lock:
            pending = self._sessions.pop(recovery_id, None)
            if pending is not None and pending.expiry_timer is not None:
                pending.expiry_timer.cancel()

    def _remove_expired(self, now: float) -> None:
        expired_ids = [
            recovery_id
            for recovery_id, pending in self._sessions.items()
            if pending.expires_at <= now
        ]
        for recovery_id in expired_ids:
            self._sessions.pop(recovery_id, None)


_CALLBACK_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Set up your umAnI password</title>
  <style>
    :root { color-scheme: light; font-family: Segoe UI, sans-serif; }
    body { margin: 0; min-height: 100vh; display: grid; place-items: center;
      background: #f2f4ee; color: #17220f; }
    main { box-sizing: border-box; width: min(92vw, 430px); padding: 28px;
      border-radius: 18px; background: white; box-shadow: 0 8px 28px #15210f24; }
    h1 { margin-top: 0; color: #245b15; }
    label { display: block; margin: 16px 0 6px; font-weight: 600; }
    input { box-sizing: border-box; width: 100%; padding: 12px;
      border: 1px solid #72806b; border-radius: 8px; }
    button { margin-top: 20px; padding: 12px 18px; border: 0; border-radius: 8px;
      color: white; background: #245b15; font-weight: 700; cursor: pointer; }
    #status { min-height: 1.5em; }
    #recovery-form[hidden] { display: none; }
  </style>
</head>
<body>
  <main>
    <h1 id="page-title">Set up your umAnI password</h1>
    <p id="status" role="status" aria-live="polite">Checking your account link…</p>
    <form id="recovery-form" hidden>
      <p>Recovery account: <strong id="account-email"></strong></p>
      <label for="email-confirmation">Confirm the account email</label>
      <input id="email-confirmation" type="email" autocomplete="email" required>
      <label for="new-password">New password</label>
      <input id="new-password" type="password" autocomplete="new-password" required>
      <label for="confirm-password">Confirm new password</label>
      <input id="confirm-password" type="password" autocomplete="new-password" required>
      <button type="submit">Update password</button>
    </form>
  </main>
  <script>
    (() => {
      const status = document.getElementById("status");
      const form = document.getElementById("recovery-form");
      const params = new URLSearchParams(window.location.hash.slice(1));
      const accessToken = params.get("access_token") || "";
      const refreshToken = params.get("refresh_token") || "";
      const flowType = params.get("type") || "";
      history.replaceState(null, "", window.location.pathname);

      const showError = (message) => { status.textContent = message; };
      if (!["recovery", "invite"].includes(flowType) || !accessToken || !refreshToken) {
        showError("This account link is invalid, expired, or already used. Request a new link.");
        return;
      }

      fetch("/auth/recovery/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          access_token: accessToken,
          refresh_token: refreshToken,
          recovery_type: flowType
        })
      }).then(async (response) => {
        const result = await response.json();
        if (!response.ok) throw new Error(result.message || "Account link could not be verified.");
        const isInvitation = result.flow_type === "invite";
        const pageTitle = document.getElementById("page-title");
        pageTitle.textContent = isInvitation
          ? "Create your umAnI password"
          : "Reset your umAnI password";
        document.title = pageTitle.textContent;
        document.getElementById("account-email").textContent = result.email;
        form.dataset.recoveryId = result.recovery_id;
        form.dataset.flowType = result.flow_type;
        form.hidden = false;
        status.textContent = isInvitation
          ? "Create a password for your invited account."
          : "Enter and confirm a new password for this account.";
      }).catch(() => {
        showError("This account link could not be verified. It may be expired or already used. Request a new link.");
      });

      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submit = form.querySelector("button");
        submit.disabled = true;
        status.textContent = "Updating password…";
        try {
          const response = await fetch("/auth/recovery/complete", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              recovery_id: form.dataset.recoveryId || "",
              email_confirmation: document.getElementById("email-confirmation").value,
              password: document.getElementById("new-password").value,
              password_confirmation: document.getElementById("confirm-password").value
            })
          });
          const result = await response.json();
          if (!response.ok) throw new Error(result.message || "Password update failed.");
          form.hidden = true;
          status.textContent = form.dataset.flowType === "invite"
            ? "Password created. Close this tab and return to umAnI to sign in."
            : "Password updated. Close this tab and return to umAnI to sign in.";
        } catch (error) {
          status.textContent = error.message || "Password update failed. Request a new recovery link.";
        } finally {
          document.getElementById("new-password").value = "";
          document.getElementById("confirm-password").value = "";
          submit.disabled = false;
        }
      });
    })();
  </script>
</body>
</html>
"""


class _RecoveryHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address: tuple[str, int],
        manager: RecoverySessionManager,
    ) -> None:
        self.manager = manager
        super().__init__(address, _RecoveryRequestHandler)


class _RecoveryRequestHandler(BaseHTTPRequestHandler):
    server: _RecoveryHTTPServer

    def log_message(self, _format: str, *_args: Any) -> None:
        return

    def do_GET(self) -> None:
        if not self._valid_host():
            self._send_json(403, {"message": "Request rejected."})
            return
        if self.path.split("?", 1)[0] != RECOVERY_CALLBACK_PATH:
            self._send_json(404, {"message": "Not found."})
            return
        body = _CALLBACK_HTML.encode("utf-8")
        self.send_response(200)
        self._security_headers("text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if not self._valid_host() or not self._valid_origin():
            self._send_json(403, {"message": "Request rejected."})
            return
        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"message": "JSON is required."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"message": "Invalid request."})
            return
        if length <= 0 or length > MAX_REQUEST_BYTES:
            self._send_json(413, {"message": "Invalid request size."})
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"message": "Invalid request."})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"message": "Invalid request."})
            return

        route = self.path.split("?", 1)[0]
        try:
            if route == "/auth/recovery/session":
                result = self.server.manager.establish(
                    access_token=payload.get("access_token", ""),
                    refresh_token=payload.get("refresh_token", ""),
                    recovery_type=payload.get("recovery_type", ""),
                )
                self._send_json(200, result)
            elif route == "/auth/recovery/complete":
                flow_type = self.server.manager.update_password(
                    recovery_id=payload.get("recovery_id", ""),
                    email_confirmation=payload.get("email_confirmation", ""),
                    password=payload.get("password", ""),
                    password_confirmation=payload.get(
                        "password_confirmation",
                        "",
                    ),
                )
                self._send_json(
                    200,
                    {
                        "message": (
                            "Password created."
                            if flow_type == "invite"
                            else "Password updated."
                        )
                    },
                )
            else:
                self._send_json(404, {"message": "Not found."})
        except RecoveryFlowError as error:
            self._send_json(error.status, {"message": error.user_message})

    def _valid_host(self) -> bool:
        host, port = self.server.server_address[:2]
        return self.headers.get("Host", "") == f"{host}:{port}"

    def _valid_origin(self) -> bool:
        host, port = self.server.server_address[:2]
        return self.headers.get("Origin", "") == f"http://{host}:{port}"

    def _security_headers(self, content_type: str) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )

    def _send_json(self, status: int, payload: dict[str, str]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._security_headers("application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class LocalRecoveryCallbackServer:
    def __init__(
        self,
        client_factory: Callable[[], Any],
        *,
        host: str = RECOVERY_CALLBACK_HOST,
        port: int = RECOVERY_CALLBACK_PORT,
        ttl_seconds: int = RECOVERY_SESSION_TTL_SECONDS,
    ) -> None:
        self._manager = RecoverySessionManager(
            client_factory,
            ttl_seconds=ttl_seconds,
        )
        self._host = host
        self._port = port
        self._server: _RecoveryHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._start_lock = threading.Lock()

    @property
    def callback_url(self) -> str:
        if self._server is None:
            return f"http://{self._host}:{self._port}{RECOVERY_CALLBACK_PATH}"
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}{RECOVERY_CALLBACK_PATH}"

    @property
    def is_running(self) -> bool:
        return (
            self._server is not None
            and self._thread is not None
            and self._thread.is_alive()
        )

    def start(self) -> None:
        with self._start_lock:
            if self.is_running:
                return
            if self._server is not None:
                self._server.server_close()
                self._server = None
                self._thread = None

            server = _RecoveryHTTPServer((self._host, self._port), self._manager)
            ready = threading.Event()

            def serve() -> None:
                ready.set()
                server.serve_forever()

            thread = threading.Thread(
                target=serve,
                name="umani-password-recovery",
                daemon=True,
            )
            self._server = server
            self._thread = thread
            try:
                thread.start()
            except RuntimeError:
                self._server = None
                self._thread = None
                server.server_close()
                raise
            if not ready.wait(timeout=5):
                self._server = None
                self._thread = None
                server.server_close()
                raise OSError("The password-recovery callback did not start.")

    def close(self) -> None:
        with self._start_lock:
            server = self._server
            thread = self._thread
            self._server = None
            self._thread = None
            if server is None:
                return
            if thread is not None and thread.is_alive():
                server.shutdown()
            server.server_close()
            if thread is not None:
                thread.join(timeout=2)


_server_lock = threading.Lock()
_application_server: LocalRecoveryCallbackServer | None = None


def start_application_recovery_server(
    client_factory: Callable[[], Any],
) -> LocalRecoveryCallbackServer:
    global _application_server
    with _server_lock:
        if _application_server is None:
            _application_server = LocalRecoveryCallbackServer(client_factory)
            atexit.register(_application_server.close)
        _application_server.start()
        return _application_server
