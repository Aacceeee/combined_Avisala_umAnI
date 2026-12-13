from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

from dotenv import load_dotenv
from supabase import ClientOptions, create_client

from security.data_protection import (
    DecryptionError,
    EncryptionKeyError,
    FernetKeyRing,
)
from data.supabase_client import create_supabase_http_client


load_dotenv()


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(encoded)))
    handler.end_headers()
    handler.wfile.write(encoded)


class EncryptionService:
    def __init__(
        self,
        *,
        supabase_url: str | None = None,
        publishable_key: str | None = None,
        key_ring: FernetKeyRing | None = None,
    ) -> None:
        self.supabase_url = supabase_url or os.getenv("SUPABASE_URL", "").strip()
        self.publishable_key = (
            publishable_key or os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
        )
        if not self.supabase_url or not self.publishable_key:
            raise RuntimeError("Supabase URL and publishable key are required.")
        self.key_ring = key_ring or FernetKeyRing.from_environment()

    def verify_request(
        self,
        bearer_token: str,
    ) -> tuple[Any, str]:
        client = create_client(
            self.supabase_url,
            self.publishable_key,
            options=ClientOptions(httpx_client=create_supabase_http_client()),
        )
        client.postgrest.auth(bearer_token)
        try:
            response = client.auth.get_user(bearer_token)
        except Exception as error:
            raise PermissionError("The Supabase JWT could not be verified.") from error
        user = getattr(response, "user", None)
        user_id = getattr(user, "id", None)
        if not isinstance(user_id, str) or not user_id:
            raise PermissionError("The Supabase JWT has no valid subject.")

        try:
            status_response = client.rpc("current_user_access_status").execute()
        except Exception as error:
            raise PermissionError(
                "The current account status could not be verified."
            ) from error
        status_rows = getattr(status_response, "data", None)
        if (
            not isinstance(status_rows, list)
            or not status_rows
            or not isinstance(status_rows[0], dict)
            or status_rows[0].get("is_active") is not True
        ):
            raise PermissionError("The account is inactive or unavailable.")
        return client, user_id

    def require_permission(self, client: Any, permission: str) -> None:
        response = client.rpc(
            "has_permission",
            {"target_permission_key": permission},
        ).execute()
        if getattr(response, "data", None) is not True:
            raise PermissionError("The operation is not permitted.")

    def get_own_contact(self, bearer_token: str) -> str:
        client, _user_id = self.verify_request(bearer_token)
        self.require_permission(client, "buyer.profile:read_own")
        response = client.rpc("get_own_buyer_contact").execute()
        rows = getattr(response, "data", None)
        if not isinstance(rows, list) or not rows:
            return ""
        row = rows[0] if isinstance(rows[0], dict) else {}
        encrypted = row.get("contact_number_encrypted")
        if not isinstance(encrypted, str) or not encrypted:
            return ""
        try:
            return self.key_ring.decrypt(encrypted)
        except DecryptionError as error:
            raise RuntimeError("The contact number could not be decrypted.") from error

    def update_own_contact(
        self,
        bearer_token: str,
        contact_number: str,
    ) -> None:
        client, _user_id = self.verify_request(bearer_token)
        self.require_permission(client, "buyer.profile:update_own")
        if not isinstance(contact_number, str):
            raise ValueError("A contact number is required.")
        encrypted = self.key_ring.encrypt(contact_number.strip())
        response = client.rpc(
            "update_own_buyer_contact",
            {
                "new_contact_number_encrypted": encrypted,
                "new_contact_number_key_id": self.key_ring.active_key_id,
            },
        ).execute()
        if getattr(response, "data", None) is not True:
            raise RuntimeError("The contact number was not updated.")

    def update_authorized_contact(
        self,
        bearer_token: str,
        buyer_profile_id: str,
        contact_number: str,
    ) -> None:
        client, _user_id = self.verify_request(bearer_token)
        self.require_permission(client, "admin.buyer_records:update")
        if not isinstance(contact_number, str):
            raise ValueError("A contact number is required.")
        encrypted = self.key_ring.encrypt(contact_number.strip())
        response = client.rpc(
            "update_authorized_buyer_contact",
            {
                "target_buyer_profile_id": buyer_profile_id,
                "new_contact_number_encrypted": encrypted,
                "new_contact_number_key_id": self.key_ring.active_key_id,
            },
        ).execute()
        if getattr(response, "data", None) is not True:
            raise RuntimeError("The authorized contact number was not updated.")

    def get_authorized_contact(
        self,
        bearer_token: str,
        buyer_profile_id: str,
    ) -> str:
        client, _user_id = self.verify_request(bearer_token)
        allowed = False
        for permission in (
            "admin.buyer_records:read",
            "marketplace.buyer:read",
            "buyer.profile:read_own",
        ):
            try:
                self.require_permission(client, permission)
                allowed = True
                break
            except PermissionError:
                continue
        if not allowed:
            raise PermissionError("The operation is not permitted.")

        response = client.rpc(
            "get_authorized_buyer_contact",
            {"target_buyer_profile_id": buyer_profile_id},
        ).execute()
        rows = getattr(response, "data", None)
        if not isinstance(rows, list) or not rows:
            return ""
        row = rows[0] if isinstance(rows[0], dict) else {}
        encrypted = row.get("contact_number_encrypted")
        if not isinstance(encrypted, str) or not encrypted:
            return ""
        try:
            return self.key_ring.decrypt(encrypted)
        except DecryptionError as error:
            raise RuntimeError("The contact number could not be decrypted.") from error


class EncryptionRequestHandler(BaseHTTPRequestHandler):
    service: EncryptionService

    def _bearer_token(self) -> str:
        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            raise PermissionError("A bearer token is required.")
        token = authorization[7:].strip()
        if not token:
            raise PermissionError("A bearer token is required.")
        return token

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/health":
            _json_response(self, 200, {"status": "ok"})
            return
        authorized_contact = path.startswith("/v1/buyer/")
        if authorized_contact and path.endswith("/contact"):
            profile_id = path[len("/v1/buyer/") : -len("/contact")].strip("/")
            if not profile_id:
                _json_response(self, 404, {"error": "Not found."})
                return
            try:
                token = self._bearer_token()
                contact_number = self.service.get_authorized_contact(
                    token,
                    profile_id,
                )
            except PermissionError as error:
                _json_response(self, 403, {"error": str(error)})
            except (EncryptionKeyError, DecryptionError, RuntimeError) as error:
                _json_response(self, 503, {"error": str(error)})
            else:
                _json_response(
                    self,
                    200,
                    {"status": "success", "contact_number": contact_number},
                )
            return
        if path != "/v1/buyer-profile/contact":
            _json_response(self, 404, {"error": "Not found."})
            return
        try:
            token = self._bearer_token()
            contact_number = self.service.get_own_contact(token)
        except PermissionError as error:
            _json_response(self, 403, {"error": str(error)})
        except (EncryptionKeyError, DecryptionError, RuntimeError) as error:
            _json_response(self, 503, {"error": str(error)})
        else:
            _json_response(
                self,
                200,
                {"status": "success", "contact_number": contact_number},
            )

    def do_PUT(self) -> None:
        path = urlsplit(self.path).path
        authorized_contact = path.startswith("/v1/buyer/")
        if authorized_contact and path.endswith("/contact"):
            profile_id = path[len("/v1/buyer/") : -len("/contact")].strip("/")
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("A JSON object is required.")
                contact_number = body.get("contact_number")
                if not isinstance(contact_number, str):
                    raise ValueError("A contact number is required.")
                token = self._bearer_token()
                self.service.update_authorized_contact(
                    token,
                    profile_id,
                    contact_number,
                )
            except PermissionError as error:
                _json_response(self, 403, {"error": str(error)})
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
                _json_response(self, 400, {"error": str(error)})
            except (EncryptionKeyError, DecryptionError, RuntimeError) as error:
                _json_response(self, 503, {"error": str(error)})
            else:
                _json_response(self, 200, {"status": "success"})
            return

        if path != "/v1/buyer-profile/contact":
            _json_response(self, 404, {"error": "Not found."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("A JSON object is required.")
            contact_number = body.get("contact_number")
            if not isinstance(contact_number, str):
                raise ValueError("A contact number is required.")
            token = self._bearer_token()
            self.service.update_own_contact(token, contact_number)
        except PermissionError as error:
            _json_response(self, 403, {"error": str(error)})
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
            _json_response(self, 400, {"error": str(error)})
        except (EncryptionKeyError, DecryptionError, RuntimeError) as error:
            _json_response(self, 503, {"error": str(error)})
        else:
            _json_response(self, 200, {"status": "success"})

    def log_message(self, _format: str, *_args: object) -> None:
        return


def main() -> None:
    service = EncryptionService()
    EncryptionRequestHandler.service = service
    host = os.getenv("UMANI_ENCRYPTION_SERVICE_HOST", "127.0.0.1")
    port = int(
        os.getenv(
            "PORT",
            os.getenv("UMANI_ENCRYPTION_SERVICE_PORT", "8766"),
        )
    )
    server = ThreadingHTTPServer((host, port), EncryptionRequestHandler)
    server.serve_forever()


if __name__ == "__main__":
    main()
