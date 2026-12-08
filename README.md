# umAnI

umAnI is a Flet application with farmer, buyer, and administrator portals for
palay offer comparison and buyer management.

> **Checklist note:** The supplied requirements refer to README headings in
> Section 8.2, but that heading list was not included in the screenshots. This
> README uses standard project sections for now and should be reconciled with
> the Section 8.2 image when it is available.

## Features

- Farmer registration, profile and location workflows, buyer comparison, and
  comparison history.
- Buyer registration, offer submission, and profile management.
- Administrator buyer/offer verification and computed dashboard summaries.
- Supabase-backed persistence and Flet responsive layouts.

## Requirements

- Python 3.12 or newer for development.
- Flet 0.86.5 (pinned in `pyproject.toml` and `requirements.txt`).
- A configured Supabase project for live portal workflows.
- Windows 10/11 x64 and the Flet build prerequisites to produce a Windows
  desktop package.

The published Windows package includes its Python runtime and does not require
Python to be installed on the user's computer.

## Setup

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
```

Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in `.env` for live Supabase
access. Set `GEMINI_API_KEY` only when using the Gemini-powered features. Do not
commit `.env`; use only a Supabase publishable key in the client. Never put a
service-role key, password, or token in source code or packaged assets.
Preview account credentials are verified using salted PBKDF2 hashes; passwords
are not embedded as plaintext in the source.

## Run

```powershell
python src\main.py
```

The application entry point is guarded by `if __name__ == "__main__"` and
starts Flet with the assets under `src/assets`.

### Desktop password recovery

The Windows app starts a loopback-only recovery callback at
`http://127.0.0.1:8765/auth/recovery`. Open password-reset email links on the
same Windows device while umAnI is running. The callback validates the
Supabase recovery session and updates the password through Supabase Auth; it
does not store plaintext passwords or use the service-role key.

The local Supabase config allowlists this exact URL. For a hosted project,
add `http://127.0.0.1:8765/auth/recovery` under Supabase Auth's Redirect URLs
allowlist. Reset requests explicitly use this URL; the existing Site URL is
not changed. Hosted redirects, SMTP delivery, and deployment of the updated
Admin user-management Edge Function require separate configuration and
approval. If port 8765 is already occupied, password recovery is unavailable
until the conflict is resolved.

## Data and architecture

Supabase is the app's API integration option. The farmer comparison repository
reads `buyer_profiles` and `buyer_offers`; the `buyer_offers.buyer_id` foreign
key links offers to buyer profiles. Registration creates accounts through
Supabase Auth and its configured profile trigger. Offer submission/review and
profile changes use the existing Supabase RPC/function/query-builder APIs.
Buyer deactivation is a soft-delete so comparison history and audit context are
preserved.

The checked-in migrations extend the existing Supabase project schema. Apply
them with the Supabase CLI from a correctly linked project before deploying.
Do not use raw SQL assembled from user input.

The administrator buyer-record ViewModel in `src/admin_portal/buyer_viewmodel.py`
contains no Flet imports and delegates persistence to
`src/admin_portal/buyer_repository.py`. Several legacy portal screens still
contain orchestration and service calls; see the project checklist and review
those boundaries before extending them.

## Tests and quality

```powershell
python -m ruff check .
python -m pytest -q
python -m pytest --cov=src --cov-report=term-missing:skip-covered --cov-report=xml:build/coverage.xml
```

The GitHub Actions workflow runs Ruff and pytest on Python 3.12 and uploads the
coverage report as a workflow artifact. The test suite uses mocked Supabase
clients and local/in-memory fixtures; tests must not open a Flet window or
contact production services.

## Windows standalone build

With the development environment activated, run:

```powershell
.\scripts\build_windows.ps1
```

The script uses Flet Pack and PyInstaller to build a single-file Windows
desktop executable with its embedded Python runtime, archives it under
`dist/windows/`, and writes the ZIP archive and SHA-256 checksum file under
`dist/`. Test the executable on a clean Windows machine without Python before
distributing it.

## Releases and support

The current application version is **1.0.0**. The project version is sourced
from `src/app_metadata.py`; About displays that same value. For a release, tag
the reviewed main branch with `v1.0.0`, publish the Windows archive and
`SHA256SUMS.txt` on the GitHub Releases page, and include setup instructions
and known system requirements. No GitHub Release has been published yet.

Report bugs through the repository's
[GitHub Issues](https://github.com/Aacceeee/combined_Avisala_umAnI/issues).
Include the app version, operating system, reproducible steps, and redacted
logs; do not attach credentials or personal data.

## Collaboration

Use Conventional Commit messages such as `feat(scope): summary` and
`fix(scope): summary`. Submit feature branches through pull requests and have a
different team member review them before merge. Repository administrators
should enable branch protection requiring a review and passing CI. These
settings and genuine peer reviews must be completed by the team; this local
repository change does not create them.

## Credits and asset attribution

The team roster is intentionally anonymized in the About page. Confirm the
creator and license for each bundled image, font, icon, and other borrowed
snippet in `src/assets` before publishing; add the required attributions here.
No third-party attribution is invented in this document.

## AI use disclosure

AI tools, including Copilot, assisted with code analysis, implementation, and
documentation. Project maintainers remain responsible for reviewing,
validating, and approving the resulting work.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE).
