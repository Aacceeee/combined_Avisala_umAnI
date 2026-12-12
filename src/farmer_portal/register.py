from __future__ import annotations

from pathlib import Path

import flet as ft


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MAX_SCALE = 1.15
MAX_HORIZONTAL_SCALE = 1.28

BACKGROUND_ASSET = "login_background.png"
TOP_SHAPE_ASSET = "register/register_top_shape.svg"
OUTER_PANEL_ASSET = "register/register_outer_panel.svg"
FORM_PANEL_ASSET = "register/register_form_panel.svg"
BACK_ASSET = "register/register_back.svg"
EYE_ASSET = "register/register_eye.svg"
EYE_ALT_ASSET = "register/register_eye_alt.svg"


def positioned(
    control: ft.Control,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float,
    *,
    horizontal_scale: float | None = None,
) -> ft.Container:
    width_scale = horizontal_scale if horizontal_scale is not None else scale
    return ft.Container(
        left=x * width_scale,
        top=y * scale,
        width=width * width_scale,
        height=height * scale,
        padding=0,
        content=control,
    )


def text_layer(
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float,
    *,
    size: float,
    color: str = "#FFFFFF",
    weight: ft.FontWeight = ft.FontWeight.W_400,
    align: ft.TextAlign = ft.TextAlign.CENTER,
    italic: bool = False,
    shadow: bool = True,
    horizontal_scale: float | None = None,
    font_scale: float | None = None,
) -> ft.Container:
    text_scale = font_scale if font_scale is not None else scale
    text_style = ft.TextStyle(
        shadow=(
            ft.BoxShadow(
                color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                blur_radius=4 * scale,
                offset=ft.Offset(0, 4 * scale),
            )
            if shadow
            else None
        )
    )
    return positioned(
        ft.Container(
            alignment=ft.Alignment.CENTER,
            content=ft.Text(
                text,
                size=size * text_scale,
                color=color,
                font_family="Inter",
                weight=weight,
                italic=italic,
                no_wrap=True,
                text_align=align,
                style=text_style,
            ),
        ),
        x,
        y,
        width,
        height,
        scale,
        horizontal_scale=horizontal_scale,
    )


def form_label(
    text: str,
    top: float,
    scale: float,
    *,
    horizontal_scale: float | None = None,
    font_scale: float | None = None,
    horizontal_offset: float = 0,
) -> ft.Container:
    text_scale = font_scale if font_scale is not None else scale
    return positioned(
        ft.Container(
            alignment=ft.Alignment.CENTER_LEFT,
            content=ft.Text(
                text,
                size=13 * text_scale,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                no_wrap=True,
                style=ft.TextStyle(
                    shadow=ft.BoxShadow(
                        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                        blur_radius=4 * scale,
                        offset=ft.Offset(0, 4 * scale),
                    )
                ),
            ),
        ),
        48 + horizontal_offset,
        top,
        235,
        19,
        scale,
        horizontal_scale=horizontal_scale,
    )


def build_field(
    placeholder: str,
    top: float,
    scale: float,
    *,
    password: bool = False,
    horizontal_scale: float | None = None,
    font_scale: float | None = None,
    horizontal_offset: float = 0,
    value: str = "",
    on_change=None,
) -> ft.Container:
    width_scale = horizontal_scale if horizontal_scale is not None else scale
    text_scale = font_scale if font_scale is not None else scale
    effect_scale = min(scale, width_scale)
    text_field = ft.TextField(
        expand=True,
        height=33 * scale,
        hint_text=placeholder,
        hint_style=ft.TextStyle(
            size=13 * text_scale,
            color=ft.Colors.with_opacity(0.73, "#4B9546"),
            font_family="Inter",
            weight=ft.FontWeight.W_400,
        ),
        text_style=ft.TextStyle(
            size=13 * text_scale,
            color="#2A4F27",
            font_family="Inter",
            weight=ft.FontWeight.W_400,
        ),
        text_vertical_align=ft.VerticalAlignment.CENTER,
        offset=ft.Offset(0, 0.12),
        cursor_color="#336A09",
        border=ft.InputBorder.NONE,
        content_padding=0,
        filled=False,
        dense=True,
        password=password,
        can_reveal_password=False,
        autocorrect=False,
        enable_suggestions=False,
        value=value,
        on_change=on_change,
    )

    controls: list[ft.Control] = [
        ft.Container(width=15 * width_scale),
        text_field,
    ]

    if password:
        eye = ft.Image(
            src=EYE_ASSET,
            width=19.3721 * width_scale,
            height=12.5 * scale,
            fit=ft.BoxFit.CONTAIN,
        )

        def toggle_visibility(_event: ft.ControlEvent) -> None:
            text_field.password = not text_field.password
            eye.src = EYE_ASSET if text_field.password else EYE_ALT_ASSET
            text_field.update()
            eye.update()

        controls.extend(
            [
                ft.GestureDetector(
                    on_tap=toggle_visibility,
                    content=eye,
                ),
                ft.Container(width=14 * width_scale),
            ]
        )

    return positioned(
        ft.Container(
            width=275 * width_scale,
            height=35 * scale,
            bgcolor="#D9D9D9",
            border=ft.Border.all(effect_scale, "#336A09"),
            border_radius=999 * effect_scale,
            shadow=ft.BoxShadow(
                color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                blur_radius=4 * effect_scale,
                offset=ft.Offset(0, 4 * effect_scale),
            ),
            padding=0,
            content=ft.Row(
                width=275 * width_scale,
                height=35 * scale,
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=controls,
            ),
        ),
        48 + horizontal_offset,
        top,
        275,
        35,
        scale,
        horizontal_scale=width_scale,
    )


def build_register_content(
    scale: float,
    *,
    use_reference_background: bool = True,
    horizontal_scale: float | None = None,
    font_scale: float | None = None,
    desktop_factor: float = 0,
    values: dict[str, str] | None = None,
    on_change=None,
    on_submit=None,
    on_sign_in=None,
    on_back=None,
    title: str = "Create Your Account",
    subtitle: str = "Join umAnI and start comparing palay buyers.",
    submit_label: str = "Create Account",
) -> ft.Stack:
    width_scale = horizontal_scale if horizontal_scale is not None else scale
    text_scale = font_scale if font_scale is not None else scale
    effect_scale = min(scale, width_scale)
    form_offset = 11.5 * desktop_factor
    if desktop_factor:
        outer_panel = positioned(
            ft.Image(
                src=OUTER_PANEL_ASSET,
                width=372 * width_scale,
                height=524 * scale,
                fit=ft.BoxFit.FILL,
            ),
            11,
            231,
            372,
            524,
            scale,
            horizontal_scale=width_scale,
        )
        form_panel = positioned(
            ft.Image(
                src=FORM_PANEL_ASSET,
                width=330 * width_scale,
                height=448 * scale,
                fit=ft.BoxFit.FILL,
            ),
            20.5 + form_offset,
            275,
            330,
            448,
            scale,
            horizontal_scale=width_scale,
        )
    else:
        outer_panel = positioned(
            ft.Stack(
                width=364 * width_scale,
                height=516 * scale,
                clip_behavior=ft.ClipBehavior.NONE,
                controls=[
                    ft.Image(
                        src=OUTER_PANEL_ASSET,
                        left=-4 * width_scale,
                        top=0,
                        width=372 * width_scale,
                        height=524 * scale,
                        fit=ft.BoxFit.FILL,
                    )
                ],
            ),
            15,
            231,
            364,
            516,
            scale,
            horizontal_scale=width_scale,
        )
        form_panel = positioned(
            ft.Stack(
                width=322 * width_scale,
                height=440 * scale,
                clip_behavior=ft.ClipBehavior.NONE,
                controls=[
                    ft.Image(
                        src=FORM_PANEL_ASSET,
                        left=-4 * width_scale,
                        top=0,
                        width=330 * width_scale,
                        height=448 * scale,
                        fit=ft.BoxFit.FILL,
                    )
                ],
            ),
            24.5,
            275,
            322,
            440,
            scale,
            horizontal_scale=width_scale,
        )

    layers: list[ft.Control] = []
    if use_reference_background:
        layers.extend(
            [
                ft.Container(bgcolor="#BEB4B4"),
                positioned(
                    ft.Container(
                        bgcolor="#BEB4B4",
                    ),
                    -32,
                    211,
                    425,
                    787,
                    scale,
                    horizontal_scale=width_scale,
                ),
                positioned(
                    ft.Image(
                        src=BACKGROUND_ASSET,
                        fit=ft.BoxFit.FILL,
                        filter_quality=ft.FilterQuality.HIGH,
                    ),
                    -114,
                    169,
                    507,
                    760,
                    scale,
                    horizontal_scale=width_scale,
                ),
                positioned(
                    ft.Container(
                        bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                    ),
                    -114,
                    169,
                    507,
                    760,
                    scale,
                    horizontal_scale=width_scale,
                ),
                positioned(
                    ft.Image(
                        src=TOP_SHAPE_ASSET,
                        fit=ft.BoxFit.FILL,
                    ),
                    -46,
                    -99,
                    522,
                    407,
                    scale,
                    horizontal_scale=width_scale,
                ),
            ]
        )

    layers.extend(
        [
            outer_panel,
            form_panel,
        ]
    )

    if not desktop_factor:
        layers.append(
            positioned(
                ft.Image(
                    src=BACK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                ),
                10,
                62,
                42,
                36,
                scale,
                horizontal_scale=width_scale,
            )
        )

    layers.extend(
        [
            text_layer(
                title,
                0,
                124,
                FRAME_WIDTH,
                40,
                scale,
                size=24,
                weight=ft.FontWeight.W_800,
                horizontal_scale=width_scale,
                font_scale=text_scale,
            ),
            text_layer(
                subtitle,
                0,
                164,
                FRAME_WIDTH,
                22,
                scale,
                size=13,
                weight=ft.FontWeight.W_500,
                italic=True,
                horizontal_scale=width_scale,
                font_scale=text_scale,
            ),
        ]
    )

    values = values or {}
    fields = [
        ("full_name", "Full Name", "Enter your full name", 297, 321, False),
        ("email", "Email Address", "Enter your email address", 364, 384, False),
        ("username", "Username", "Choose a username", 431, 451, False),
        ("password", "Password", "Create a password", 498, 518, True),
        ("confirm_password", "Confirm Password", "Re-enter your password", 562, 582, True),
    ]

    for key, label, placeholder, label_top, field_top, is_password in fields:
        layers.append(
            form_label(
                label,
                label_top,
                scale,
                horizontal_scale=width_scale,
                font_scale=text_scale,
                horizontal_offset=form_offset,
            )
        )
        layers.append(
            build_field(
                placeholder,
                field_top,
                scale,
                password=is_password,
                horizontal_scale=width_scale,
                font_scale=text_scale,
                horizontal_offset=form_offset,
                value=values.get(key, ""),
                on_change=(lambda event, field=key: on_change(field, event)) if on_change else None,
            )
        )

    layers.extend(
        [
            positioned(
                ft.Container(
                    bgcolor="#265304",
                    border=ft.Border.all(
                        effect_scale,
                        ft.Colors.with_opacity(0.72, ft.Colors.BLACK),
                    ),
                    border_radius=999 * effect_scale,
                    shadow=ft.BoxShadow(
                        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                        blur_radius=4 * effect_scale,
                        offset=ft.Offset(0, 4 * effect_scale),
                    ),
                    opacity=0.83,
                ),
                49 + form_offset,
                629,
                275,
                35,
                scale,
                horizontal_scale=width_scale,
            ),
            text_layer(
                submit_label,
                49 + form_offset,
                635,
                275,
                23,
                scale,
                size=13,
                weight=ft.FontWeight.W_800,
                horizontal_scale=width_scale,
                font_scale=text_scale,
            ),
            positioned(ft.Container(bgcolor="#00000000", on_click=on_submit),
                       44 + form_offset, 624, 285, 47, scale, horizontal_scale=width_scale),
            positioned(ft.Container(bgcolor="#00000000", on_click=on_sign_in),
                       42, 678, 309, 32, scale, horizontal_scale=width_scale),
            positioned(ft.Container(bgcolor="#00000000", on_click=on_back),
                       8, 58, 48, 42, scale, horizontal_scale=width_scale),
            positioned(
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4 * width_scale,
                    controls=[
                        ft.Text(
                            "Already have an account?",
                            size=11 * text_scale,
                            color="#2A4F27",
                            font_family="Inter",
                            weight=ft.FontWeight.W_400,
                            no_wrap=True,
                        ),
                        ft.Text(
                            "Sign in",
                            size=13 * text_scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            no_wrap=True,
                        ),
                    ],
                ),
                42,
                682,
                309,
                24,
                scale,
                horizontal_scale=width_scale,
            ),
        ]
    )

    return ft.Stack(
        width=FRAME_WIDTH * width_scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=layers,
    )


def main(page: ft.Page) -> None:
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#536B25"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, MAX_SCALE)
        desktop_factor = 1.0 if width >= 720 else 0.0
        screen_width = FRAME_WIDTH * scale
        screen_height = FRAME_HEIGHT * scale
        offset_x = (width - screen_width) / 2
        offset_y = (height - screen_height) / 2

        controls: list[ft.Control] = [
            ft.Image(
                src=BACKGROUND_ASSET,
                width=width,
                height=height,
                fit=ft.BoxFit.COVER,
            ),
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
            ),
            ft.Container(
                left=offset_x,
                top=offset_y,
                width=screen_width,
                height=screen_height,
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                content=build_register_content(
                    scale,
                    use_reference_background=False,
                    horizontal_scale=scale,
                    font_scale=scale,
                    desktop_factor=desktop_factor,
                ),
            ),
        ]
        if desktop_factor:
            controls.append(
                ft.Container(
                    left=20 * scale,
                    top=20 * scale,
                    width=42 * scale,
                    height=36 * scale,
                    padding=0,
                    content=ft.Image(
                        src=BACK_ASSET,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                )
            )

        root.controls = controls
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))
