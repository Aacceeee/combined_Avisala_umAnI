from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import os
import re
import uuid
from decimal import Decimal
from pathlib import Path

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "verify_audit_chain.py"
)
SPEC = importlib.util.spec_from_file_location("verify_audit_chain", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)
ROOT = Path(__file__).resolve().parents[1]
S6_MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261216000000_s6_tamper_evident_audit.sql"
)


def _chain(monkeypatch) -> list[dict[str, object]]:
    monkeypatch.setenv("UMANI_AUDIT_VERIFY_KEY_V1", "test-verification-key")
    previous = verifier.GENESIS
    rows: list[dict[str, object]] = []
    for sequence in range(1, 4):
        row = {
            "id": sequence,
            "sequence_no": sequence,
            "actor_user_id": "actor-id",
            "actor_identifier": "person@example.com",
            "event_type": "data_change",
            "action": "update",
            "resource": "public.buyer_profiles",
            "resource_id": f"profile-{sequence}",
            "outcome": "success",
            "details": {"changed": ["contact_number"]},
            "created_at": f"2026-12-09T07:{sequence:02d}:00.000000+00:00",
            "previous_hash": previous,
            "hmac_key_id": "v1",
            "chain_version": 1,
            "source_class": "database_trigger",
            "provenance": "postgres_trigger",
        }
        payload = verifier.canonical_payload(row, previous)
        entry_hash = hmac.new(
            b"test-verification-key",
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        row["canonical_payload"] = payload
        row["canonical_details"] = verifier._canonical_json(row["details"])
        row["entry_hash"] = entry_hash
        rows.append(row)
        previous = entry_hash
    return rows


def test_valid_audit_chain(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    valid, failure, summary = verifier.verify_rows(rows)
    assert valid is True
    assert failure is None
    assert summary["verified_count"] == 3


def test_canonical_json_representation_is_deterministic(monkeypatch) -> None:
    monkeypatch.setenv("UMANI_AUDIT_VERIFY_KEY_V1", "test-verification-key")
    details = {
        "z": None,
        "a": [True, 1.25, "text", {"b": 2, "a": False}],
    }
    assert verifier._canonical_json(details) == (
        '{"a":[true,1.25,"text",{"a":false,"b":2}],"z":null}'
    )


@pytest.mark.parametrize(
    ("raw_json", "expected"),
    [
        ("1.2300", "1.23"),
        ("100", "100"),
        ("900719925474099312345", "900719925474099312345"),
        ("-12.3400", "-12.34"),
        ("-0.000", "0"),
        ("1e3", "1000"),
        ("1e-8", "0.00000001"),
        (
            '[1.2300,-0.0100,0,{"z":2.5000,"a":-3.200}]',
            '[1.23,-0.01,0,{"a":-3.2,"z":2.5}]',
        ),
    ],
)
def test_numeric_json_canonicalization(raw_json: str, expected: str) -> None:
    value = json.loads(raw_json, parse_float=Decimal)
    assert verifier._canonical_json(value) == expected


def test_database_json_text_preserves_numeric_scale_for_verification(
    monkeypatch,
) -> None:
    row = _chain(monkeypatch)[0]
    row["details"] = '{"amount":1.2300}'
    row["canonical_details"] = '{"amount":1.23}'
    payload = verifier.canonical_payload(row, verifier.GENESIS)
    canonical_details = '{"amount":1.23}'
    assert f"{len(canonical_details.encode('utf-8'))}:{canonical_details}" in payload


def test_s6_backfill_preserves_both_sources_and_documents_ordering() -> None:
    migration = S6_MIGRATION.read_text(encoding="utf-8")
    notes = (ROOT / "docs" / "s6_audit_migration_notes.md").read_text(
        encoding="utf-8"
    )
    assert "'audit_events:' || existing_event.id::text" in migration
    assert "'audit_logs:' || legacy_log.id::text" in migration
    assert migration.count("ORDER BY id ASC") >= 2
    assert "not globally" in migration
    assert "not a global chronological" in notes
    assert "preserves both" in notes


def _postgres_function_sql(schema: str, function_name: str) -> str:
    sql = S6_MIGRATION.read_text(encoding="utf-8")
    match = re.search(
        rf"CREATE OR REPLACE FUNCTION public\.{re.escape(function_name)}\b"
        rf".*?\$\$;",
        sql,
        flags=re.IGNORECASE | re.DOTALL,
    )
    assert match is not None, f"Could not locate {function_name} in S6 migration."
    return match.group(0).replace("public.", f'"{schema}".')


def test_postgresql_canonicalization_matches_python_for_numeric_edges() -> None:
    dsn = os.environ.get("UMANI_LOCAL_POSTGRES_TEST_DSN")
    if not dsn:
        pytest.skip(
            "Set UMANI_LOCAL_POSTGRES_TEST_DSN to a disposable local PostgreSQL DB."
        )

    psycopg = pytest.importorskip("psycopg")
    from psycopg.conninfo import conninfo_to_dict

    host = conninfo_to_dict(dsn).get("host") or ""
    if host not in {"localhost", "127.0.0.1", "::1"} and not host.startswith("/"):
        pytest.fail(
            "PostgreSQL canonicalization tests only allow a local database host."
        )

    schema = f"s6_parity_{uuid.uuid4().hex}"
    connection = psycopg.connect(dsn)
    try:
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE SCHEMA "{schema}"')
            for name in (
                "audit_genesis_hash",
                "mask_audit_identifier",
                "redact_audit_json",
                "audit_canonical_json",
                "audit_canonical_field",
                "audit_canonical_payload",
            ):
                cursor.execute(_postgres_function_sql(schema, name))

            numeric_values = (
                "1.2300",
                "100",
                "900719925474099312345",
                "-12.3400",
                "-0.000",
                "1e3",
                "1e-8",
                '"line\\nquote\\" café"',
                '[1.2300,-0.0100,0,{"z":2.5000,"a":-3.200}]',
                '{"email":"person@example.com","rejection_reason":"private","amount":1.2300}',
            )
            for raw_json in numeric_values:
                cursor.execute(
                    f'SELECT "{schema}".audit_canonical_json(%s::jsonb)',
                    (raw_json,),
                )
                postgres_value = cursor.fetchone()[0]
                python_value = verifier._canonical_json(
                    json.loads(raw_json, parse_float=Decimal)
                )
                assert postgres_value == python_value

            cursor.execute(f'SELECT "{schema}".audit_canonical_json(NULL::jsonb)')
            assert cursor.fetchone()[0] == "null"

            timestamp = "2026-12-09T01:02:03.123456Z"
            cursor.execute(
                f"""
                SELECT "{schema}".audit_canonical_payload(
                    NULL::text, %s::bigint, %s::text, NULL::uuid, NULL::text,
                    %s::text, %s::text, %s::text, NULL::text, %s::text,
                    %s::text, %s::text, %s::jsonb
                )
                """,
                (
                    1,
                    timestamp,
                    "security.authentication",
                    "login",
                    "auth.users",
                    "success",
                    "verified_supabase_auth",
                    "postgres_parity_test",
                    "{}",
                ),
            )
            postgres_payload = cursor.fetchone()[0]
            row = {
                "sequence_no": 1,
                "created_at": timestamp,
                "actor_user_id": None,
                "actor_identifier": None,
                "event_type": "security.authentication",
                "action": "login",
                "resource": "auth.users",
                "resource_id": None,
                "outcome": "success",
                "source_class": "verified_supabase_auth",
                "provenance": "postgres_parity_test",
                "details": {},
            }
            assert postgres_payload == verifier.canonical_payload(
                row,
                verifier.GENESIS,
            )

            cursor.execute(
                f'SELECT "{schema}".redact_audit_json(%s::jsonb)',
                (
                    '{"contact_number":"09170000000",'
                    '"rejection_reason":"private",'
                    '"nested":{"email":"person@example.com"}}',
                ),
            )
            redacted = json.loads(cursor.fetchone()[0])
            assert redacted == {
                "contact_number": "[REDACTED]",
                "rejection_reason": "[REDACTED]",
                "nested": {"email": "[REDACTED]"},
            }
            cursor.execute(
                f'SELECT "{schema}".mask_audit_identifier(%s)',
                ("person@example.com",),
            )
            assert cursor.fetchone()[0] == "p***@example.com"
    finally:
        connection.rollback()
        connection.close()


def test_modified_audit_entry_is_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    rows[1]["action"] = "delete"
    valid, failure, _summary = verifier.verify_rows(rows)
    assert valid is False
    assert "Modified canonical audit entry" in str(failure)


def test_modified_details_are_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    rows[1]["details"] = {"changed": ["business_name"]}
    valid, failure, _summary = verifier.verify_rows(rows)
    assert valid is False
    assert "Invalid canonical audit data" in str(failure)


def test_modified_actor_identifier_is_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    rows[1]["actor_identifier"] = "other@example.com"
    valid, failure, _summary = verifier.verify_rows(rows)
    assert valid is False
    assert "Modified canonical audit entry" in str(failure)


def test_modified_timestamp_is_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    rows[1]["created_at"] = "2026-12-09T08:00:00.000000+00:00"
    valid, failure, _summary = verifier.verify_rows(rows)
    assert valid is False
    assert "Modified canonical audit entry" in str(failure)


def test_deleted_audit_entry_is_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    valid, failure, _summary = verifier.verify_rows(rows[:-1])
    assert valid is True

    deleted = [rows[0], rows[2]]
    valid, failure, _summary = verifier.verify_rows(deleted)
    assert valid is False
    assert "Missing, deleted, or reordered sequence" in str(failure)


def test_reordered_audit_entries_are_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    reordered = [rows[0], rows[2], rows[1]]
    valid, failure, _summary = verifier.verify_rows(reordered)
    assert valid is False
    assert "Missing, deleted, or reordered sequence" in str(failure)


def test_invalid_hmac_is_detected(monkeypatch) -> None:
    rows = _chain(monkeypatch)
    rows[1]["entry_hash"] = "0" * 64
    valid, failure, _summary = verifier.verify_rows(rows)
    assert valid is False
    assert "Invalid HMAC" in str(failure)


def test_checkpoint_reports_entries_beyond_latest_checkpoint(
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("UMANI_AUDIT_VERIFY_KEY_V1", "test-verification-key")
    monkeypatch.setenv("UMANI_AUDIT_CHECKPOINT_KEY", "test-checkpoint-key")
    rows = _chain(monkeypatch)
    checkpoint_path = tmp_path / "audit-checkpoint.json"
    verifier.create_checkpoint(rows, checkpoint_path)

    previous = rows[-1]["entry_hash"]
    sequence = 4
    row = {
        "id": sequence,
        "sequence_no": sequence,
        "actor_user_id": "actor-id",
        "actor_identifier": "person@example.com",
        "event_type": "data_change",
        "action": "update",
        "resource": "public.buyer_profiles",
        "resource_id": "profile-4",
        "outcome": "success",
        "details": {"changed": ["contact_number"]},
        "created_at": "2026-12-09T07:04:00.000000+00:00",
        "previous_hash": previous,
        "hmac_key_id": "v1",
        "chain_version": 1,
        "source_class": "database_trigger",
        "provenance": "postgres_trigger",
    }
    payload = verifier.canonical_payload(row, previous)
    row["canonical_payload"] = payload
    row["canonical_details"] = verifier._canonical_json(row["details"])
    row["entry_hash"] = hmac.new(
        b"test-verification-key",
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    rows.append(row)

    valid, message = verifier.verify_checkpoint(checkpoint_path, rows)
    assert valid is True
    assert "beyond that checkpoint" in message
