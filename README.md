# Combined project: CCCS 106 + CS 319 (IAS Track B1) — umAnI

umAnI is a responsive Flet application for palay farmers, buyers, administrators, and auditors. Farmers can compare buyer offers using price, distance, and payment terms; buyers manage offers; administrators verify users and offers; and auditors have read-only views. The application uses Supabase APIs for authentication and persistence, with database policies, RPCs, and Edge Functions for protected operations.

## Github repository link: [github.com/Aacceeee/combined_Avisala_umAnI](https://github.com/Aacceeee/combined_Avisala_umAnI)

## IAS one-sentence test

For each protected operation, can the team demonstrate that Supabase checks the authenticated identity, required permission, resource ownership where applicable, and recent authentication for sensitive actions, while recording security-relevant events?

## Unlisted project videos

Add the final unlisted YouTube links before submission. Do not publish credentials or personal data in either recording.

| Course component                 | Unlisted video                                                          |
| -------------------------------- | ----------------------------------------------------------------------- |
| CCCS 106 — App Development      | [youtu.be/VyAtL9g-gEI](https://youtu.be/VyAtL9g-gEI)                     |
| CS 319 — IAS Track B1           | [youtu.be/1N8i6Xtil7A](https://youtu.be/1N8i6Xtil7A)                     |
| CS 3110 — Software Engineering | [youtu.be/fjWbzy0Ee6Q](https://youtu.be/fjWbzy0Ee6Q?si=hVWhko3jSANWXHqP) |

## Screenshots

The repository does not currently contain submission screenshots. Add redacted screenshots showing both phone-width and desktop-width layouts before submission. Do not include real account credentials, contact details, or other personal data.

| Viewport      | Screenshot                                     |
| ------------- | ---------------------------------------------- |
| Phone width   | ![phone](docs/screenshots/phone-width.png)     |
| Desktop width | ![desktop](docs/screenshots/desktop-width.png) |

## Problem, organization, and SDG

**Problem.** Palay farmers need to compare buyer offers and their terms; locating current, verified information about price, accepted quantity, payment conditions, and distance can be difficult.

**Organization.** This is a student project by the AVISALA team. No external partner organization is identified in the repository.

**SDG alignment.** The project supports **UN Sustainable Development Goal 2: Zero Hunger** by improving farmers’ access to market information. This is an intended contribution, not a measured impact or guarantee of income or food security.

## Features, integration, and IAS track

- **App Development (CCCS 106):** Flet screens for registration, profiles, buyer offers, farmer comparisons and history, administrator workflows, and auditor views; responsive phone and desktop layouts; Windows packaging.
- **Integration:** Supabase **API** integration (Auth, Postgres through the Supabase client, RLS, RPCs, and Edge Functions). The app does not use a local database as its production persistence layer.
- **IAS (CS 319, Track A):** role and permission checks, resource-ownership rules, session and recent-authentication controls, audit logging, selected contact-field encryption, input validation, dependency scanning, and security tests. See [the security requirements and threat model](docs/security-requirements-and-threat-model.md) and [the test and pentest report](docs/test_and_pentest_report.md).

## Roles and permitted responsibilities

| Role    | Main responsibilities                                                                        | Access boundary                                                             |
| ------- | -------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Farmer  | Manage own profile and location; compare verified buyer offers; view own comparison history. | Own account and permitted comparison data.                                  |
| Buyer   | Manage own buyer profile and submit or maintain offers.                                      | Own profile and offers; protected contact operations use the Edge Function. |
| Admin   | Verify buyers and offers; manage user access; review administrative dashboards.              | Permission-gated; selected sensitive actions require recent authentication. |
| Auditor | Review audit and reporting views.                                                            | Read-only; no ordinary record-management actions.                           |

Server-side policies and function checks are the authorization boundary; hiding a UI control alone is not authorization.

## Architecture

```mermaid
flowchart LR
    user[Farmer, Buyer, Admin, Auditor]
    entry["Flet entry point<br/>src/main.py"]
    views["Role screens<br/>src/views/"]
    vm["UI-independent state<br/>src/viewmodels/"]
    services["Application services<br/>src/services/"]
    data["Supabase client, models,<br/>and repositories<br/>src/data/"]
    security["Authentication, authorization,<br/>audit, and protection<br/>src/security/"]
    supabase["Supabase Auth, Postgres/RLS,<br/>RPCs, and Edge Functions"]

    user --> entry --> views
    views --> vm
    views --> services
    views --> data
    vm --> services
    services --> data
    security --> data
    data --> supabase
```

### Source layout

- `src/main.py` starts the app and handles shared routing and session lifecycle.
- `src/views/` contains role-based Flet screens.
- `src/viewmodels/` contains UI-independent state and commands.
- `src/services/` contains application services, validation, and domain helpers.
- `src/data/` contains the Supabase client, data models, and repositories.
- `src/security/` contains authentication, authorization helpers, audit logging, and data-protection code.
- `supabase/migrations/` and `supabase/functions/` remain in the locations expected by the Supabase CLI.
- `tests/` contains the Python tests; `scripts/` contains build and maintenance tools.

The administrator buyer-record ViewModel is in
[`src/viewmodels/admin_portal/buyer_viewmodel.py`](src/viewmodels/admin_portal/buyer_viewmodel.py)
and delegates persistence to
[`src/data/admin_portal/buyer_repository.py`](src/data/admin_portal/buyer_repository.py).
Some existing screens still coordinate workflows directly; keep new data access,
services, and UI-independent state in their corresponding layers.

## Data privacy and secret storage

| Data or key                      | Where it belongs                                                      | Handling                                                                                                                                                           |
| -------------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Application records and accounts | The configured Supabase project (managed Postgres and Supabase Auth). | The project region is not documented in this repository; confirm it in the Supabase dashboard before submission. Use a development or staging project for testing. |
| Supabase client configuration    | Local `.env` / `.env.staging` files, excluded from Git.           | The client uses a publishable key. Never put a service-role key in the app, source code, package, or README.                                                       |
| Buyer contact-encryption keys    | Supabase Edge Function secrets.                                       | Keep active and historical keys needed for existing ciphertext; do not log keys or plaintext contact data.                                                         |
| Gemini API key                   | Local environment configuration for the desktop app.                  | A key used by a desktop application is accessible to that device’s user; do not treat it as a server-side secret or send sensitive personal data in prompts.      |
| Demo account passwords           | Not in this README or source control.                                 | Share credentials only through the team’s approved private channel.                                                                                               |

Buyer contact updates, offer submissions, and authorized contact views use the
authenticated `buyer-contact-protection` Edge Function. Selected contact fields
use the existing Fernet token format and S7 encrypted profile storage. The
function keys belong in Supabase Function secrets, not in this repository.
Configure `UMANI_FERNET_ACTIVE_KEY_ID` and each required
`UMANI_FERNET_KEY_<ID>` in Supabase Edge Function secrets. Retain historical
keys needed to decrypt existing contact values; do not generate a replacement
for an existing key ID. Deploy with:

```powershell
supabase functions deploy buyer-contact-protection
```

Set `UMANI_CONTACT_PROTECTION_ENABLED=true` only after the Edge Function,
secrets, and required migrations are ready in the selected environment. Before
enabling offer submission or Farmer contact retrieval, confirm S7 and
`20261220000000_secure_buyer_contact_offer_flow.sql` are applied in migration
order. The migration restricts Farmer contact retrieval to active, verified
Buyers with a current verified offer; contact values are not copied into
comparison snapshots. The project’s deployment history and remaining
verification gaps are summarized in the
[security documents](docs/security-requirements-and-threat-model.md).

The Windows password-recovery callback uses
`http://127.0.0.1:8765/auth/recovery`. For hosted projects, that exact URL must
be allowlisted in Supabase Auth. Reset requests explicitly use this URL; the
existing Site URL is not changed. Hosted redirects, SMTP delivery, key
provisioning, and function settings require separate verification. Password
recovery is unavailable while another process occupies port 8765.

## Download and install

**Release page:** [GitHub Releases](https://github.com/Aacceeee/combined_Avisala_umAnI/releases). No public GitHub release is currently documented; the local `dist/` build output is not a published download.

The available packaging script targets **Windows 10/11 x64**. A packaged
Windows app includes its Python runtime. Running from source requires Python
3.12 or newer and an internet connection to the configured Supabase project.
There is no macOS/Linux packaging script in this repository; those platforms
can run from source if Flet’s platform requirements are met.

When a release is published, download its ZIP and `SHA256SUMS.txt` from the
same release. Verify the archive before installation:

```powershell
Get-FileHash .\umani-windows-v1.0.0.zip -Algorithm SHA256
```

Compare the displayed SHA-256 value with the matching line in
`SHA256SUMS.txt`. On macOS/Linux, use `shasum -a 256 <archive.zip>` or
`sha256sum <archive.zip>`.

## Set up the environment and run from source

Use a development or staging Supabase project. The repository currently has no
`scripts/seed_demo.py`; the fictional accounts reported in the production
project are not a reproducible staging seed and must not be reseeded by these
instructions.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
Copy-Item .env.example .env.staging
```

### macOS/Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
cp .env.example .env.staging
```

Edit the local environment files with **staging-only** values:

1. Keep `SUPABASE_ENVIRONMENT=staging` in `.env`.
2. Set `SUPABASE_STAGING_URL` and `SUPABASE_STAGING_PUBLISHABLE_KEY` in `.env.staging`.
3. Add `GEMINI_STAGING_API_KEY` only if you need Gemini features.
4. Leave `UMANI_CONTACT_PROTECTION_ENABLED=false` until the staging Edge Function, required secrets, and migrations are ready.

Staging mode does not fall back to production credentials. Do not commit
`.env` or `.env.staging`, and do not use a production service-role key in a
desktop client.

## Software Engineering (CS 3110)

- **Capstone manuscript (PDF):** [docs/CS3110_<TeamName></teamname>_Capstone_Manuscript.pdf](<docs/CS3110_<TeamName></teamname>_Capstone_Manuscript.pdf>)
- **Self-review issues (milestone M2):** <link to the GitHub issues filtered by the `self-review` label>

### How the evidence files were produced

Run from the repository root with the virtual environment active:

```powershell
python -m coverage run --branch -m pytest -q > docs/evidence/pytest.txt
python -m coverage report -m --include="src/services/*"> docs/evidence/coverage.txt
python tools/check_layers.py src > docs/evidence/check_layers.txt
python tools/trace_check.py docs/testing/requirements.csv docs/testing/test_cases.csv > docs/evidence/trace_check.txt
```

Our team reports that fictional accounts already exist in the production
Supabase project. Do not use production accounts for automated tests or run a
seeding command against production. No seed script is currently present, so
reproducible staging account setup remains a project task. 

### Run the app

```powershell
flet run src\main.py
```

On macOS/Linux:

```bash
flet run src/main.py
```

The entry point is `src/main.py`; assets are under `src/assets/`.

## Tests and security scans

Install the tools with `requirements-dev.txt`, then run:

```powershell
ruff check .
pytest -q
pytest --cov=src --cov-report=term-missing:skip-covered --cov-report=xml:build/coverage.xml
bandit -r src scripts
pip-audit -r requirements.txt -r requirements-dev.txt -r requirements-encryption-service.txt
```

GitHub Actions runs Ruff, Bandit, pytest with coverage, and `pip-audit` on
Python 3.12. Review scan output and resolve or formally document findings;
listing a scan command is not evidence that the scan is clean. The test suite
uses mocked Supabase clients and local/in-memory fixtures and must not contact
production services.

## Build the package

The supported package build is Windows x64. From an activated Python 3.12
environment on Windows PowerShell, run:

```powershell
.\scripts\build_windows.ps1
```

The script calls `flet pack src\main.py`, creates
`dist\windows\umani.exe`, archives it as
`dist\umani-windows-v<version>.zip`, and writes
`dist\SHA256SUMS.txt`. These local `dist/` files are ignored by Git; publish
them through a reviewed GitHub Release before describing them as downloads.

## Definition of done and collaboration

A feature is done when:

- its acceptance criteria are met and directly related documentation is updated;
- `ruff check .`, the relevant pytest suite, Bandit, and `pip-audit` have been run and their results reviewed;
- security-sensitive changes have focused tests and do not expose secrets or production personal data;
- the change is on a topic branch, reviewed by another team member, and merged only after required CI checks pass.

Use Conventional Commit subjects such as `feat(scope): summary` or
`fix(scope): summary`. Open a pull request from a feature branch; do not merge
unreviewed work directly to the main branch. Repository branch-protection
settings must be verified by an administrator; this README does not prove that
they are enabled.

## Team roles and feature ownership

Confirm names and ownership with the team before submission. Commit history
alone does not establish who currently owns or completed a feature.

| Project responsibility       | Feature area                                                                      | Owner(s)             |
| ---------------------------- | --------------------------------------------------------------------------------- | -------------------- |
| App Development              | Flet UI, responsive layouts, navigation, and Windows package                      | Marc Ace Evangelista |
| IAS / security               | Authorization, session controls, audit evidence, encryption, and security testing | Mark Paul Calvelo    |
| Supabase / backend           | Schema migrations, RLS, RPCs, and Edge Functions                                  | Mark Paul Calvelo    |
| QA / documentation / release | Test evidence, README, demo materials, and release checklist                      | Janline Lerio        |

## Credits, license, and AI disclosure

The repository is distributed under the [MIT License](LICENSE). The creator
and license for every bundled image, font, icon, and borrowed snippet must be
confirmed before release; the repository does not invent missing attribution.

See the team’s
[Contribution and AI-Use Statement](docs/contribution_and_ai_statement.md)
for Git contribution evidence and the project’s AI-use disclosure. Contributors
must review and accept responsibility for submitted work.

## Known limitations and submission checklist

- `scripts/seed_demo.py` does not exist; production demo accounts do not provide repeatable staging data.
- The Supabase project region and hosted deployment settings must be confirmed by the project maintainers.
- The desktop Gemini integration’s API key is accessible to the device user; use a server-side proxy if it must remain confidential.
