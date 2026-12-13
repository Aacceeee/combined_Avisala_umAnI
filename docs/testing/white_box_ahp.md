# White-Box Test Design: Saaty Judgment Canonicalization

## Candidate function

[`ahp.py`](../../src/services/farmer_portal/ahp.py) (function
`_saaty_value_and_reciprocal`, line 200) converts a judgment to a finite
number, searches the configured canonical
Saaty intensity/reciprocal pairs using `math.isclose`, returns the matching
pair, or raises `ValueError` if no supported judgment matches.

## Control-flow graph

```text
                  +-------------------------+
                  | 1 Start                  |
                  +------------+------------+
                               |
                  +------------v------------+
                  | 2 Convert/validate input |
                  +------------+------------+
                               |
                  +------------v------------+
            +---->| 3 Candidate remains?     |---- no ----+
            |     +------------+------------+             |
            |                  | yes                       |
            |     +------------v------------+              |
            |     | 4 math.isclose match?   |              |
            |     +------+------------+----+              |
            |            | yes        | no                 |
            |  +---------v----+   +----v-----------+       |
            |  | 5 Return pair|   | 6 Next item    |-------+
            |  +---------+----+   +----------------+       |
            |            |                              +--v-----------+
            |            |                              | 7 Raise      |
            |            |                              | ValueError   |
            |            |                              +------+-------+
            |            +------------------+-----------------+
                                               |
                                      +--------v--------+
                                      | 8 Exit          |
                                      +-----------------+
```

The input-conversion helper has its own internal branches; for this analysis,
node 2 is treated as one call boundary. The graph focuses on the candidate
function's explicit `for` and `if` decisions.

## Cyclomatic complexity

For the graph above:

- Nodes, `N = 8`
- Edges, `E = 9`
- Connected components, `P = 1`
- `V(G) = E - N + 2P = 9 - 8 + 2 = 3`
- This agrees with the decision-count form: two decision points plus one.

## Independent basis paths and test mapping

| Path | Route | Test evidence |
|---|---|---|
| P1 | Start → conversion → loop has candidate → first comparison matches → return → exit | `test_saaty_all_values_and_canonical_reciprocals` with `intensity=1` covers the first canonical intensity. |
| P2 | Start → conversion → candidate comparison does not match → continue → a later candidate matches → return → exit | `test_saaty_all_values_and_canonical_reciprocals` with `intensity=3` covers a later canonical candidate. |
| P3 | Start → conversion → comparisons do not match → loop exhausted → `ValueError` → exit | `test_saaty_canonicalization_snaps_within_tolerance_and_rejects_outside` checks out-of-tolerance values; `test_build_criteria_matrix_rejects_missing_and_invalid_judgments` also includes unsupported numeric input. |

These are basis paths, not a claim that every loop iteration is separately
enumerated. The parameterized test `test_saaty_all_values_and_canonical_reciprocals`
also exercises all forward intensities from 1 through 9 and reciprocal values
for 2 through 9. The focused test module is
[`test_farmer_ahp.py`](../../tests/test_farmer_ahp.py); the focused run result
is recorded in [`../evidence/ahp_pytest.txt`](../evidence/ahp_pytest.txt).
