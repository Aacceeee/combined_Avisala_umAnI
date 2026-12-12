# Security Scan Findings

## Scan commands

- `bandit -r src scripts` using Bandit 1.9.4.
- `pip-audit -r requirements.txt -r requirements-dev.txt -r requirements-encryption-service.txt` using pip-audit 2.10.1.

## Bandit

The initial scan reported 15 low-confidence `B105` matches and one `B110`
finding.

The `B105` matches are false positives, not embedded credentials:

- `PASSWORD_ICON_ASSET` and `PASSWORD_ASSET` values in the Admin, Buyer, and
  Farmer UI are image filenames.
- `FERNET_TOKEN_PREFIX` is a ciphertext-format marker, not a Fernet key.
- `password_processing` and `password_visible` are UI state flags.
- Empty password values clear transient form state; they are not default
  credentials.
- The `Password` and `Confirm password` strings are form labels.

The affected `B105` expressions have targeted `# nosec B105` annotations.
The scanner's explanatory warnings about those annotations do not indicate
additional findings. The `B110` finding was real: an Admin data-retry callback
swallowed an exception. It now logs the exception, shows a safe user-facing
message, and has a focused regression test.

After these changes, `bandit -r src scripts` reported **no issues identified**.

## pip-audit

The prior scan reported 10 advisory entries for `cryptography==44.0.3`;
repeated entries referred to the same package across overlapping requirement
files. Both direct pins were upgraded to `cryptography==50.0.0` in
`pyproject.toml` and `requirements-encryption-service.txt`.

The audit was rerun with pip-audit 2.10.1 using
`pip-audit -r requirements.txt -r requirements-dev.txt -r requirements-encryption-service.txt`
and returned **No known vulnerabilities found**.
