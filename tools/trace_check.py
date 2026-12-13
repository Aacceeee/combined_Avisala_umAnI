"""
Check requirement-to-test traceability CSV files.

Usage: python tools/trace_check.py docs/testing/requirements.csv docs/testing/trace_test_cases.csv

requirements.csv columns: req_id,description
test_cases.csv columns: test_id,req_ids,status
req_ids are separated by ';'. Valid statuses are PASS, FAIL, BLOCKED, NOT RUN.
Exit code 0 means all requirements are covered by passing tests and every test
references a known requirement; exit code 1 means traceability is incomplete.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path


VALID_STATUS = {"PASS", "FAIL", "BLOCKED", "NOT RUN"}


def read_rows(path: str) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: missing CSV header.")
        return [
            {
                (key or "").strip(): (value or "").strip()
                for key, value in row.items()
            }
            for row in reader
        ]


def require_columns(
    rows: list[dict[str, str]],
    path: str,
    required: set[str],
) -> None:
    if rows:
        actual = set(rows[0])
    else:
        with Path(path).open(newline="", encoding="utf-8-sig") as handle:
            actual = {name.strip() for name in (csv.DictReader(handle).fieldnames or [])}
    missing = required - actual
    if missing:
        raise ValueError(f"{path}: missing column(s): {', '.join(sorted(missing))}")


def unique_ids(
    rows: list[dict[str, str]],
    field: str,
    label: str,
) -> tuple[dict[str, dict[str, str]], list[str]]:
    indexed: dict[str, dict[str, str]] = {}
    errors: list[str] = []
    for line, row in enumerate(rows, start=2):
        identifier = row.get(field, "").strip()
        if not identifier:
            errors.append(f"{label} row {line}: {field} is empty.")
        elif identifier in indexed:
            errors.append(f"{label} row {line}: duplicate {field} '{identifier}'.")
        else:
            indexed[identifier] = row
    return indexed, errors


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2

    try:
        requirement_rows = read_rows(argv[1])
        test_rows = read_rows(argv[2])
        require_columns(requirement_rows, argv[1], {"req_id", "description"})
        require_columns(test_rows, argv[2], {"test_id", "req_ids", "status"})
        requirements, errors = unique_ids(
            requirement_rows, "req_id", "Requirements"
        )
        tests, test_errors = unique_ids(test_rows, "test_id", "Test cases")
        errors.extend(test_errors)
        if not requirements:
            errors.append("Requirements CSV has no requirement rows.")
        if not tests:
            errors.append("Test cases CSV has no test rows.")
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        print(f"ERROR: {error}")
        return 2

    links: dict[str, list[str]] = {}
    statuses: dict[str, str] = {}
    bad_status: list[str] = []
    unknown_requirements: dict[str, list[str]] = {}
    for test_id, test in tests.items():
        linked_ids = [
            req_id.strip()
            for req_id in test.get("req_ids", "").split(";")
            if req_id.strip()
        ]
        links[test_id] = linked_ids
        status = test.get("status", "").upper()
        statuses[test_id] = status
        if status not in VALID_STATUS:
            bad_status.append(test_id)
        unknown = [req_id for req_id in linked_ids if req_id not in requirements]
        if unknown:
            unknown_requirements[test_id] = unknown
        if not linked_ids:
            errors.append(f"Test case '{test_id}' has no requirement links.")

    linked_by_requirement = {
        req_id: [
            test_id
            for test_id, linked_ids in links.items()
            if req_id in linked_ids
        ]
        for req_id in requirements
    }

    width = max(
        [len(", ".join(test_ids)) for test_ids in linked_by_requirement.values()]
        + [5]
    ) + 2
    print(f"{'Requirement':<16}{'Tests':<{width}}Result")
    untested: list[str] = []
    not_passing: list[str] = []
    for req_id, linked_tests in linked_by_requirement.items():
        if not linked_tests:
            untested.append(req_id)
            result = "NOT TESTED"
        elif any(statuses.get(test_id) != "PASS" for test_id in linked_tests):
            not_passing.append(req_id)
            result = "NOT YET PASSING"
        else:
            result = "VERIFIED"
        print(f"{req_id:<16}{', '.join(linked_tests) or '-':<{width}}{result}")

    counts = Counter(statuses.values())
    executed = counts["PASS"] + counts["FAIL"]
    linked_count = len(requirements) - len(untested)
    coverage = 100 * linked_count / max(len(requirements), 1)
    pass_rate = 100 * counts["PASS"] / max(executed, 1)

    print()
    print(f"Requirement test coverage : {coverage:.1f}%")
    print(f"Test pass rate (executed) : {pass_rate:.1f}%  {dict(sorted(counts.items()))}")
    print(f"Untested requirements     : {untested or 'none'}")
    print(f"Requirements not passing  : {not_passing or 'none'}")
    print(f"Unknown requirement links : {unknown_requirements or 'none'}")
    print(f"Invalid status values     : {bad_status or 'none'}")
    if errors:
        print("Input errors:")
        for error in errors:
            print(f"  {error}")

    failed = bool(
        untested
        or not_passing
        or unknown_requirements
        or bad_status
        or errors
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
