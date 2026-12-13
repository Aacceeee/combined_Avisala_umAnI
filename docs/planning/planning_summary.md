# Planning Summary

## Effort estimate versus actual

The source values are from the supplied planning screenshots and are recorded
in [`effort_estimates.csv`](effort_estimates.csv). Variance is calculated
consistently as **actual hours − estimated hours**:

- Estimated: **242 hours**
- Actual: **346 hours**
- Net variance: **+104 hours**
- The demo/presentation row is **−2 hours** (6 actual minus 8 estimated). The
  source screenshot shows `+2h`, which is inconsistent with its hours; this
  file corrects the arithmetic.

These are team-reported planning values, not independently audited time logs.

## Risk register

[`risk_register.csv`](risk_register.csv) records the six supplied risks,
likelihood, impact, score, response, and status. Score is the supplied
likelihood × impact product. The entries do not provide probability
percentages or cost-hours, so they are not sufficient inputs for quantified
expected monetary/hour exposure in `tools/pm_toolkit.py`.

## Estimation inputs still needed

Function-point counts and task-level PERT optimistic/most-likely/pessimistic
durations were not supplied. Do not infer or fabricate them. The Function
Points and PERT commands should remain unused until the project provides
reviewed input data; the existing toolkit can then calculate and report those
estimates.
