from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import psycopg

from security.data_protection import FernetKeyRing


def _database_url() -> str:
    return os.getenv("UMANI_AUDIT_DATABASE_URL") or os.getenv("DATABASE_URL") or ""


def migrate(batch_size: int) -> tuple[int, int]:
    database_url = _database_url()
    if not database_url:
        raise RuntimeError(
            "UMANI_AUDIT_DATABASE_URL or DATABASE_URL is required."
        )
    key_ring = FernetKeyRing.from_environment()

    migrated = 0
    failed = 0
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, contact_number
                FROM public.buyer_profiles
                WHERE contact_number IS NOT NULL
                  AND btrim(contact_number) <> ''
                  AND contact_number_encryption_status <> 'encrypted'
                ORDER BY id
                LIMIT %s
                """,
                (batch_size,),
            )
            rows = cursor.fetchall()
            for profile_id, plaintext in rows:
                try:
                    encrypted = key_ring.encrypt(str(plaintext).strip())
                    cursor.execute(
                        """
                        UPDATE public.buyer_profiles
                        SET contact_number_encrypted = %s,
                            contact_number_key_id = %s,
                            contact_number_encryption_status = 'encrypted'
                        WHERE id = %s
                        """,
                        (encrypted, key_ring.active_key_id, profile_id),
                    )
                    decrypted = key_ring.decrypt(encrypted)
                    if decrypted != str(plaintext).strip():
                        raise RuntimeError("Fernet round-trip verification failed.")
                    migrated += 1
                except Exception:
                    cursor.execute(
                        """
                        UPDATE public.buyer_profiles
                        SET contact_number_encryption_status = 'migration_failed'
                        WHERE id = %s
                        """,
                        (profile_id,),
                    )
                    failed += 1
        connection.commit()
    return migrated, failed


def verify() -> tuple[int, int]:
    database_url = _database_url()
    if not database_url:
        raise RuntimeError(
            "UMANI_AUDIT_DATABASE_URL or DATABASE_URL is required."
        )
    key_ring = FernetKeyRing.from_environment()
    valid = 0
    invalid = 0
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, contact_number_encrypted
                FROM public.buyer_profiles
                WHERE contact_number_encryption_status = 'encrypted'
                """
            )
            for profile_id, encrypted in cursor.fetchall():
                try:
                    key_ring.decrypt(str(encrypted))
                    valid += 1
                except Exception:
                    print(
                        f"INVALID_ENCRYPTED_ROW: profile_id={profile_id}",
                        file=sys.stderr,
                    )
                    invalid += 1
    return valid, invalid


def remove_plaintext(confirm: str) -> int:
    if confirm != "REMOVE_PLAINTEXT_CONTACT_NUMBERS":
        raise RuntimeError(
            "Use --confirm REMOVE_PLAINTEXT_CONTACT_NUMBERS exactly."
        )
    valid, invalid = verify()
    if invalid:
        raise RuntimeError(
            "Plaintext removal refused because encrypted rows are not valid."
        )
    database_url = _database_url()
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE public.buyer_profiles
                SET contact_number = NULL
                WHERE contact_number_encryption_status = 'encrypted'
                  AND contact_number_encrypted IS NOT NULL
                  AND contact_number_key_id IS NOT NULL
                """
            )
            removed = cursor.rowcount
        connection.commit()
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Encrypt existing Buyer contact numbers with Fernet."
    )
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--remove-plaintext")
    args = parser.parse_args()

    try:
        if args.remove_plaintext:
            removed = remove_plaintext(args.remove_plaintext)
            print(f"PLAINTEXT_REMOVED: count={removed}")
            return 0
        if args.verify_only:
            valid, invalid = verify()
            print(f"ENCRYPTION_VERIFY: valid={valid} invalid={invalid}")
            return 1 if invalid else 0
        migrated, failed = migrate(args.batch_size)
        print(f"ENCRYPTION_MIGRATION: migrated={migrated} failed={failed}")
        return 1 if failed else 0
    except (RuntimeError, psycopg.Error) as error:
        print(f"ENCRYPTION_ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
