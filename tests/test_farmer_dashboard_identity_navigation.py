from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import flet as ft

from views.farmer_portal import comparison_history, farmer_dashboard, farmer_profile
from views.farmer_portal import comparison_records


class FakeProfileQuery:
    def __init__(self) -> None:
        self.filters: list[tuple[str, str]] = []
        self.selected_columns: str | None = None

    def select(self, columns: str) -> FakeProfileQuery:
        self.selected_columns = columns
        return self

    def eq(self, column: str, value: str) -> FakeProfileQuery:
        self.filters.append((column, value))
        return self

    def maybe_single(self) -> FakeProfileQuery:
        return self

    def execute(self) -> SimpleNamespace:
        return SimpleNamespace(
            data={
                "phone_number": "09123456789",
                "location": "Pili, Camarines Sur",
                "created_at": datetime(2026, 10, 1),
            }
        )


class FakeSupabase:
    def __init__(
        self,
        user_metadata: dict[str, str] | None = None,
        comparison_rows: list[dict[str, object]] | None = None,
        auth_user_id: str = "janline-user-id",
        comparison_query_fails: bool = False,
    ) -> None:
        self.profile_query = FakeProfileQuery()
        self.comparison_query = FakeComparisonQuery(
            comparison_rows or [],
            fail=comparison_query_fails,
        )
        self.auth = SimpleNamespace(
            get_user=lambda: SimpleNamespace(
                user=SimpleNamespace(
                    id=auth_user_id,
                    user_metadata=user_metadata or {"full_name": "Janline"},
                )
            )
        )

    def rpc(self, function_name: str, _arguments=None):
        if function_name != "has_permission":
            raise AssertionError(f"Unexpected RPC: {function_name}")

        class FakeRpcQuery:
            def execute(inner_self) -> SimpleNamespace:
                return SimpleNamespace(data=True)

        return FakeRpcQuery()

    def table(
        self, table_name: str
    ) -> FakeProfileQuery | FakeComparisonQuery:
        if table_name == "farmer_profiles":
            return self.profile_query
        if table_name == "comparisons":
            return self.comparison_query
        raise AssertionError(f"Unexpected table: {table_name}")


class FakeComparisonQuery:
    def __init__(
        self,
        rows: list[dict[str, object]],
        *,
        fail: bool = False,
    ) -> None:
        self.rows = rows
        self.fail = fail
        self.filters: list[tuple[str, str]] = []
        self.selected_columns: str | None = None

    def select(self, columns: str) -> FakeComparisonQuery:
        self.selected_columns = columns
        return self

    def eq(self, column: str, value: str) -> FakeComparisonQuery:
        self.filters.append((column, value))
        return self

    def order(self, column: str, *, desc: bool) -> FakeComparisonQuery:
        assert column == "created_at"
        assert desc is True
        return self

    def execute(self) -> SimpleNamespace:
        if self.fail:
            raise RuntimeError("comparison query failed")
        return SimpleNamespace(data=self.rows)


class FakePage:
    def __init__(self) -> None:
        self.width = 1366
        self.height = 900
        self.controls: list[ft.Control] = []

    def add(self, *controls: ft.Control) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass


def walk(control: ft.Control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from walk(child)


def test_profile_lookup_uses_authenticated_user_id() -> None:
    supabase = FakeSupabase()

    profile = farmer_profile.load_farmer_profile(supabase)

    assert profile.name == "Janline"
    assert profile.user_id == "janline-user-id"
    assert supabase.profile_query.filters == [("user_id", "janline-user-id")]
    assert supabase.profile_query.selected_columns == (
        "phone_number,location,created_at"
    )
    assert profile.total_comparisons is None
    assert profile.crop_preference is None


def test_dashboard_uses_first_name_from_registered_full_name() -> None:
    page = FakePage()
    supabase = FakeSupabase({"full_name": "Pedro de la Cruz"})

    farmer_dashboard.main(page, supabase=supabase)

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Pedro!" in text_values
    assert "Farmer!" not in text_values


def test_dashboard_without_authenticated_client_does_not_show_sample_history() -> None:
    page = FakePage()

    farmer_dashboard.main(page)

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "DEF Traders" not in text_values
    assert "Mark!" not in text_values
    assert "No recent comparisons yet." in text_values


def test_dashboard_displays_authenticated_farmer_name() -> None:
    page = FakePage()

    farmer_dashboard.main(page, supabase=FakeSupabase())

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Janline!" in text_values
    assert "Mark!" not in text_values


def test_authenticated_dashboard_shows_empty_saved_comparison_history() -> None:
    page = FakePage()

    farmer_dashboard.main(page, supabase=FakeSupabase())

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "No recent comparisons yet." in text_values
    assert "DEF Traders" not in text_values
    assert "ABC Traders" not in text_values


def test_desktop_recent_empty_state_starts_a_comparison() -> None:
    start_events = []
    dashboard = farmer_dashboard.build_responsive_dashboard(
        1366,
        900,
        records=(),
        on_start=start_events.append,
    )
    start_control = next(
        control
        for control in walk(dashboard)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Start your first comparison" in {
            child.value
            for child in walk(control)
            if isinstance(child, ft.Text)
        }
    )

    start_control.on_click(None)

    assert len(start_events) == 1


def test_dashboard_does_not_report_empty_history_when_the_query_fails() -> None:
    page = FakePage()

    farmer_dashboard.main(
        page,
        supabase=FakeSupabase(comparison_query_fails=True),
    )

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Comparison history could not be loaded." in text_values
    assert "No recent comparisons yet." not in text_values


def test_authenticated_dashboard_displays_only_saved_comparisons() -> None:
    page = FakePage()
    supabase = FakeSupabase(
        comparison_rows=[
            {
                "id": "saved-comparison-id",
                "crop": "Palay",
                "quantity_kg": 1500,
                "location": "Nabua",
                "created_at": "2026-11-20T08:30:00Z",
            }
        ]
    )

    farmer_dashboard.main(page, supabase=supabase)

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Palay · 1,500 kg" in text_values
    assert "Not available" in text_values
    assert "DEF Traders" not in text_values
    assert supabase.comparison_query.filters == [
        ("farmer_id", "janline-user-id")
    ]


def test_dashboard_shows_the_three_newest_saved_comparisons() -> None:
    page = FakePage()
    page.width = 393
    page.height = 852
    supabase = FakeSupabase(
        comparison_rows=[
            {
                "id": f"comparison-{quantity}",
                "crop": "Palay",
                "quantity_kg": quantity,
                "location": "Nabua",
                "created_at": f"2026-11-{quantity // 1000 + 10:02d}T08:30:00Z",
            }
            for quantity in (1000, 2000, 3000, 4000, 5000)
        ]
    )

    farmer_dashboard.main(page, supabase=supabase)

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Palay · 5,000 kg" in text_values
    assert "Palay · 4,000 kg" in text_values
    assert "Palay · 3,000 kg" in text_values
    assert "Palay · 2,000 kg" not in text_values
    assert "Palay · 1,000 kg" not in text_values


def test_desktop_navigation_items_use_their_callbacks() -> None:
    callbacks = {
        label: lambda _event: None
        for label in ("Home", "History", "Profile", "Settings")
    }

    navigation = farmer_dashboard.build_desktop_nav(
        1,
        on_home=callbacks["Home"],
        on_history=callbacks["History"],
        on_profile=callbacks["Profile"],
        on_settings=callbacks["Settings"],
    )

    items = navigation.content.controls
    assert items[0].on_click is callbacks["Home"]
    assert items[1].on_click is callbacks["History"]
    assert items[2].on_click is callbacks["Profile"]
    assert items[3].on_click is callbacks["Settings"]


def test_recent_comparison_buyer_badge_opens_its_record() -> None:
    selected_records = []
    records = (
        comparison_records.SAMPLE_COMPARISONS[0],
        comparison_records.SAMPLE_COMPARISONS[-1],
    )

    for record in records:
        card = farmer_dashboard._recent_comparison_card(
            record,
            width=330,
            height=100,
            scale=1,
            on_open=lambda selected: lambda _event: selected_records.append(
                selected
            ),
        )
        badge_gesture = next(
            control
            for control in walk(card)
            if isinstance(control, ft.GestureDetector)
        )
        badge = badge_gesture.content
        hover_target = SimpleNamespace(
            bgcolor=badge.bgcolor,
            update=lambda: None,
        )

        assert badge_gesture.mouse_cursor == ft.MouseCursor.CLICK
        assert badge.tooltip == f"View {record.top_buyer} comparison details"
        assert badge.on_click is not None
        badge.on_hover(SimpleNamespace(control=hover_target, data="true"))
        assert hover_target.bgcolor == "#B7D2B1"
        badge.on_hover(SimpleNamespace(control=hover_target, data="false"))
        assert hover_target.bgcolor == "#A7C6A0"
        badge.on_click(None)

    assert selected_records == list(records)


def test_history_details_use_saved_buyer_snapshot_instead_of_sample_buyers() -> None:
    page = FakePage()
    record = comparison_records.ComparisonRecord(
        id="saved-record",
        crop="Palay",
        quantity_kg=500,
        location="Pili, Camarines Sur",
        compared_on=datetime(2026, 12, 8).date(),
        top_buyer="Current Buyer",
        top_buyer_id="buyer-profile-id",
        distance_km=12.34,
        buyer_results=(
            comparison_records.ComparisonBuyerRecord(
                buyer_id="buyer-profile-id",
                offer_id="buyer-offer-id",
                name="Current Buyer",
                location="Buyer town",
                distance_km=12.34,
                price_per_kg="23.50",
                price="₱23.50 / kg",
                payment="Bank transfer",
                accepted_quantity="Up to 1,500 kg",
                payment_description="Paid after weighing.",
                description="Verified local buyer.",
                status="Verified",
                last_confirmed="",
                phone_number="09170000001",
                business_type="Rice trader",
                requirements="Dry palay.",
                rank=1,
                score=0.75,
            ),
        ),
    )

    comparison_history.main(
        page,
        initial_record=record,
        records=(record,),
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )

    buyer_row = next(
        control
        for control in walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Current Buyer" in {
            child.value
            for child in walk(control)
            if isinstance(child, ft.Text)
        }
    )
    buyer_row.on_click(None)
    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }

    assert "Buyer Details" in text_values
    assert "Current Buyer" in text_values
    assert "SAMPLE DATA" not in text_values


def test_history_new_comparison_button_uses_the_comparison_flow() -> None:
    page = FakePage()
    start_events = []
    record = comparison_records.SAMPLE_COMPARISONS[0]

    comparison_history.main(
        page,
        initial_record=record,
        records=(record,),
        on_home=lambda _event: None,
        on_start=start_events.append,
    )
    new_comparison_button = next(
        control
        for control in walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "New Comparison" in {
            child.value
            for child in walk(control)
            if isinstance(child, ft.Text)
        }
    )

    new_comparison_button.on_click(None)

    assert len(start_events) == 1


def test_history_renders_empty_authenticated_records() -> None:
    page = FakePage()
    page.width = 393
    page.height = 852

    comparison_history.main(
        page,
        records=(),
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Comparison History" in text_values
    assert "No comparison history yet." in text_values
    assert "DEF Traders" not in text_values


def test_history_does_not_report_empty_when_the_database_query_fails() -> None:
    page = FakePage()
    page.width = 393
    page.height = 852

    comparison_history.main(
        page,
        supabase=FakeSupabase(comparison_query_fails=True),
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Comparison history could not be loaded." in text_values
    assert "No comparison history yet." not in text_values


def test_history_opens_selected_record_on_desktop() -> None:
    page = FakePage()
    record = comparison_records.SAMPLE_COMPARISONS[0]

    comparison_history.main(
        page,
        initial_record=record,
        records=(record,),
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Comparison Details" in text_values
    assert "Palay – 500 kg" in text_values


def test_history_resolves_dashboard_navigation_by_owned_comparison_id() -> None:
    page = FakePage()
    supabase = FakeSupabase(
        comparison_rows=[
            {
                "id": "owned-comparison",
                "farmer_id": "janline-user-id",
                "crop": "Palay",
                "quantity_kg": 750,
                "location": "Pili",
                "created_at": "2026-12-08T01:00:00Z",
            }
        ]
    )

    comparison_history.main(
        page,
        initial_record_id="owned-comparison",
        supabase=supabase,
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Comparison Details" in text_values
    assert "Palay – 750 kg" in text_values


def test_history_does_not_open_another_farmers_initial_record() -> None:
    page = FakePage()
    other_farmer_record = comparison_records.ComparisonRecord(
        id="other-farmers-record",
        crop="Palay",
        quantity_kg=500,
        location="Other town",
        compared_on=datetime(2026, 12, 8).date(),
        top_buyer="Other Farmer Trader",
    )

    comparison_history.main(
        page,
        initial_record=other_farmer_record,
        supabase=FakeSupabase(),
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )

    text_values = {
        control.value
        for control in walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "No comparison history yet." in text_values
    assert "Comparison Details" not in text_values
    assert "Other Farmer Trader" not in text_values
