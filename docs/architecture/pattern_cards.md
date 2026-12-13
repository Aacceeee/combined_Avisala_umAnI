# Architecture Pattern Cards

## Scope note: GoF requirement

The supplied course template asks for at least three Gang of Four (GoF)
patterns, with a pattern card and UML class diagram for each. The three
patterns evidenced in the current project materials are **Repository**,
**Model-View-ViewModel (MVVM)**, and **Service Layer**. They are architectural
or application patterns, not three verified GoF patterns. This document
records the implementation honestly; it does **not** claim that the GoF
requirement is satisfied. Select and document three actual GoF patterns only
after verifying their implementation and obtaining any required course
approval.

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

## GoF completion action

The implementation evidence reviewed here does not establish three GoF
patterns. Do not relabel Repository, MVVM, or Service Layer as GoF patterns.
If the course rubric requires three, identify patterns actually present in
code, add only justified implementation/documentation, and provide one
verified class diagram per selected GoF pattern.
