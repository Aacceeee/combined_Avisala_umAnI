import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from views.farmer_portal import location


class FakePage:
    def __init__(self) -> None:
        self.width = 393
        self.height = 852
        self.controls = []
        self.services = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass

    def show_dialog(self, _dialog) -> None:
        pass


class FakeGeolocator:
    permission_status = location.ftg.GeolocatorPermissionStatus.WHILE_IN_USE
    position = SimpleNamespace(latitude=14.6, longitude=121.0)
    position_error = None

    def __init__(self, configuration=None) -> None:
        self.configuration = configuration
        self.position_requests = 0

    async def request_permission(self):
        return self.permission_status

    async def get_current_position(self):
        self.position_requests += 1
        if self.position_error is not None:
            raise self.position_error
        return self.position


def _walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from _walk(child)


def _control_with_text(page: FakePage, label: str, control_type):
    for control in _walk(page.controls[0]):
        if not isinstance(control, control_type):
            continue
        if getattr(control, "on_click", None) is None:
            continue
        values = {
            child.value
            for child in _walk(control)
            if isinstance(child, ft.Text)
        }
        if label in values:
            return control
    raise AssertionError(f"Could not find clickable control labeled {label!r}")


def _text_values(page: FakePage) -> set[str]:
    return {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }


def test_location_back_and_desktop_navigation_callbacks_are_connected() -> None:
    callbacks = {
        label: lambda _event: None
        for label in ("Back", "Home", "History", "Profile", "Settings")
    }

    back = location.build_mobile_back(1, callbacks["Back"])
    assert back.content.on_click is callbacks["Back"]

    header = location.desktop_header(
        1366,
        1,
        on_back=callbacks["Back"],
        on_home=callbacks["Home"],
        on_history=callbacks["History"],
        on_profile=callbacks["Profile"],
        on_settings=callbacks["Settings"],
    )
    assert header.controls[0].on_click is callbacks["Back"]
    navigation_items = header.controls[3].content.controls
    assert [item.on_click for item in navigation_items] == [
        callbacks[label]
        for label in ("Home", "History", "Profile", "Settings")
    ]


def _start_location(monkeypatch, geolocator, *, width=393, height=852):
    monkeypatch.setattr(location, "get_or_create_geolocator", lambda _page: geolocator)
    page = FakePage()
    page.width = width
    page.height = height
    results = []
    location.main(page, on_continue=results.append)
    return page, results


def test_gps_permission_and_position_are_confirmed(monkeypatch) -> None:
    geolocator = FakeGeolocator()
    page, results = _start_location(monkeypatch, geolocator)

    button = _control_with_text(page, "Use My Current Location", ft.Container)
    asyncio.run(button.on_click(None))

    assert "Current location detected. Confirm it to continue." in _text_values(page)
    confirm = _control_with_text(
        page,
        "Confirm Current Location",
        ft.Container,
    )
    confirm.on_click(None)

    assert results == [
        location.LocationResult(
            location_text=None,
            latitude=14.6,
            longitude=121.0,
            source="gps",
        )
    ]
    assert geolocator.position_requests == 1


@pytest.mark.parametrize(
    ("width", "height"),
    [(393, 852), (1280, 800)],
)
def test_next_uses_detected_gps_coordinates(
    monkeypatch,
    width,
    height,
) -> None:
    geolocator = FakeGeolocator()
    page, results = _start_location(
        monkeypatch,
        geolocator,
        width=width,
        height=height,
    )
    current_location = _control_with_text(
        page,
        "Use My Current Location",
        ft.Container,
    )
    asyncio.run(current_location.on_click(None))

    next_button = _control_with_text(page, "Next", ft.Container)
    next_button.on_click(None)

    assert results == [
        location.LocationResult(
            location_text=None,
            latitude=14.6,
            longitude=121.0,
            source="gps",
        )
    ]


@pytest.mark.parametrize(
    ("width", "height"),
    [(393, 852), (1280, 800)],
)
def test_next_without_gps_opens_manual_entry(
    monkeypatch,
    width,
    height,
) -> None:
    page, results = _start_location(
        monkeypatch,
        FakeGeolocator(),
        width=width,
        height=height,
    )

    next_button = _control_with_text(page, "Next", ft.Container)
    next_button.on_click(None)

    assert any(isinstance(control, ft.TextField) for control in _walk(page.controls[0]))
    assert results == []


@pytest.mark.parametrize(
    "permission_status",
    [
        location.ftg.GeolocatorPermissionStatus.DENIED,
        location.ftg.GeolocatorPermissionStatus.DENIED_FOREVER,
        location.ftg.GeolocatorPermissionStatus.UNABLE_TO_DETERMINE,
    ],
)
def test_ungranted_permission_keeps_manual_entry_available(
    monkeypatch,
    permission_status,
) -> None:
    geolocator = FakeGeolocator()
    geolocator.permission_status = permission_status
    page, results = _start_location(monkeypatch, geolocator)

    button = _control_with_text(page, "Use My Current Location", ft.Container)
    asyncio.run(button.on_click(None))

    assert geolocator.position_requests == 0
    assert any(isinstance(control, ft.TextField) for control in _walk(page.controls[0]))
    assert "Location permission is unavailable or denied. Enter your location manually to continue." in _text_values(page)
    assert results == []


@pytest.mark.parametrize(
    "position",
    [
        SimpleNamespace(latitude=None, longitude=121.0),
        SimpleNamespace(latitude=14.6, longitude=None),
    ],
)
def test_missing_coordinates_report_error(monkeypatch, position) -> None:
    geolocator = FakeGeolocator()
    geolocator.position = position
    page, results = _start_location(monkeypatch, geolocator)

    button = _control_with_text(page, "Use My Current Location", ft.Container)
    asyncio.run(button.on_click(None))

    assert "Your coordinates could not be detected. Enter your location manually to continue." in _text_values(page)
    assert "Confirm Current Location" not in _text_values(page)
    assert results == []


def test_platform_error_reports_failure_without_crashing(monkeypatch) -> None:
    geolocator = FakeGeolocator()
    geolocator.position_error = RuntimeError("location service unavailable")
    page, results = _start_location(monkeypatch, geolocator)

    button = _control_with_text(page, "Use My Current Location", ft.Container)
    asyncio.run(button.on_click(None))

    assert "Current location could not be obtained. Enter your location manually to continue." in _text_values(page)
    assert any(isinstance(control, ft.TextField) for control in _walk(page.controls[0]))
    assert results == []


def test_manual_location_continues_without_coordinates(monkeypatch) -> None:
    geolocator = FakeGeolocator()
    geolocator.permission_status = location.ftg.GeolocatorPermissionStatus.DENIED
    page, results = _start_location(monkeypatch, geolocator)
    button = _control_with_text(page, "Use My Current Location", ft.Container)
    asyncio.run(button.on_click(None))
    field = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.TextField)
    )
    field.on_change(SimpleNamespace(control=SimpleNamespace(value="Manila")))

    next_button = _control_with_text(page, "Next", ft.Container)
    next_button.on_click(None)

    assert results == [
        location.LocationResult(
            location_text="Manila",
            latitude=None,
            longitude=None,
            source="manual",
        )
    ]


def test_gps_detection_does_not_replace_manual_text(monkeypatch) -> None:
    geolocator = FakeGeolocator()
    page, results = _start_location(monkeypatch, geolocator)
    manual_button = _control_with_text(page, "Enter Manually", ft.Container)
    manual_button.on_click(None)
    field = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.TextField)
    )
    field.on_change(SimpleNamespace(control=SimpleNamespace(value="My town")))

    current_location_button = _control_with_text(
        page,
        "Use My Current Location",
        ft.Container,
    )
    asyncio.run(current_location_button.on_click(None))

    updated_field = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.TextField)
    )
    assert updated_field.value == "My town"
    confirm = _control_with_text(
        page,
        "Confirm Current Location",
        ft.Container,
    )
    confirm.on_click(None)
    assert results == [
        location.LocationResult(
            location_text="My town",
            latitude=14.6,
            longitude=121.0,
            source="gps",
        )
    ]


def test_geolocator_service_is_registered_only_once(monkeypatch) -> None:
    monkeypatch.setattr(location.ftg, "Geolocator", FakeGeolocator)
    page = FakePage()

    first = location.get_or_create_geolocator(page)
    second = location.get_or_create_geolocator(page)

    assert first is second
    assert page.services == [first]
