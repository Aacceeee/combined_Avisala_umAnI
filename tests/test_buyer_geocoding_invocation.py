import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft
import pytest

from views.buyer_portal import common, dashboard, login, profile


class FakePage:
    def __init__(self, width: int = 1366) -> None:
        self.width = width
        self.height = 900
        self.dialogs = []
        self.controls = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        self.dialogs.pop()


class FakeQuery:
    def __init__(self, *, data=None, error=None) -> None:
        self.data = {"user_id": "authenticated-user-id"} if data is None else data
        self.error = error
        self.payload = None
        self.filters = []
        self.selected = None

    def update(self, payload):
        self.payload = payload
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def select(self, columns):
        self.selected = columns
        return self

    def maybe_single(self):
        return self

    def execute(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(data=self.data)


class FakeFunctions:
    def __init__(self, *, result=None, error=None) -> None:
        self.result = {"status": "success"} if result is None else result
        self.error = error
        self.calls = []

    def invoke(self, name, options):
        self.calls.append((name, options))
        if self.error is not None:
            raise self.error
        return self.result


class FakeSupabase:
    def __init__(self, *, update_error=None, updated_data=None, function_error=None):
        self.auth = SimpleNamespace(
            get_user=lambda: SimpleNamespace(
                user=SimpleNamespace(id="authenticated-user-id")
            )
        )
        self.query = FakeQuery(data=updated_data, error=update_error)
        self.functions = FakeFunctions(error=function_error)
        self.table_names = []
        self.permission_calls = []

    def rpc(self, function_name, arguments=None):
        if function_name == "has_permission":
            self.permission_calls.append((function_name, arguments))

            class PermissionQuery:
                def execute(inner_self):
                    return SimpleNamespace(data=True)

            return PermissionQuery()
        raise AssertionError(f"Unexpected RPC {function_name!r}")

    def table(self, name):
        self.table_names.append(name)
        return self.query


def _buyer() -> dashboard.BuyerAccount:
    return dashboard.BuyerAccount(
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        location="Pili, Camarines Sur",
        verification_status="Verified",
        offer=dashboard.PurchasingOffer(
            buying_price="Not submitted",
            accepted_quantity="Not submitted",
            payment_method="Not submitted",
            requirements="Not submitted",
            status="Not Submitted",
            status_note="",
            last_updated="",
        ),
        contact_number="09123456789",
        email="pili@example.com",
        account_identifier="client-supplied-id-must-not-be-used",
    )


def _feedback(page: FakePage) -> str:
    content = page.dialogs[-1].content
    if isinstance(content, ft.Container):
        content = content.content
    return content.value


def _dialog(page: FakePage) -> ft.AlertDialog:
    dialog = page.dialogs[-1]
    assert isinstance(dialog, ft.AlertDialog)
    return dialog


def _dialog_icon(dialog: ft.AlertDialog) -> ft.Icon:
    icon_container = dialog.icon
    assert isinstance(icon_container, ft.Container)
    icon = icon_container.content
    assert isinstance(icon, ft.Icon)
    return icon


@pytest.fixture
def capture_profile_editor(monkeypatch):
    captured = {}

    def capture(*_args, **kwargs):
        captured.update(kwargs)
        return ft.Container()

    monkeypatch.setattr(profile, "edit_desktop_screen", capture)
    monkeypatch.setattr(
        common,
        "desktop_background",
        lambda _width, _height, screen: ft.Container(content=screen),
    )
    return captured


def _edit(captured, **values):
    for key, value in values.items():
        captured["on_change"](key, SimpleNamespace(control=SimpleNamespace(value=value)))
    captured["on_save"](None)


def test_successful_profile_save_persists_only_editable_fields_and_geocodes_once(
    capture_profile_editor,
) -> None:
    page = FakePage()
    supabase = FakeSupabase()
    login.main(
        page,
        initial_view="profile_edit",
        initial_buyer=_buyer(),
        supabase=supabase,
    )

    _edit(
        capture_profile_editor,
        business_name="  New Rice Mill  ",
        business_type="  Rice Mill  ",
        location="  Naga, Camarines Sur  ",
        contact_number="  09987654321  ",
        email="new@example.com",
    )

    assert supabase.table_names == ["buyer_profiles"]
    assert supabase.query.payload == {
        "business_name": "New Rice Mill",
        "business_type": "Rice Mill",
        "address": "Naga, Camarines Sur",
    }
    assert "contact_number" not in supabase.query.payload
    assert supabase.query.filters == [("user_id", "authenticated-user-id")]
    assert supabase.query.selected == "user_id"
    assert supabase.functions.calls == [
        ("geocode-buyer-address", {"body": {}, "responseType": "json"})
    ]
    assert "address was verified" in _feedback(page)
    assert "Email remains linked" in _feedback(page)
    assert _dialog_icon(_dialog(page)).icon == ft.Icons.CHECK_CIRCLE_OUTLINE


def test_database_update_failure_does_not_change_local_profile_or_geocode(
    capture_profile_editor,
) -> None:
    page = FakePage()
    supabase = FakeSupabase(update_error=RuntimeError("database details"))
    login.main(
        page,
        initial_view="profile_edit",
        initial_buyer=_buyer(),
        supabase=supabase,
    )

    _edit(capture_profile_editor, location="New saved address")

    assert supabase.functions.calls == []
    assert _dialog(page).title.value == "Profile not saved"
    assert "Nothing was saved" in _feedback(page)
    assert "database details" not in _feedback(page)
    assert _dialog_icon(_dialog(page)).icon == ft.Icons.ERROR_OUTLINE


def test_unchanged_trimmed_address_does_not_invoke_geocoding(
    capture_profile_editor,
) -> None:
    page = FakePage()
    supabase = FakeSupabase()
    login.main(
        page,
        initial_view="profile_edit",
        initial_buyer=_buyer(),
        supabase=supabase,
    )

    _edit(
        capture_profile_editor,
        business_name="Updated Mill",
        location="  Pili, Camarines Sur  ",
    )

    assert supabase.query.payload["business_name"] == "Updated Mill"
    assert supabase.query.payload["address"] == "Pili, Camarines Sur"
    assert supabase.functions.calls == []
    assert "address is unchanged" in _feedback(page)
    assert _dialog_icon(_dialog(page)).icon == ft.Icons.CHECK_CIRCLE_OUTLINE


def test_geocoding_failure_after_save_reports_partial_success(
    capture_profile_editor,
) -> None:
    page = FakePage()
    supabase = FakeSupabase(function_error=RuntimeError("private function details"))
    login.main(
        page,
        initial_view="profile_edit",
        initial_buyer=_buyer(),
        supabase=supabase,
    )

    _edit(capture_profile_editor, location="Updated address")

    assert supabase.query.payload["address"] == "Updated address"
    assert len(supabase.functions.calls) == 1
    assert "Profile changes saved" in _feedback(page)
    assert "could not yet be verified" in _feedback(page)
    assert "private function details" not in _feedback(page)
    assert _dialog_icon(_dialog(page)).icon == ft.Icons.WARNING_AMBER_ROUNDED


def test_needs_review_after_save_reports_saved_profile_and_review_state(
    capture_profile_editor,
) -> None:
    page = FakePage()
    supabase = FakeSupabase()
    supabase.functions.result = {"status": "needs_review"}
    login.main(
        page,
        initial_view="profile_edit",
        initial_buyer=_buyer(),
        supabase=supabase,
    )

    _edit(capture_profile_editor, location="Updated address")

    assert "Profile changes saved" in _feedback(page)
    assert "needs manual review" in _feedback(page)
    assert _dialog(page).title.value == "Address needs review"
    assert _dialog_icon(_dialog(page)).icon == ft.Icons.WARNING_AMBER_ROUNDED


def test_preview_profile_save_does_not_call_supabase(
    capture_profile_editor,
) -> None:
    page = FakePage()
    login.main(
        page,
        initial_view="profile_edit",
        initial_buyer=_buyer(),
    )

    _edit(
        capture_profile_editor,
        business_name="Preview Mill",
        location="Preview address",
        email="preview@example.com",
    )

    assert _feedback(page) == "Profile changes were saved in this preview."


@pytest.mark.parametrize(
    ("outcome", "expected_icon", "expected_color"),
    [
        ("success", ft.Icons.CHECK_CIRCLE_OUTLINE, "#265304"),
        ("warning", ft.Icons.WARNING_AMBER_ROUNDED, "#8A5A00"),
        ("failure", ft.Icons.ERROR_OUTLINE, "#8A1F1A"),
    ],
)
def test_result_dialog_has_centered_umani_style_and_outcome_treatment(
    outcome, expected_icon, expected_color
) -> None:
    page = FakePage()

    common.show_result_dialog(
        page,
        title="Result title",
        message="Result details",
        outcome=outcome,
    )

    dialog = _dialog(page)
    assert dialog.modal
    assert dialog.alignment == ft.Alignment.CENTER
    assert dialog.bgcolor == "#D9D9D9"
    assert dialog.shape.radius == 24
    assert dialog.title.value == "Result title"
    assert dialog.title.color == "#043108"
    assert dialog.title.font_family == "Inter"
    assert dialog.title.size == 24
    assert dialog.title.weight == ft.FontWeight.W_800
    assert dialog.title.text_align == ft.TextAlign.CENTER
    assert dialog.content.content.value == "Result details"
    assert dialog.content.content.color == "#31562C"
    assert dialog.content.content.font_family == "Inter"
    assert dialog.content.content.size == 16
    assert dialog.content.content.weight == ft.FontWeight.W_600
    assert dialog.content.content.text_align == ft.TextAlign.LEFT
    assert _dialog_icon(dialog).icon == expected_icon
    assert _dialog_icon(dialog).color == expected_color
    assert dialog.icon.alignment == ft.Alignment.CENTER
    assert len(dialog.actions) == 1
    assert dialog.actions[0].content.value == "Okay"
    assert dialog.actions[0].content.font_family == "Inter"
    assert dialog.actions[0].content.size == 16
    assert dialog.actions[0].content.weight == ft.FontWeight.W_700
    assert dialog.actions_alignment == ft.MainAxisAlignment.END


@pytest.mark.parametrize(
    ("screen_width", "expected_dialog_width"),
    [(1366, 460), (393, 353), (320, 280)],
)
def test_result_dialog_width_adapts_with_safe_screen_margins(
    screen_width, expected_dialog_width
) -> None:
    page = FakePage(width=screen_width)

    common.show_result_dialog(
        page,
        title="Profile saved",
        message="Done",
        outcome="success",
    )

    dialog = _dialog(page)
    assert dialog.content.width + 48 == expected_dialog_width
    assert dialog.inset_padding.left == 20


def test_result_dialog_okay_dismisses_modal() -> None:
    page = FakePage()
    common.show_result_dialog(
        page,
        title="Profile saved",
        message="Done",
        outcome="success",
    )

    _dialog(page).actions[0].on_click(None)

    assert page.dialogs == []
