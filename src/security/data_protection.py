from __future__ import annotations

import os
import re
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken


FERNET_TOKEN_PREFIX = "fernet:"  # nosec B105


class DataProtectionError(RuntimeError):
    pass


class EncryptionKeyError(DataProtectionError):
    pass


class DecryptionError(DataProtectionError):
    pass


@dataclass(frozen=True)
class FernetKeyRing:
    active_key_id: str
    keys: dict[str, Fernet]

    @classmethod
    def from_environment(cls) -> "FernetKeyRing":
        active_key_id = os.getenv("UMANI_FERNET_ACTIVE_KEY_ID", "").strip()
        if not active_key_id:
            raise EncryptionKeyError("UMANI_FERNET_ACTIVE_KEY_ID is not configured.")

        keys: dict[str, Fernet] = {}
        for key_name, key_value in os.environ.items():
            if not key_name.startswith("UMANI_FERNET_KEY_"):
                continue
            key_id = key_name[len("UMANI_FERNET_KEY_") :].lower().replace("_", "-")
            if not key_value:
                continue
            try:
                keys[key_id] = Fernet(key_value.encode("ascii"))
            except (ValueError, UnicodeEncodeError) as error:
                raise EncryptionKeyError(
                    f"The {key_name} Fernet key is invalid."
                ) from error

        if active_key_id not in keys:
            raise EncryptionKeyError("The active Fernet key is not configured.")
        return cls(active_key_id=active_key_id, keys=keys)

    def encrypt(self, plaintext: str) -> str:
        if not isinstance(plaintext, str):
            raise DataProtectionError("A text value is required.")
        token = self.keys[self.active_key_id].encrypt(
            plaintext.encode("utf-8")
        ).decode("ascii")
        return f"{FERNET_TOKEN_PREFIX}{self.active_key_id}:{token}"

    def decrypt(self, encrypted_value: str) -> str:
        if not isinstance(encrypted_value, str):
            raise DecryptionError("The encrypted value is invalid.")
        match = re.fullmatch(r"fernet:([^:]+):(.+)", encrypted_value)
        if not match:
            raise DecryptionError("The encrypted value format is invalid.")
        key_id, token = match.groups()
        fernet = self.keys.get(key_id)
        if fernet is None:
            raise DecryptionError("The encrypted value uses an unavailable key.")
        try:
            return fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, UnicodeEncodeError) as error:
            raise DecryptionError(
                "The encrypted value could not be decrypted."
            ) from error


def encrypt_contact_number(plaintext: str, key_ring: FernetKeyRing) -> str:
    normalized = plaintext.strip()
    if not normalized:
        return ""
    return key_ring.encrypt(normalized)


def decrypt_contact_number(encrypted_value: str, key_ring: FernetKeyRing) -> str:
    if not encrypted_value:
        return ""
    return key_ring.decrypt(encrypted_value)


def mask_phone(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) < 4:
        return "[REDACTED]"
    return f"***-***-{digits[-4:]}"


def mask_email(value: str) -> str:
    if not isinstance(value, str) or "@" not in value:
        return "[REDACTED]"
    local, domain = value.rsplit("@", 1)
    if not local:
        return "[REDACTED]"
    return f"{local[0]}***@{domain}"


def mask_address(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        return "[REDACTED]"
    parts = [part.strip() for part in value.split(",") if part.strip()]
    return parts[-1] if len(parts) == 1 else parts[-1]
