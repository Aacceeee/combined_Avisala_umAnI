# Architecture Decision and Weighted Comparison

## Weighted decision matrix

Ratings and weights below are transcribed from the supplied project material.
Each rating is on the source's 1–5 scale; weighted total is the sum of
`weight × rating`.

| Criterion | Weight | Single-layer UI | Portal-oriented client + Supabase | Microservices |
|---|---:|---:|---:|---:|
| Implementation fit | 0.30 | 3 | 5 | 2 |
| Development complexity | 0.25 | 4 | 4 | 1 |
| Maintainability | 0.20 | 2 | 4 | 3 |
| Security boundary | 0.15 | 1 | 4 | 5 |
| Deployment effort | 0.10 | 4 | 4 | 1 |
| **Weighted total** | **1.00** | **2.85** | **4.30** | **2.30** |

## ADR-0001: Flet desktop client with Supabase backend

| Field | Decision |
|---|---|
| Status | Implemented according to the project materials. Team approval and decision date remain **to confirm**. |
| Context | The project needs role-specific desktop workflows, authentication, persistent records, and server-side controls without operating a separate custom application server for every feature. |
| Decision | Use Python/Flet for the desktop client; Supabase Auth and PostgreSQL for identity and data; use Supabase RPCs and Edge Functions for selected protected operations. |
| Rationale | The portal-oriented client plus Supabase option received the highest weighted rating (4.30) in the supplied matrix. |
| Consequences | The approach uses managed backend services and central database policies. It depends on correct hosted configuration, migrations, provider availability, and strict separation of client-safe values from server-only secrets. |
| Revisit when | Hosted operations cannot meet security or availability requirements, or deployment/maintenance constraints change enough to alter the weighted comparison. |

## Decision follow-up

Before treating this ADR as formally approved, record the approving team/member
and date. Confirm the current production/target Supabase configuration,
migrations, Edge Functions, provider settings, and secret provisioning; the
decision matrix alone is not deployment evidence.
