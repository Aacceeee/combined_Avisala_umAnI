from __future__ import annotations

from collections.abc import Mapping

from supabase import Client

from security.audit_logging import record_permission_denial

AUDITOR_DATASETS = {
    "Farmer records": "farmer_records",
    "Buyer records": "buyer_records",
    "Buyer offers and statuses": "buyer_offers",
    "Comparisons": "comparisons",
    "Comparison results": "comparison_results",
    "Audit logs": "audit_logs",
    "Authentication and authorization events": "audit_events",
}


class AuditorRepository:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def list_records(self, dataset_name: str) -> list[Mapping[str, object]]:
        if dataset_name not in AUDITOR_DATASETS.values():
            raise ValueError(f"Unsupported Auditor dataset: {dataset_name}.")

        try:
            if dataset_name == "audit_events":
                response = self._supabase.rpc("auditor_read_events").execute()
            else:
                response = self._supabase.rpc(
                    "auditor_read_records",
                    {"dataset_name": dataset_name},
                ).execute()
        except Exception as error:
            if (
                getattr(error, "code", None) == "42501"
                or "42501" in str(error)
            ):
                record_permission_denial(
                    self._supabase,
                    {
                        "farmer_records": "audit.farmer_records.read",
                        "buyer_records": "audit.buyer_records.read",
                        "buyer_offers": "audit.buyer_offers.read",
                        "comparisons": "audit.comparisons.read",
                        "comparison_results": "audit.comparisons.read",
                        "audit_logs": "audit.logs.read",
                        "audit_events": "audit.logs.read",
                    }[dataset_name],
                    dataset_name,
                )
            raise
        records = getattr(response, "data", None)
        if not isinstance(records, list) or any(
            not isinstance(record, Mapping) for record in records
        ):
            raise TypeError("The Auditor records endpoint returned invalid data.")
        return records
