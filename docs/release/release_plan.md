# Release Plan

## Release identification

- Application version in [`src/app_metadata.py`](../../src/app_metadata.py):
  **1.0.0**.
- Release source: reviewed `main` branch, per the supplied release checklist.
- Distribution target: Windows standalone package.
- The version and checklist are not evidence that a release has been approved
  or published.

## Release gates

1. Review and approve the intended `main` branch contents.
2. Confirm semantic version and release notes; current project version is
   `1.0.0`.
3. In the documented Python 3.12 environment, run Ruff and the complete
   `pytest` suite. Record exact commands and results.
4. In the target Supabase environment, verify migrations in order, deployed
   Edge Functions, required secrets, provider configuration, and authorization
   behavior. Do not include secret values in release evidence.
5. Build the Windows package using [`scripts/build_windows.ps1`](../../scripts/build_windows.ps1).
6. Install and exercise the executable on a clean supported Windows machine
   without Python installed.
7. Obtain explicit release approval before publishing the archive and its
   SHA-256 checksum.
8. Document the previous approved package/configuration and a rollback
   procedure before enabling the release.

## Build outputs

The repository build script creates a Windows executable under `dist/windows`,
an archive named for the version under `dist`, and `dist/SHA256SUMS.txt`.
Generated output must be checked for correctness and should not be committed
unless the project release process explicitly requires it.

## Readiness status

Release readiness is **not established by this document**. Hosted migration,
function, secret, provider, clean-machine installation, approval, and rollback
checks must be completed and evidenced for the target release.
