from __future__ import annotations

import argparse
from decimal import Decimal
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping


GENESIS = "0" * 64


def _utc_timestamp(value: object) -> str:
    if isinstance(value, datetime):
        timestamp = value
    elif isinstance(value, str):
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        raise ValueError("Audit timestamp is invalid.")
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    timestamp = timestamp.astimezone(timezone.utc)
    return timestamp.strftime("%Y-%m-%dT%H:%M:%S.") + (
        f"{timestamp.microsecond:06d}Z"
    )


def _canonical_json(details: object) -> str:
    if details is None:
        return "null"
    if isinstance(details, str):
        return json.dumps(details, ensure_ascii=False, separators=(",", ":"))
    if isinstance(details, bool):
        return "true" if details else "false"
    if isinstance(details, int):
        return str(details)
    if isinstance(details, (float, Decimal)):
        decimal_value = Decimal(str(details))
        if not decimal_value.is_finite():
            raise ValueError("Audit JSON number must be finite.")
        if decimal_value.is_zero():
            return "0"
        rendered = format(decimal_value, "f")
        if "." in rendered:
            rendered = rendered.rstrip("0").rstrip(".")
        return rendered
    if isinstance(details, list):
        return "[" + ",".join(_canonical_json(item) for item in details) + "]"
    if isinstance(details, dict):
        return "{" + ",".join(
            json.dumps(str(key), ensure_ascii=False, separators=(",", ":"))
            + ":"
            + _canonical_json(details[key])
            for key in sorted(details, key=lambda key: str(key).encode("utf-8"))
        ) + "}"
    raise ValueError("Unsupported audit JSON detail type.")


def _canonical_field(value: object) -> str:
    if value is None:
        value = ""
    text = str(value)
    encoded = text.encode("utf-8")
    return f"{len(encoded)}:{text}"


def canonical_payload(row: Mapping[str, object], previous_hash: str) -> str:
    sequence_no = row.get("sequence_no")
    if isinstance(sequence_no, bool) or not isinstance(sequence_no, int):
        raise ValueError("Audit sequence number is invalid.")
    actor_id = row.get("actor_user_id")
    actor_identifier = row.get("actor_identifier")
    details = row.get("details")
    if isinstance(details, str):
        try:
            details = json.loads(details, parse_float=Decimal)
        except json.JSONDecodeError:
            pass
    canonical_details = _canonical_json(details)
    stored_canonical_details = row.get("canonical_details")
    if isinstance(stored_canonical_details, str):
        if stored_canonical_details != canonical_details:
            raise ValueError("Audit details do not match canonical_details.")
    fields = (
        "v1",
        previous_hash,
        str(sequence_no),
        _utc_timestamp(row.get("created_at")),
        str(actor_id) if actor_id else "",
        str(actor_identifier) if actor_identifier else "",
        str(row.get("event_type") or ""),
        str(row.get("action") or ""),
        str(row.get("resource") or ""),
        str(row.get("resource_id") or ""),
        str(row.get("outcome") or ""),
        str(row.get("source_class") or ""),
        str(row.get("provenance") or ""),
        canonical_details,
    )
    return "".join(_canonical_field(field) for field in fields)


def _verification_keys() -> dict[str, bytes]:
    keys: dict[str, bytes] = {}
    for name, value in os.environ.items():
        if not name.startswith("UMANI_AUDIT_VERIFY_KEY_"):
            continue
        key_id = name[len("UMANI_AUDIT_VERIFY_KEY_") :].lower().replace("_", "-")
        if value:
            keys[key_id] = value.encode("utf-8")
    if not keys:
        raise RuntimeError(
            "UMANI_AUDIT_VERIFY_KEY_V1 or another verification key is required."
        )
    return keys


def verify_rows(rows: Iterable[Mapping[str, object]]) -> tuple[bool, object | None, dict]:
    previous_hash = GENESIS
    verified_count = 0
    try:
        keys = _verification_keys()
    except RuntimeError as error:
        return False, str(error), {"verified_count": 0}

    for position, row in enumerate(rows, start=1):
        sequence_no = row.get("sequence_no")
        if not isinstance(sequence_no, int) or sequence_no != position:
            return False, (
                "Missing, deleted, or reordered sequence",
                position,
                sequence_no,
            ), {"verified_count": verified_count}
        if row.get("previous_hash") != previous_hash:
            return False, (
                "Invalid previous-entry link",
                sequence_no,
            ), {"verified_count": verified_count}

        key_id = row.get("hmac_key_id")
        if not isinstance(key_id, str) or key_id not in keys:
            return False, ("Missing or unknown HMAC key", key_id), {
                "verified_count": verified_count
            }

        try:
            expected_payload = canonical_payload(row, previous_hash)
        except (TypeError, ValueError) as error:
            return False, ("Invalid canonical audit data", str(error)), {
                "verified_count": verified_count
            }

        if row.get("canonical_payload") != expected_payload:
            return False, ("Modified canonical audit entry", sequence_no), {
                "verified_count": verified_count
            }

        entry_hash = hmac.new(
            keys[key_id],
            expected_payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if row.get("entry_hash") != entry_hash:
            return False, ("Invalid HMAC", sequence_no), {
                "verified_count": verified_count
            }
        previous_hash = entry_hash
        verified_count += 1

    return True, None, {"verified_count": verified_count, "last_hash": previous_hash}


def load_database_rows(database_url: str) -> list[dict[str, object]]:
    try:
        import psycopg
    except ImportError as error:
        raise RuntimeError(
            "Install the psycopg binary dependency before database verification."
        ) from error

    query = """
        SELECT id, sequence_no, actor_user_id, actor_identifier,
               event_type, action, resource, resource_id, outcome,
               details::text AS details,
               created_at, previous_hash, entry_hash, hmac_key_id,
               chain_version, canonical_payload, canonical_details,
               backfill_key, source_table, source_id,
               source_class, provenance
        FROM public.audit_events
        WHERE sequence_no IS NOT NULL
        ORDER BY sequence_no ASC
    """
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
            columns = [column.name for column in cursor.description]
            return [dict(zip(columns, values)) for values in cursor.fetchall()]


def _export_sha256(rows: list[dict[str, object]]) -> str:
    encoded = json.dumps(
        rows,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def create_checkpoint(
    rows: list[dict[str, object]],
    checkpoint_path: Path,
) -> dict[str, object]:
    checkpoint_key = os.getenv("UMANI_AUDIT_CHECKPOINT_KEY", "").encode("utf-8")
    if not checkpoint_key:
        raise RuntimeError("UMANI_AUDIT_CHECKPOINT_KEY is required.")
    if not rows:
        raise RuntimeError("No chained audit rows are available.")

    last_row = rows[-1]
    manifest = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "row_count": len(rows),
        "last_sequence": last_row["sequence_no"],
        "last_entry_hash": last_row["entry_hash"],
        "export_sha256": _export_sha256(rows),
    }
    canonical = json.dumps(
        manifest,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    manifest["checkpoint_hmac"] = hmac.new(
        checkpoint_key,
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint_path.write_text(
        json.dumps(manifest, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    return manifest


def verify_checkpoint(
    checkpoint_path: Path,
    rows: list[dict[str, object]],
) -> tuple[bool, str]:
    checkpoint_key = os.getenv("UMANI_AUDIT_CHECKPOINT_KEY", "").encode("utf-8")
    if not checkpoint_key:
        return False, "UMANI_AUDIT_CHECKPOINT_KEY is required."

    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    supplied_hmac = checkpoint.pop("checkpoint_hmac", None)
    canonical = json.dumps(
        checkpoint,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    expected_hmac = hmac.new(
        checkpoint_key,
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not isinstance(supplied_hmac, str) or not hmac.compare_digest(
        supplied_hmac,
        expected_hmac,
    ):
        return False, "Checkpoint HMAC is invalid."

    if _export_sha256(rows) != checkpoint["export_sha256"] and len(rows) > int(
        checkpoint["last_sequence"]
    ):
        return True, (
            f"Valid checkpoint through sequence {checkpoint['last_sequence']}; "
            f"database has {len(rows)} sequences beyond that checkpoint."
        )
    if _export_sha256(rows) != checkpoint["export_sha256"]:
        return False, "Database export differs from the checkpoint."
    if rows[-1]["sequence_no"] != checkpoint["last_sequence"]:
        return False, "Checkpoint final sequence does not match."
    if rows[-1]["entry_hash"] != checkpoint["last_entry_hash"]:
        return False, "Checkpoint final entry hash does not match."
    return True, "Checkpoint matches the database export."


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify the umAnI audit HMAC chain.")
    parser.add_argument("--database-url")
    parser.add_argument("--export-file", type=Path)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--create-checkpoint", type=Path)
    args = parser.parse_args()

    try:
        if args.export_file:
            rows = json.loads(
                args.export_file.read_text(encoding="utf-8"),
                parse_float=Decimal,
            )
        else:
            database_url = (
                args.database_url
                or os.getenv("UMANI_AUDIT_DATABASE_URL")
                or os.getenv("DATABASE_URL")
            )
            if not database_url:
                raise RuntimeError(
                    "Provide --database-url or UMANI_AUDIT_DATABASE_URL."
                )
            rows = load_database_rows(database_url)

        if not isinstance(rows, list) or any(
            not isinstance(row, dict) for row in rows
        ):
            raise RuntimeError("Audit export must contain a JSON list.")

        valid, failure, summary = verify_rows(rows)
        if not valid:
            print(f"TAMPER_DETECTED: {failure}")
            print(json.dumps(summary, sort_keys=True))
            return 1

        print(
            "CHAIN_VALID:"
            f" verified_count={summary['verified_count']}"
            f" last_hash={summary.get('last_hash')}"
        )

        if args.export_file:
            args.export_file.write_text(
                json.dumps(rows, sort_keys=True, indent=2, default=str),
                encoding="utf-8",
            )

        if args.create_checkpoint:
            checkpoint = create_checkpoint(rows, args.create_checkpoint)
            print(
                "CHECKPOINT_CREATED:"
                f" sequence={checkpoint['last_sequence']}"
                f" path={args.create_checkpoint}"
            )

        if args.checkpoint:
            checkpoint_valid, message = verify_checkpoint(args.checkpoint, rows)
            print(
                f"CHECKPOINT_VALID: {message}"
                if checkpoint_valid
                else f"CHECKPOINT_INVALID: {message}"
            )
            if not checkpoint_valid:
                return 1
        return 0
    except (RuntimeError, ValueError, json.JSONDecodeError, OSError) as error:
        print(f"VERIFICATION_ERROR: {error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
