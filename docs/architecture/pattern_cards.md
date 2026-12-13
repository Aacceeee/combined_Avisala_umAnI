# Architecture Pattern Cards

## Scope note: GoF requirement

The supplied course template asks for at least three Gang of Four (GoF)
patterns, with a pattern card and UML class diagram for each. This document
records four patterns evidenced in the project: **Repository**,
**Model-View-ViewModel (MVVM)**, **Service Layer**, and the **Supabase client
simple factory**. The first three are architectural/application patterns. The
factory is implemented as a factory function, not the GoF Factory Method with
subclasses, as noted in the supplied class-diagram image. Do not count it as a
GoF Factory Method unless the instructor accepts the simple-factory variant.
Together, these documented patterns do not establish three GoF patterns.

## Card 1 — Repository

- **Category:** Data-access / architectural pattern.
- **Intent:** Isolate buyer-record operations behind a repository contract.
- **Evidence:** `BuyerRepository` protocol, `InMemoryBuyerRepository`, and
  `SupabaseBuyerRepository` are defined in
  [`buyer_repository.py`](../../src/data/admin_portal/buyer_repository.py).
- **Benefit:** Callers can depend on buyer operations rather than Supabase
  query details; the in-memory implementation supports isolated tests.
- **Trade-off:** Repository boundaries are not uniform across legacy views.

```mermaid
classDiagram
    class BuyerRepository {
        <<Protocol>>
        +list_buyers()
        +add_buyer(buyer)
        +update_buyer(previous, updated)
        +set_buyer_active(profile_id, active)
    }
    class InMemoryBuyerRepository
    class SupabaseBuyerRepository
    BuyerRepository <|.. InMemoryBuyerRepository
    BuyerRepository <|.. SupabaseBuyerRepository
```

## Card 2 — MVVM-style separation

- **Category:** Presentation/application architecture pattern.
- **Intent:** Keep buyer-list state and search behavior out of Flet widgets.
- **Evidence:** [`BuyerRecordsViewModel`](../../src/viewmodels/admin_portal/buyer_viewmodel.py)
  delegates buyer access through `BuyerRepository`; the Admin login flow
  constructs and uses it.
- **Benefit:** The ViewModel is UI-framework independent and can be unit tested.
- **Trade-off:** The separation is partial; not every portal screen uses a
  complete ViewModel structure.

```mermaid
classDiagram
    class BuyerView {
        +render()
        +handle_search(query)
    }
    class BuyerRecordsViewModel {
        -repository: BuyerRepository
        -search_query: str
        +search(query)
        +add_buyer(buyer)
        +update_buyer(previous, updated)
    }
    class BuyerRepository {
        <<Protocol>>
        +list_buyers()
    }
    BuyerView --> BuyerRecordsViewModel
    BuyerRecordsViewModel --> BuyerRepository
```

## Card 3 — Service Layer

- **Category:** Application architecture pattern.
- **Intent:** Centralize reusable workflow and integration behavior behind
  service functions/modules.
- **Evidence:** The project contains service modules including
  [`resource_service.py`](../../src/services/buyer_portal/resource_service.py),
  validation, encryption client, and Farmer AHP/distance services.
- **Benefit:** Reusable business/integration operations can be tested apart
  from UI rendering.
- **Trade-off:** External provider availability and configuration remain
  dependencies; direct view-to-service imports still exist.

```mermaid
classDiagram
    class BuyerPortalView {
        <<presentation boundary>>
    }
    class ResourceService {
        <<module>>
        +contact_number_storage_available()
        +load_own_profile(supabase, user_id)
        +update_own_profile(...)
        +load_current_offer(supabase, buyer_profile_id)
        +deactivate_own_profile(supabase)
        +archive_own_offer(supabase, offer_id)
    }
    class SupabaseClient {
        <<external dependency>>
    }
    BuyerPortalView --> ResourceService
    ResourceService --> SupabaseClient
```

The service operations are module-level functions in
[`resource_service.py`](../../src/services/buyer_portal/resource_service.py);
the diagram shows that module boundary rather than claiming a concrete service
class exists.

## Card 4 — Supabase client simple factory

- **Category:** Creational pattern / simple factory function.
- **Intent:** Centralize Supabase credential selection and construction of
  configured clients for application callers.
- **Evidence:** [`supabase_client.py`](../../src/data/supabase_client.py)
  provides `get_supabase_client()`, which selects credentials through
  `_supabase_credentials()`, builds `ClientOptions`, and delegates client
  construction to the Supabase SDK's `create_client()`. It also provides
  `create_supabase_http_client()` for the configured redirect-guard HTTP
  client.
- **Products:** Supabase `Client`, `ClientOptions`, and the custom HTTP client
  used in the client options.
- **Configuration rule:** `staging` selects the staging URL and publishable
  key; `default`, `development`, and `production` select the main URL and
  publishable key. Missing credentials raise a configuration error, and an
  unsupported environment value raises an error rather than silently falling
  back.
- **Benefit:** Callers use one configuration boundary instead of duplicating
  environment selection and client setup.
- **Trade-off:** `get_supabase_client()` creates a new Supabase client on each
  call; the current design does not cache client instances.
- **GoF note:** This is a simple factory function. It is not the GoF Factory
  Method structure with a creator hierarchy and subclass overrides.

```mermaid
classDiagram
    class ApplicationCallers {
        <<repositories and screens>>
    }
    class SupabaseClientFactory {
        <<module>>
        +SUPABASE_ENVIRONMENT: str
        +SUPABASE_URL: str | None
        +SUPABASE_PUBLISHABLE_KEY: str | None
        +SUPABASE_STAGING_URL: str | None
        +SUPABASE_STAGING_PUBLISHABLE_KEY: str | None
        +get_supabase_client(flow_type): Client
        +create_supabase_http_client(): HttpxClient
        +supabase_credentials_configured(): bool
        -_supabase_credentials(): tuple[str, str]
    }
    class Client {
        <<product>>
    }
    class ClientOptions {
        <<product configuration>>
    }
    class RedirectGuardClient {
        <<HTTP client>>
    }
    class SupabaseSDKCreateClient {
        <<external SDK factory>>
    }
    ApplicationCallers --> SupabaseClientFactory : uses
    SupabaseClientFactory ..> SupabaseSDKCreateClient : delegates
    SupabaseClientFactory ..> ClientOptions : creates
    SupabaseClientFactory ..> RedirectGuardClient : creates
    SupabaseSDKCreateClient ..> Client : returns
```

The diagram represents the module and its dependencies; it does not imply a
`SupabaseClientFactory` Python class exists. `flow_type` currently accepts
`"pkce"` or `"implicit"` and defaults to `"pkce"`. The configured HTTP client
uses a 120-second timeout, follows redirects, and enables HTTP/2.

## GoF completion action

The current cards document real structures but do not establish three GoF
patterns. Do not relabel Repository, MVVM, Service Layer, or the simple factory
as GoF patterns without instructor approval. If the rubric strictly requires
three GoF patterns, identify or implement the remaining patterns with evidence
and provide one verified class diagram per selected pattern.
