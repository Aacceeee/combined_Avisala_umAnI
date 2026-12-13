from __future__ import annotations

from types import SimpleNamespace

import pytest

from views.auditor_portal import dashboard
from data.auditor_portal.repository import AuditorRepository


class FakeSupabase:
    def __init__(self, response) -> None:
        self.response = response
        self.calls = []

    def rpc(self, name, params=None):
        self.calls.append((name, params))
        return SimpleNamespace(execute=lambda: self.response)


class FakePage:
    def __init__(self) -> None:
        self.controls = []
        self.updates = 0

    def clean(self) -> None:
        self.controls.clear()

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        self.updates += 1


def test_auditor_repository_reads_only_named_datasets_through_checked_rpc() -> None:
    supabase = FakeSupabase(SimpleNamespace(data=[{"id": "row-1"}]))

    records = AuditorRepository(supabase).list_records("audit_logs")

    assert records == [{"id": "row-1"}]
    assert supabase.calls == [
        ("auditor_read_records", {"dataset_name": "audit_logs"})
    ]


def test_auditor_repository_reads_authentication_audit_events() -> None:
    supabase = FakeSupabase(SimpleNamespace(data=[{"event_type": "security.authentication"}]))

    records = AuditorRepository(supabase).list_records("audit_events")

    assert records == [{"event_type": "security.authentication"}]
    assert supabase.calls == [("auditor_read_events", None)]


def test_auditor_repository_rejects_unknown_dataset_before_rpc() -> None:
    supabase = FakeSupabase(SimpleNamespace(data=[]))

    with pytest.raises(ValueError, match="Unsupported Auditor dataset"):
        AuditorRepository(supabase).list_records("settings")

    assert supabase.calls == []


def test_auditor_dashboard_loads_read_only_data_through_the_auditor_rpc() -> None:
    supabase = FakeSupabase(SimpleNamespace(data=[{"user_id": "farmer-1"}]))
    page = FakePage()

    dashboard.main(page, supabase=supabase, on_shared_logout=lambda: None)

    assert supabase.calls == [
        ("auditor_read_records", {"dataset_name": "farmer_records"})
    ]
    assert len(page.controls) == 1
    assert page.updates == 1


def test_auditor_repository_rejects_invalid_record_shapes() -> None:
    supabase = FakeSupabase(SimpleNamespace(data=["not-a-record"]))

    with pytest.raises(TypeError, match="invalid data"):
        AuditorRepository(supabase).list_records("farmer_records")
