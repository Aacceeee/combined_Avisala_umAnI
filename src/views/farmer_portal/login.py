from __future__ import annotations

from pathlib import Path

import flet as ft


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
DESKTOP_WIDTH = 900
MAX_SCALE = 1.15

BACKGROUND_ASSET = "login_background.png"
BRAND_MARK_ASSET = "login_brand_mark.png"
PANEL_ASSET = "login_panel.svg"
GOOGLE_ASSET = "login_google.svg"
SEPARATOR_LEFT_ASSET = "login_separator_left.svg"
SEPARATOR_RIGHT_ASSET = "login_separator_right.svg"
ARROW_ASSET = "login_arrow.svg"
USER_ASSET = "login_user.svg"
PASSWORD_ASSET = "login_password.svg"  # nosec B105
LEAF_ASSET = "login_leaf.svg"
EYE_ASSET = "login_eye.svg"


def positioned(
    control: ft.Control,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float,
) -> ft.Container:
    return ft.Container(
        left=x * scale,
        top=y * scale,
        width=width * scale,
        height=height * scale,
        padding=0,
        content=control,
    )


def text_shadow(scale: float) -> ft.TextStyle:
    return ft.TextStyle(
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
            blur_radius=4 * scale,
            offset=ft.Offset(0, 4 * scale),
        )
    )


def control_shadow(scale: float) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=4 * scale,
        offset=ft.Offset(0, 4 * scale),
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
    underline: bool = False,
) -> ft.Container:
    return positioned(
        ft.Container(
            alignment=ft.Alignment.CENTER,
            content=ft.Text(
                text,
                size=size * scale,
                color=color,
                font_family="Inter",
                weight=weight,
                text_align=align,
                no_wrap=True,
                style=ft.TextStyle(
                    shadow=text_shadow(scale).shadow,
                    decoration=(
                        ft.TextDecoration.UNDERLINE if underline else None
                    ),
                ),
            ),
        ),
        x,
        y,
        width,
        height,
        scale,
    )


def field_container(
    control: ft.Control,
    *,
    top: float,
    scale: float,
) -> ft.Container:
    return positioned(
        ft.Container(
            width=281 * scale,
            height=50 * scale,
            bgcolor="#D9D9D9",
            border=ft.Border.all(scale, "#336A09"),
            border_radius=999 * scale,
            shadow=control_shadow(scale),
            padding=0,
            content=control,
        ),
        56,
        top,
        281,
        50,
        scale,
    )


def build_email_field(
    scale: float,
    on_change=None,
    value: str = "",
    *,
    disabled: bool = False,
) -> ft.Container:
    email = ft.TextField(
        expand=True,
        height=48 * scale,
        value=value,
        hint_text="Email address",
        hint_style=ft.TextStyle(
            size=15 * scale,
            color=ft.Colors.with_opacity(0.4, "#022400"),
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        text_style=ft.TextStyle(
            size=15 * scale,
            color="#022400",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        text_vertical_align=ft.VerticalAlignment.CENTER,
        offset=ft.Offset(0, 0.14),
        cursor_color="#336A09",
        border=ft.InputBorder.NONE,
        content_padding=0,
        filled=False,
        dense=True,
        autocorrect=False,
        enable_suggestions=False,
        disabled=disabled,
        on_change=on_change,
    )

    return field_container(
        ft.Row(
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=20 * scale),
                ft.Image(
                    src=USER_ASSET,
                    width=19 * scale,
                    height=20 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
                ft.Container(width=18 * scale),
                ft.Container(
                    width=1 * scale,
                    height=29 * scale,
                    bgcolor=ft.Colors.with_opacity(0.35, ft.Colors.BLACK),
                ),
                ft.Container(width=13 * scale),
                email,
                ft.Container(width=14 * scale),
            ],
        ),
        top=370,
        scale=scale,
    )


def build_password_field(scale: float, on_change=None, on_toggle=None,
                         value: str = "", password_visible: bool = False,
                         disabled: bool = False) -> ft.Container:
    password = ft.TextField(
        expand=True,
        height=48 * scale,
        hint_text="Password",
        hint_style=ft.TextStyle(
            size=15 * scale,
            color=ft.Colors.with_opacity(0.4, "#022400"),
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        text_style=ft.TextStyle(
            size=15 * scale,
            color="#022400",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        text_vertical_align=ft.VerticalAlignment.CENTER,
        offset=ft.Offset(0, 0.14),
        cursor_color="#336A09",
        border=ft.InputBorder.NONE,
        content_padding=0,
        filled=False,
        dense=True,
        value=value,
        password=not password_visible,
        can_reveal_password=False,
        autocorrect=False,
        enable_suggestions=False,
        disabled=disabled,
        on_change=on_change,
    )

    def toggle_password(_event: ft.ControlEvent) -> None:
        password.password = not password.password
        password.update()
        if on_toggle is not None:
            on_toggle(_event)

    return field_container(
        ft.Row(
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=20 * scale),
                ft.Image(
                    src=PASSWORD_ASSET,
                    width=21 * scale,
                    height=23 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
                ft.Container(width=16 * scale),
                ft.Container(
                    width=1 * scale,
                    height=29 * scale,
                    bgcolor=ft.Colors.with_opacity(0.35, ft.Colors.BLACK),
                ),
                ft.Container(width=13 * scale),
                password,
                ft.Container(width=7 * scale),
                ft.GestureDetector(
                    on_tap=toggle_password,
                    content=ft.Image(
                        src=EYE_ASSET,
                        width=20 * scale,
                        height=20 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ),
                ft.Container(width=12 * scale),
            ],
        ),
        top=443,
        scale=scale,
    )


def build_login_content(
    scale: float,
    *,
    use_mobile_background_crop: bool,
    on_identifier_change=None,
    on_password_change=None,
    on_toggle_password=None,
    on_forgot_password=None,
    on_sign_in=None,
    on_google_sign_in=None,
    on_create_account=None,
    identifier: str = "",
    password: str = "",
    password_visible: bool = False,
    processing: bool = False,
) -> ft.Stack:
    layers: list[ft.Control] = []

    if use_mobile_background_crop:
        # Match the source image's oversized crop inside the mobile frame.
        layers.extend(
            [
                positioned(
                    ft.Image(
                        src=BACKGROUND_ASSET,
                        fit=ft.BoxFit.FILL,
                        filter_quality=ft.FilterQuality.HIGH,
                    ),
                    -278,
                    -333,
                    950,
                    1425,
                    scale,
                ),
                positioned(
                    ft.Container(
                        bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                    ),
                    -278,
                    -333,
                    950,
                    1425,
                    scale,
                ),
            ]
        )

    layers.extend(
        [
        positioned(
            ft.Container(
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                border_radius=52 * scale,
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
            ),
            30.5,
            151,
            332,
            603,
            scale,
        ),
        positioned(
            ft.Stack(
                width=332 * scale,
                height=603 * scale,
                clip_behavior=ft.ClipBehavior.NONE,
                controls=[
                    ft.Image(
                        src=PANEL_ASSET,
                        left=-4 * scale,
                        top=0,
                        width=340 * scale,
                        height=611 * scale,
                        fit=ft.BoxFit.FILL,
                    )
                ],
            ),
            30.5,
            151,
            332,
            603,
            scale,
        ),
        positioned(
            ft.Container(
                border_radius=41 * scale,
                shadow=[control_shadow(scale)],
                content=ft.Image(
                    src=BRAND_MARK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                    filter_quality=ft.FilterQuality.HIGH,
                ),
            ),
            149,
            177,
            95,
            83,
            scale,
        ),
        text_layer(
            "Welcome Back!",
            46,
            285,
            301,
            37,
            scale,
            size=26,
            weight=ft.FontWeight.W_800,
        ),
        text_layer(
            "Log in to continue your umAnI account.",
            34,
            326,
            325,
            26,
            scale,
            size=15,
            weight=ft.FontWeight.W_500,
        ),
        build_email_field(
            scale,
            on_identifier_change,
            identifier,
            disabled=processing,
        ),
        build_password_field(
            scale,
            on_password_change,
            on_toggle_password,
            password,
            password_visible,
            disabled=processing,
        ),
        text_layer(
            "Forgot Password?",
            203,
            496,
            133,
            21,
            scale,
            size=13,
            weight=ft.FontWeight.W_500,
            align=ft.TextAlign.RIGHT,
            underline=True,
        ),
        positioned(
            ft.Container(
                bgcolor="#265304",
                border=ft.Border.all(scale, "#FFFFFF"),
                border_radius=999 * scale,
                shadow=control_shadow(scale),
            ),
            56,
            533,
            281,
            50,
            scale,
        ),
        text_layer(
            "Signing in..." if processing else "Sign In",
            126 if processing else 140,
            543,
            140 if processing else 113,
            30,
            scale,
            size=14 if processing else 16,
            weight=ft.FontWeight.W_800,
        ),
        positioned(
            ft.ProgressRing(
                width=18 * scale,
                height=18 * scale,
                color="#FFFFFF",
                stroke_width=2,
            )
            if processing
            else ft.Image(
                src=ARROW_ASSET,
                fit=ft.BoxFit.CONTAIN,
            ),
            243,
            550,
            22,
            16,
            scale,
        ),
        positioned(
            ft.Image(
                src=SEPARATOR_LEFT_ASSET,
                fit=ft.BoxFit.FILL,
            ),
            56,
            601.5,
            121,
            1,
            scale,
        ),
        positioned(
            ft.Image(
                src=SEPARATOR_RIGHT_ASSET,
                fit=ft.BoxFit.FILL,
            ),
            216,
            601.5,
            121,
            1,
            scale,
        ),
        text_layer(
            "or",
            181,
            589,
            25,
            22,
            scale,
            size=15,
            weight=ft.FontWeight.W_500,
        ),
        positioned(
            ft.Container(
                bgcolor="#D9D9D9",
                border=ft.Border.all(scale, "#336A09"),
                border_radius=999 * scale,
                shadow=control_shadow(scale),
            ),
            56,
            618,
            281,
            50,
            scale,
        ),
        positioned(
            ft.Image(
                src=GOOGLE_ASSET,
                fit=ft.BoxFit.CONTAIN,
            ),
            98,
            637,
            22,
            22,
            scale,
        ),
        text_layer(
            "Sign In with Google",
            120,
            629,
            184,
            32,
            scale,
            size=16,
            color="#043108",
            weight=ft.FontWeight.W_700,
        ),
        text_layer(
            "Don’t have an account?",
            73,
            674,
            247,
            22,
            scale,
            size=14,
            weight=ft.FontWeight.W_400,
        ),
        positioned(
            ft.Container(
                bgcolor="#D9D9D9",
                border=ft.Border.all(scale, "#336A09"),
                border_radius=999 * scale,
            ),
            54,
            701,
            285,
            38,
            scale,
        ),
        positioned(
            ft.Image(
                src=LEAF_ASSET,
                fit=ft.BoxFit.CONTAIN,
            ),
            107,
            708,
            24,
            27,
            scale,
        ),
        text_layer(
            "Create an Account",
            124,
            705,
            183,
            30,
            scale,
            size=14,
            color=ft.Colors.with_opacity(0.83, "#022400"),
            weight=ft.FontWeight.W_600,
        ),
        positioned(
            ft.Container(
                bgcolor="#00000000",
                on_click=None if processing else on_forgot_password,
            ),
            199,
            492,
            141,
            28,
            scale,
        ),
        positioned(
            ft.Container(
                bgcolor="#00000000",
                on_click=None if processing else on_sign_in,
            ),
            52,
            529,
            290,
            58,
            scale,
        ),
        positioned(
            ft.Container(
                bgcolor="#00000000",
                on_click=None if processing else on_google_sign_in,
            ),
            52,
            614,
            290,
            58,
            scale,
        ),
        positioned(
            ft.Container(
                bgcolor="#00000000",
                on_click=None if processing else on_create_account,
            ),
            48,
            696,
            297,
            47,
            scale,
        ),
        ]
    )

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=layers,
    )


def main(page: ft.Page) -> None:
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#080B06"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")

    # Open at the reference frame size; resizing and maximizing remain responsive.

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, MAX_SCALE)
        screen_width = FRAME_WIDTH * scale
        screen_height = FRAME_HEIGHT * scale
        offset_x = (width - screen_width) / 2
        offset_y = (height - screen_height) / 2

        root.controls = [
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
                content=build_login_content(
                    scale,
                    use_mobile_background_crop=False,
                ),
            ),
        ]
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))
