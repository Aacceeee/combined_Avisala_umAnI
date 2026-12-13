import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from decimal import Decimal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest
from supabase_functions.errors import FunctionsHttpError

from views.farmer_portal import ai_assistant
from views.farmer_portal import app_settings
from views.farmer_portal import comparison_results
from views.farmer_portal import farmer_dashboard
from views.farmer_portal import harvest_details
from views.farmer_portal import location
import main as shared_main
import data.supabase_client as supabase_client


class FakePage:
    def __init__(self) -> None:
        self.width = 393
        self.height = 852
        self.controls = []
        self.dialogs = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def clean(self) -> None:
        self.controls.clear()

    def update(self) -> None:
        pass

    def run_task(self, handler, *args, **kwargs) -> None:
        asyncio.run(handler(*args, **kwargs))

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        self.dialogs.pop()


class FakeProfilesQuery:
    def __init__(self, data) -> None:
        self.data = data

    def select(self, _columns: str):
        return self

    def eq(self, _column: str, _value: str):
        return self

    def maybe_single(self):
        return self

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeFunctions:
    def __init__(self, *, result=None, error=None) -> None:
        self.result = result
        self.error = error
        self.calls = []
        self.login_lockout_calls = []

    def invoke(self, name, options):
        if name == "login-lockout":
            self.login_lockout_calls.append((name, options))
            action = options["body"].get("action")
            return {
                "status": {
                    "check": "ready",
                    "clear": "cleared",
                    "failure": "recorded",
                }.get(action, "failed")
            }
        self.calls.append((name, options))
        if self.error is not None:
            raise self.error
        return self.result


class FakeSupabase:
    def __init__(
        self,
        *,
        saved_location=None,
        function_result=None,
        function_error=None,
    ) -> None:
        self.sign_out_calls = []
        self.auth = SimpleNamespace(
            sign_in_with_password=lambda _credentials: SimpleNamespace(
                user=SimpleNamespace(id="farmer-user-id", email="farmer@example.com")
            ),
            sign_out=lambda options=None: self.sign_out_calls.append(options),
        )
        self.saved_location = saved_location
        self.functions = FakeFunctions(
            result=function_result,
            error=function_error,
        )
        self.table_names = []

    def rpc(self, name, arguments=None):
        class Query:
            def execute(inner_self):
                if name == "record_login_success":
                    return SimpleNamespace(data=None)
                if name == "current_user_access_status":
                    raise NotImplementedError
                if name == "revoke_current_auth_session":
                    return SimpleNamespace(data=True)
                return SimpleNamespace(data=None)

        return Query()

    def table(self, table_name: str):
        self.table_names.append(table_name)
        if table_name == "profiles":
            return FakeProfilesQuery({"role": "farmer"})
        if table_name == "farmer_profiles":
            return FakeProfilesQuery({"location": self.saved_location})
        raise AssertionError(f"Unexpected table {table_name!r}")


def _walk(control: ft.Control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from _walk(child)


def _fill_login_credentials(root: ft.Control) -> None:
    for control in _walk(root):
        if not isinstance(control, ft.TextField):
            continue
        if control.hint_text == "Email address":
            control.value = "farmer@example.com"
        elif control.hint_text == "Password":
            control.value = "valid-password"
        else:
            continue
        control.on_change(SimpleNamespace(control=control))


def _start_farmer_location_flow(
    monkeypatch: pytest.MonkeyPatch,
    supabase: FakeSupabase,
    harvest_quantity: Decimal = Decimal("1250.50"),
) -> tuple[FakePage, dict[str, dict]]:
    captured: dict[str, dict] = {}
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)
    monkeypatch.setattr(
        farmer_dashboard,
        "main",
        lambda _page, **kwargs: captured.setdefault("dashboard", kwargs),
    )
    monkeypatch.setattr(
        harvest_details,
        "main",
        lambda _page, **kwargs: captured.setdefault("harvest", kwargs),
    )
    monkeypatch.setattr(
        location,
        "main",
        lambda _page, **kwargs: captured.setdefault("location", kwargs),
    )
    monkeypatch.setattr(
        ai_assistant,
        "main",
        lambda _page, **kwargs: captured.setdefault("assistant", kwargs),
    )
    monkeypatch.setattr(
        comparison_results,
        "main",
        lambda _page, **kwargs: captured.setdefault("results", kwargs),
    )

    page = FakePage()
    shared_main.main(page, start_view="login")
    root = page.controls[0]
    sign_in_wrapper = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container) and control.top == 529
    )
    sign_in_button = next(
        control
        for control in _walk(sign_in_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    _fill_login_credentials(root)
    sign_in_button.on_click(None)
    captured["dashboard"]["on_start"](None)
    captured["harvest"]["on_continue"](harvest_quantity)
    return page, captured


def _dialog_text(page: FakePage) -> str:
    dialog = page.dialogs[-1]
    title = getattr(dialog, "title", None)
    title_text = title.value if isinstance(title, ft.Text) else ""
    content_text = " ".join(
        control.value
        for control in _walk(dialog)
        if isinstance(control, ft.Text)
    )
    return f"{title_text} {content_text}".strip()


def test_authenticated_farmer_client_reaches_comparison_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    farmer_location = location.LocationResult(
        location_text=None,
        latitude=14.6,
        longitude=121.0,
        source="gps",
    )
    captured["location"]["on_continue"](farmer_location)
    captured["assistant"]["on_complete"](None)

    assert captured["results"]["supabase"] is supabase
    assert captured["results"]["farmer_location"] is farmer_location
    assert captured["results"]["harvest_quantity_kg"] == Decimal("1250.50")
    assert supabase.table_names == ["profiles"]
    assert supabase.functions.calls == []


def test_farmer_settings_logout_returns_to_shared_login(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)

    captured["dashboard"]["on_settings"](None)
    logout_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Log-Out"
            for child in _walk(control)
        )
    )
    logout_button.on_click(None)

    assert page.dialogs
    sign_out_button = page.dialogs[-1].actions[-1]
    sign_out_button.on_click(None)

    assert not page.dialogs
    assert supabase.sign_out_calls == [{"scope": "local"}]
    assert "Sign In" in {
        child.value
        for child in _walk(page.controls[0])
        if isinstance(child, ft.Text) and isinstance(child.value, str)
    }


def test_standalone_settings_preview_explains_connected_logout_entrypoint() -> None:
    page = FakePage()
    app_settings.main(page)

    logout_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Log-Out"
            for child in _walk(control)
        )
    )
    logout_button.on_click(None)

    assert page.dialogs
    assert "flet run src/main.py" in page.dialogs[-1].content.value


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_farmer_language_settings_offers_english_and_filipino(
    size: tuple[int, int],
) -> None:
    page = FakePage()
    page.width, page.height = size
    app_settings.main(page)

    language_row = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Language" in {
            child.value
            for child in _walk(control)
            if isinstance(child, ft.Text)
        }
    )
    language_row.on_click(None)
    assert "Your selection is used in Settings." in {
        child.value
        for child in _walk(page.controls[0])
        if isinstance(child, ft.Text)
    }

    filipino_option = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Filipino"
            for child in _walk(control)
        )
    )
    filipino_option.on_click(None)
    back_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Back to Settings"
            for child in _walk(control)
        )
    )
    back_button.on_click(None)
    settings_text = {
        child.value
        for child in _walk(page.controls[0])
        if isinstance(child, ft.Text)
    }
    assert "Filipino" in settings_text
    assert {"Mga Setting", "Wika", "Mga Abiso"}.issubset(settings_text)


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_farmer_help_support_has_practical_guidance_and_fitted_panel(
    size: tuple[int, int],
) -> None:
    page = FakePage()
    page.width, page.height = size
    app_settings.main(page)
    help_row = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Help & Support"
            for child in _walk(control)
        )
    )
    help_row.on_click(None)

    texts = {
        child.value
        for child in _walk(page.controls[0])
        if isinstance(child, ft.Text)
    }
    assert {
        "Start a comparison",
        "Understand your results",
        "Account and password",
        "Location or comparison problems",
    }.issubset(texts)
    scale = (
        min(size[0] / 393, size[1] / 852, 1.15)
        if size[0] < app_settings.MOBILE_BREAKPOINT
        else max(0.72, min(size[0] / 1366, size[1] / 900, 1.12))
    )
    panel = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.blur is not None
        and control.height == pytest.approx(560 * scale)
    )
    assert panel.height == pytest.approx(560 * scale)


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_farmer_notifications_only_offer_green_updates_toggle(
    size: tuple[int, int],
) -> None:
    page = FakePage()
    page.width, page.height = size
    app_settings.main(page)
    notifications_row = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Notifications"
            for child in _walk(control)
        )
    )
    notifications_row.on_click(None)

    switches = [
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Switch)
    ]
    assert len(switches) == 1
    assert switches[0].value is True
    assert switches[0].active_color == "#347500"
    switch_scale = (
        min(size[0] / 393, size[1] / 852, 1.15)
        if size[0] < app_settings.MOBILE_BREAKPOINT
        else max(0.72, min(size[0] / 1366, size[1] / 900, 1.12))
    )
    panel = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.blur is not None
        and control.height == pytest.approx(360 * switch_scale)
    )
    assert panel.height == pytest.approx(360 * switch_scale)

    switches[0].on_change(SimpleNamespace(control=SimpleNamespace(value=False)))
    updated_switch = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Switch)
    )
    assert updated_switch.value is False
    assert updated_switch.active_color == "#347500"


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_farmer_change_password_reauthenticates_and_updates_account(
    monkeypatch: pytest.MonkeyPatch,
    size: tuple[int, int],
) -> None:
    user = SimpleNamespace(id="farmer-user-id")

    class FakeAuth:
        updated_password = None

        def update_user(self, attributes):
            self.updated_password = attributes["password"]
            return SimpleNamespace(user=user)

    supabase = SimpleNamespace(auth=FakeAuth())
    monkeypatch.setattr(
        app_settings,
        "reauthenticate_current_user",
        lambda _supabase, password: (
            SimpleNamespace(user_id=user.id, role="farmer")
            if password == "Current-Password-123!"
            else pytest.fail("The current password was not forwarded for verification.")
        ),
    )

    page = FakePage()
    page.width, page.height = size
    app_settings.main(page, supabase=supabase)
    password_row = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and any(
            isinstance(child, ft.Text) and child.value == "Change Password"
            for child in _walk(control)
        )
    )
    password_row.on_click(None)

    hint_by_key = {
        "current": "Enter current password",
        "new": "Create a new password",
        "confirm": "Re-enter new password",
    }
    for key, value in (
        ("current", "Current-Password-123!"),
        ("new", "New-Password-456!"),
        ("confirm", "New-Password-456!"),
    ):
        field = next(
            control
            for control in _walk(page.controls[0])
            if isinstance(control, ft.TextField)
            and control.hint_text == hint_by_key[key]
        )
        field.on_change(SimpleNamespace(control=SimpleNamespace(value=value)))

    update_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Update Password" in {
            child.value
            for child in _walk(control)
            if isinstance(child, ft.Text)
        }
    )
    update_button.on_click(None)

    assert supabase.auth.updated_password == "New-Password-456!"
    assert "Your password was updated." in _dialog_text(page)


def test_harvest_screen_passes_validated_decimal_quantity() -> None:
    page = FakePage()
    received_quantities = []
    harvest_details.main(page, on_continue=received_quantities.append)

    quantity_field = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.TextField)
    )
    quantity_field.value = "1250.50"
    quantity_field.on_change(SimpleNamespace(control=quantity_field))
    quantity_field.on_submit(SimpleNamespace(control=quantity_field))

    assert received_quantities == [Decimal("1250.50")]


def test_harvest_back_and_mobile_navigation_callbacks_are_connected() -> None:
    callbacks = {
        label: lambda _event: None
        for label in ("Back", "Home", "History", "Profile", "Settings")
    }
    screen = harvest_details.build_mobile_harvest(
        1,
        harvest_details.HarvestFormState(),
        lambda _event: None,
        lambda _event: None,
        on_back=callbacks["Back"],
        on_home=callbacks["Home"],
        on_history=callbacks["History"],
        on_profile=callbacks["Profile"],
        on_settings=callbacks["Settings"],
    )

    assert screen.controls[0].content.on_click is callbacks["Back"]
    mobile_items = screen.controls[-1].content.content.controls
    assert [item.on_click for item in mobile_items] == [
        callbacks[label]
        for label in ("Home", "History", "Profile", "Settings")
    ]

    header = harvest_details.desktop_header(
        1366,
        1,
        on_back=callbacks["Back"],
        on_home=callbacks["Home"],
        on_history=callbacks["History"],
        on_profile=callbacks["Profile"],
        on_settings=callbacks["Settings"],
    )
    assert header.controls[0].on_click is callbacks["Back"]
    desktop_items = header.controls[3].content.controls
    assert [item.on_click for item in desktop_items] == [
        callbacks[label]
        for label in ("Home", "History", "Profile", "Settings")
    ]


@pytest.mark.parametrize("expected_location", [None, "Saved farm location"])
def test_farmer_geocoding_payload_preserves_expected_location(
    expected_location: str | None,
) -> None:
    assert shared_main._farmer_geocoding_payload(
        "  New farm location  ",
        expected_location,
    ) == {
        "location": "New farm location",
        "expected_location": expected_location,
    }


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (
            {
                "status": "success",
                "message": "Coordinates saved.",
                "latitude": 14.6,
                "longitude": 121,
            },
            ("success", 14.6, 121.0, "Coordinates saved."),
        ),
        (
            {"status": "needs_review", "message": "Review required."},
            ("needs_review", None, None, "Review required."),
        ),
        (
            {"status": "failed", "message": "No match."},
            ("failed", None, None, "No match."),
        ),
    ],
)
def test_farmer_geocoding_response_handling(response, expected) -> None:
    assert shared_main._parse_farmer_geocoding_response(response) == expected


@pytest.mark.parametrize(
    "response",
    [
        {
            "status": "success",
            "message": "Coordinates saved.",
            "latitude": float("nan"),
            "longitude": 121,
        },
        {
            "status": "success",
            "message": "Coordinates saved.",
            "latitude": 91,
            "longitude": 121,
        },
        {
            "status": "success",
            "message": "Coordinates saved.",
            "latitude": 14,
            "longitude": 181,
        },
        {
            "status": "success",
            "message": "Coordinates saved.",
            "latitude": 10**1000,
            "longitude": 121,
        },
        {"status": "error", "message": "Not persisted."},
        {"status": "failed", "message": "No match.", "latitude": None},
        {
            "status": "success",
            "message": "Coordinates saved.",
            "latitude": 14.6,
        },
        {
            "status": "failed",
            "message": "No match.",
            "latitude": None,
            "longitude": None,
        },
    ],
)
def test_farmer_geocoding_response_rejects_invalid_coordinates_or_status(
    response,
) -> None:
    with pytest.raises(ValueError):
        shared_main._parse_farmer_geocoding_response(response)


@pytest.mark.parametrize(
    "saved_location",
    [None, "Previously saved location"],
)
def test_manual_geocoding_sends_saved_snapshot_and_passes_coordinates_to_results(
    monkeypatch: pytest.MonkeyPatch,
    saved_location: str | None,
) -> None:
    supabase = FakeSupabase(
        saved_location=saved_location,
        function_result={
            "status": "success",
            "message": "Coordinates saved.",
            "latitude": 14.6,
            "longitude": 121.0,
        },
    )
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)

    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="New manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    assert supabase.functions.calls == [
        (
            "geocode-farmer-location",
            {
                "body": {
                    "location": "New manual location",
                    "expected_location": saved_location,
                },
                "responseType": "json",
            },
        )
    ]
    assert captured["assistant"]
    captured["assistant"]["on_complete"](None)
    assert captured["results"]["farmer_location"] == location.LocationResult(
        location_text="New manual location",
        latitude=14.6,
        longitude=121.0,
        source="manual",
    )
    assert captured["results"]["harvest_quantity_kg"] == Decimal("1250.50")
    assert "Location verified" in _dialog_text(page)


@pytest.mark.parametrize(
    ("status", "dialog_title"),
    [
        ("needs_review", "Location needs review"),
        ("failed", "Location not verified"),
    ],
)
def test_unverified_manual_location_text_reaches_comparison(
    monkeypatch: pytest.MonkeyPatch,
    status: str,
    dialog_title: str,
) -> None:
    supabase = FakeSupabase(
        function_result={"status": status, "message": "Location not verified."},
    )
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="Manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    captured["assistant"]["on_complete"](None)

    assert captured["results"]["farmer_location"] == location.LocationResult(
        location_text="Manual location",
        latitude=None,
        longitude=None,
        source="manual",
    )
    assert dialog_title in _dialog_text(page)


def test_location_changed_conflict_is_not_retried_or_navigated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase(
        function_error=FunctionsHttpError("conflict", 409),
    )
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="Manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    assert len(supabase.functions.calls) == 1
    assert "assistant" not in captured
    assert "Saved location changed" in _dialog_text(page)
    assert "latest saved information" in _dialog_text(page)


def test_geocoding_invocation_error_shows_failure_without_navigation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase(function_error=RuntimeError("private details"))
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="Manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    assert "assistant" not in captured
    assert "private details" not in _dialog_text(page)
    assert "couldn't confirm your submission" in _dialog_text(page)


@pytest.mark.parametrize(
    ("failure_phase", "http_status"),
    [
        ("initial location update", 500),
        ("final outcome persistence", 500),
    ],
)
def test_persistence_failure_http_error_blocks_navigation(
    monkeypatch: pytest.MonkeyPatch,
    failure_phase: str,
    http_status: int,
) -> None:
    supabase = FakeSupabase(
        function_error=FunctionsHttpError(f"{failure_phase} failed", http_status),
    )
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="Manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    assert "assistant" not in captured
    assert "Location could not be verified" in _dialog_text(page)


@pytest.mark.parametrize("http_status", [422, 500, 502])
def test_http_status_alone_never_confirms_a_persisted_outcome(
    monkeypatch: pytest.MonkeyPatch,
    http_status: int,
) -> None:
    supabase = FakeSupabase(
        function_error=FunctionsHttpError("unconfirmed server response", http_status),
    )
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="Manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    assert "assistant" not in captured
    assert "Location could not be verified" in _dialog_text(page)


@pytest.mark.parametrize(
    "response",
    [
        {"status": "error", "message": "Persistence failed."},
        {"status": "failed", "message": "No match.", "latitude": None},
    ],
)
def test_unexpected_response_body_blocks_navigation(
    monkeypatch: pytest.MonkeyPatch,
    response: dict,
) -> None:
    supabase = FakeSupabase(function_result=response)
    page, captured = _start_farmer_location_flow(monkeypatch, supabase)
    captured["location"]["on_continue"](
        location.LocationResult(
            location_text="Manual location",
            latitude=None,
            longitude=None,
            source="manual",
        )
    )

    assert "assistant" not in captured
    assert "invalid result" in _dialog_text(page)


def test_comparison_results_uses_sample_fallback_without_supabase() -> None:
    page = FakePage()

    comparison_results.main(page)

    text_values = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "ABC Traders" in text_values
    assert "SAMPLE RESULTS" in text_values


def test_live_query_error_does_not_fall_back_to_sample_buyers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    received_clients = []
    received_quantities = []

    class FailedRepository:
        def __init__(self, supabase) -> None:
            received_clients.append(supabase)

        def list_eligible_buyers(self, harvest_quantity_kg):
            received_quantities.append(harvest_quantity_kg)
            raise comparison_results.buyer_repository.FarmerBuyerRepositoryError(
                "query failed"
            )

    monkeypatch.setattr(
        comparison_results.buyer_repository,
        "SupabaseFarmerBuyerRepository",
        FailedRepository,
    )
    page = FakePage()
    supabase = FakeSupabase()

    comparison_results.main(
        page,
        supabase=supabase,
        harvest_quantity_kg=Decimal("1250.50"),
    )

    text_values = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "ABC Traders" not in text_values
    assert "SAMPLE RESULTS" not in text_values
    assert "Buyer offers could not be loaded. Please try again later." in text_values
    assert received_clients == [supabase]
    assert received_quantities == [Decimal("1250.50")]


@pytest.mark.parametrize("harvest_quantity", [None, "NaN", 0])
def test_live_comparison_rejects_missing_or_invalid_harvest_quantity(
    harvest_quantity,
) -> None:
    page = FakePage()

    comparison_results.main(
        page,
        supabase=FakeSupabase(),
        harvest_quantity_kg=harvest_quantity,
    )

    text_values = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "ABC Traders" not in text_values
    assert "SAMPLE RESULTS" not in text_values
    assert (
        "Harvest quantity is missing or invalid. Please restart the comparison."
        in text_values
    )
