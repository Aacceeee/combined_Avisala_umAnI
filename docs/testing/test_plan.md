# Test Plan

## Scope and approach

The umAnI application includes Farmer, Buyer, Admin, and Auditor portals.
Testing covers authentication, buyer and offer workflows, Farmer preferences
and comparisons, authorization boundaries, data protection, and supporting
integrations. The plan combines automated unit/integration/system checks with
manual system and user-acceptance testing.

## Levels, tools, and environment

| Level | Scope | Tools / evidence |
|---|---|---|
| Unit | Pure calculations, validation, ViewModels, repositories and services | `pytest`, `Coverage.py` |
| Integration | Application components and mocked/backend interfaces | `pytest`; live hosted checks remain separately identified |
| System | End-to-end portal workflows and authorization behavior | Manual cases in [`test_cases.csv`](test_cases.csv) and automated evidence |
| UAT | Representative users exercise user-facing workflows | Results below are team-reported from supplied project screenshots |

The project materials specify Python 3.12, Flet 0.86.5, Windows, and a
Supabase/PostgreSQL backend. `pyproject.toml` requires Python `>=3.12`.
Automated test counts and repository coverage reports are recorded in
[`../evidence/pytest.txt`](../evidence/pytest.txt) and
[`../evidence/coverage_overall.txt`](../evidence/coverage_overall.txt).
The supplied materials do not establish that the current local test run used
Python 3.12; verify the interpreter version when reproducing.

## Acceptance criteria and current status

| Criterion | Target | Current evidence/status |
|---|---|---|
| Must functional requirements | 100% of 23 must requirements verified | Screenshot reports `REQ-F-306` unverified and verification of other requirements ongoing. Target not met. |
| Automated tests | No failing tests | Repository evidence reports 1,180 passed, 3 skipped, 0 failed (1,183 total). |
| Overall coverage | 80% | Current `coverage_overall.txt` reports 68% overall; target not met. |
| Focused service/ViewModel coverage | Project screenshot reports 71% | The focused report covers 2,469 statements and 1,024 branches at 71%; this is not the overall project coverage. |
| UAT | At least 3 representative users | Screenshot reports 3 users tested. This is team-reported and was not independently reproduced. |
| Defects | Record found/closed counts | Screenshot reports 2 found / 2 closed; this is team-reported. |

The supplied test-plan screenshot labels 71% as overall coverage; the checked-in
overall report shows 68%. Use 68% as overall and 71% only for the focused
service/ViewModel measurement unless the report inputs are reconciled.

## Manual system cases

The six cases in [`test_cases.csv`](test_cases.csv) transcribe the supplied
manual-test screenshot. Its actual-result value (“Run”) and Pass status are
reported results, not independently verified observations in this task.
Requirement IDs in those cases refer to the project's functional/nonfunctional
SRS and are distinct from the `SR-*` security requirements used by the
traceability checker.

## Security requirement trace

[`requirements.csv`](requirements.csv) and
[`trace_test_cases.csv`](trace_test_cases.csv) are the machine-readable input
pair for `tools/trace_check.py`. They cover all seven listed `SR-*` IDs, but
coverage means linked tests, not verified passing requirements. Current
evidence reports nine PASS, five BLOCKED, two NOT RUN; all seven security
requirements are therefore not yet fully passing. See
[`../evidence/trace_check.txt`](../evidence/trace_check.txt).

## White-box analysis

The AHP white-box candidate and its control-flow analysis are documented in
[`white_box_ahp.md`](white_box_ahp.md).
