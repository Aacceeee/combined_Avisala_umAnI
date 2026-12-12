import re
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "filename",
    [
        "production_buyer_permission_hotfix.sql",
        "production_account_login_lockout.sql",
        "production_login_core_restore.sql",
    ],
)
def test_retired_manual_sql_scripts_fail_closed(filename: str) -> None:
    sql = (ROOT / filename).read_text(encoding="utf-8")

    assert "RAISE EXCEPTION" in sql
    assert "qkxndanevpgpednluixv" not in sql
    assert not re.search(
        r"\b(?:INSERT INTO|UPDATE public\.|DELETE FROM|CREATE TABLE|"
        r"CREATE OR REPLACE|ALTER TABLE|GRANT EXECUTE|DROP POLICY)\b",
        sql,
        re.IGNORECASE,
    )
