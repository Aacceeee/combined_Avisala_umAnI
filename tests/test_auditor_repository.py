from __future__ import annotations

from types import SimpleNamespace

import pytest
import flet as ft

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


def _text_values(control) -> list[str]:
    values = []
    if isinstance(control, ft.Text):
        values.append(control.value)
    for child in getattr(control, "controls", None) or []:
        values.extend(_text_values(child))
    content = getattr(control, "content", None)
    if content is not None:
        values.extend(_text_values(content))
    return values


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


def test_auditor_dashboard_displays_records_as_labeled_cards_with_light_theme() -> None:
    record = {
        "id": "comparison-1",
        "created_at": "2026-12-11T05:18:20Z",
        "crop": "Palay",
        "farmer_id": "farmer-1",
        "quantity_kg": 3000,
        "top_buyer_name": "Ranking incomplete",
    }
    supabase = FakeSupabase(SimpleNamespace(data=[record]))
    page = FakePage()

    dashboard.main(page, supabase=supabase, on_shared_logout=lambda: None)

    visible_text = _text_values(page.controls[0])
    assert page.theme_mode == ft.ThemeMode.LIGHT
    assert "Crop: Palay" in visible_text
    assert "Quantity (kg)" in visible_text
    assert "3000" in visible_text
    assert "Top Buyer Name" in visible_text
    assert "Ranking incomplete" in visible_text
    assert str(record) not in visible_text


def test_auditor_repository_rejects_invalid_record_shapes() -> None:
    supabase = FakeSupabase(SimpleNamespace(data=["not-a-record"]))

    with pytest.raises(TypeError, match="invalid data"):
        AuditorRepository(supabase).list_records("farmer_records")
