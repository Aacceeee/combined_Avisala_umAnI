# Architecture Overview

## Context and quality-attribute scenarios

The application is a Python/Flet desktop client for Farmer, Buyer, Admin, and
Auditor workflows. Supabase Auth and PostgreSQL provide backend identity and
persistent data; selected protected operations use Supabase RPCs and Edge
Functions. The following are design targets from the project materials, not
claims that hosted behavior has been independently verified.

| ID | Quality attribute | Stimulus and environment | Target response | Tactic |
|---|---|---|---|---|
| QAS-01 | Security / authorization | An authenticated user attempts to read or modify another account's record during normal use. | Deny every unauthorized attempt; return no fields from the protected record. Verify ownership and role behavior with automated and hosted tests. | Row-level security, server-side ownership checks, least-privilege role policies. |
| QAS-02 | Confidentiality | A user requests another buyer's protected contact value. | Return the value only to an authorized and eligible user; return no contact value to ineligible users. | Retrieve contact data through an Edge Function, decrypt only after authorization, redact by default. |
| QAS-03 | Maintainability | A developer changes Admin buyer-record validation. | Implement the change in the ViewModel/repository without changing view files; run unit tests without launching Flet. | Separate ViewModel and repository from presentation. |
| QAS-04 | Performance | A Farmer requests a comparison for a defined offer dataset. | Measure response time against a documented target and dataset; the project materials do not specify a numeric threshold. | Indexed queries, bounded result sets, caching where appropriate. |
| QAS-05 | Reliability | An external geocoding or AI provider is unavailable. | Preserve persisted data and handle the failure without crashing the workflow. | Validate provider responses, handle errors, make integrations optional where supported. |

QAS response measures are acceptance targets. Automated tests against mocks or
local components do not establish that deployed Supabase policies, functions,
secrets, or provider integrations meet them.

## Component view

```mermaid
flowchart TD
    User[Farmer / Buyer / Admin / Auditor]
    UI[Flet views]
    VM[ViewModels and workflow state]
    Services[Application services]
    Repos[Repository interfaces and adapters]
    Auth[Supabase Auth]
    DB[(Supabase PostgreSQL)]
    RPC[Supabase RPCs and Edge Functions]
    Providers[Geocoding and AI providers]

    User --> UI
    UI --> VM
    UI --> Services
    VM --> Repos
    Services --> Repos
    Repos --> Auth
    Repos --> DB
    Services --> RPC
    RPC --> DB
    Services --> Providers
```

This is a logical view, not a guarantee that every current screen follows the
same dependency direction. The layer-check evidence currently reports 53
cross-layer import findings; see [the checker output](../evidence/check_layers.txt).

## Component interface and security contracts

The contracts below summarize intended behavior and the supplied design
material. A contract marked as a target still requires corresponding tests.

| Component | Inputs | Outputs | Error cases | Security contract |
|---|---|---|---|---|
| Authentication | Credentials, recovery tokens, session context | Authenticated session or recovery result | Invalid credentials, invalid/expired token, provider error | Generic login failures; bounded sessions and throttling; enforce authorization on the server. |
| Farmer preference workflow | Free-text or structured preferences | Validated preference representation | Unsupported preference, malformed provider response, provider unavailable | Validate input and do not treat unvalidated AI output as trusted. |
| Comparison/AHP | Eligible offers, criteria, location when available | Evaluation priorities and comparison result | No alternatives, missing data, invalid matrix | Validate inputs; restrict history by farmer ownership; protect backend records. |
| Buyer offer workflow | Offer fields and authenticated buyer session | Submission result and current status | Invalid offer, unauthorized request, backend failure | Server-side authorization and validation; protected function/RPC operations. |
| Buyer contact protection | Authenticated request and record authorization context | Protected/decrypted contact only when policy permits | Unauthorized role, ineligible buyer, missing record, function error | Authorization before decryption; eligibility checks, encrypted storage, redaction by default. |

## Implementation evidence and open checks

- The project pins Flet and other runtime dependencies in
  [`pyproject.toml`](../../pyproject.toml), and configures the app entry point
  under `src`.
- `BuyerRepository` is a protocol with in-memory and Supabase implementations
  in [`buyer_repository.py`](../../src/data/admin_portal/buyer_repository.py).
- [`BuyerRecordsViewModel`](../../src/viewmodels/admin_portal/buyer_viewmodel.py)
  provides Flet-independent buyer-list state and delegates persistence through
  the repository.
- Some existing views still import data, service, and security modules
  directly. The current layer checker reports 53 findings, so the intended
  dependency direction is not consistently enforced.
- Hosted authorization, RLS ownership, encrypted-contact key provisioning,
  live injection behavior, and deployed login lockout remain blocked or
  unverified in the current traceability evidence.

See [decision and ADR](decision_and_adr.md) and
[pattern cards](pattern_cards.md) for the architecture choice and known
pattern gap.
