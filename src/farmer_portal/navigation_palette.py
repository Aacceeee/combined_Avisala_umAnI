import flet as ft


NAV_SURFACE = "#1E270F"
NAV_RAISED = "#303A21"
NAV_ACTIVE = "#B7F05B"
NAV_TEXT = "#14200C"
NAV_MUTED = "#C7CCBE"
NAV_BORDER = "#3A4829"


def add_click_feedback(
    control: ft.Container,
    *,
    hover_color: str | None = None,
    accent_color: str = NAV_ACTIVE,
) -> ft.Container:
    if control.on_click is None:
        return control

    original_bgcolor = control.bgcolor
    existing_on_hover = control.on_hover
    control.ink = True
    control.ink_color = ft.Colors.with_opacity(0.16, accent_color)
    control.animate_scale = ft.Animation(130, ft.AnimationCurve.EASE_OUT)

    def handle_hover(event: ft.ControlEvent) -> None:
        if existing_on_hover is not None:
            existing_on_hover(event)
        hovered = event.data == "true"
        event.control.scale = 1.025 if hovered else 1.0
        if hover_color is not None:
            event.control.bgcolor = hover_color if hovered else original_bgcolor
        event.control.update()

    control.on_hover = handle_hover
    return control
