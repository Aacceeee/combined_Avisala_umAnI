from __future__ import annotations

import flet as ft

from views.admin_portal import common
from data.admin_portal.data import AdminBuyer
from views.admin_portal.register_buyer import (
    BuyerRegistrationState,
    _account_settings,
    _back_button,
    _business_type_field,
    _field,
    _section,
)


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT


def _actions(scale: float, on_cancel, on_save) -> ft.Row:
    def button(label: str, icon: ft.Icons, primary: bool, handler) -> ft.Container:
        return ft.Container(
            expand=True,
            height=40 * scale,
            bgcolor="#245B15" if primary else "#EEEFE1",
            border=ft.Border.all(1 * scale, "#FFFFFF") if primary else None,
            border_radius=24 * scale,
            alignment=ft.Alignment.CENTER,
            shadow=common.shadow(scale, blur=4, offset_y=3),
            on_click=handler,
            content=ft.Row(
                tight=True,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8 * scale,
                controls=[
                    ft.Icon(icon, size=19 * scale, color="#FFFFFF" if primary else "#173D12"),
                    ft.Text(label, size=14 * scale, color="#FFFFFF" if primary else "#173D12",
                            font_family="Inter", weight=ft.FontWeight.W_700, no_wrap=True),
                ],
            ),
        )

    return ft.Row(
        spacing=10 * scale,
        controls=[
            button("Cancel", ft.Icons.CLOSE, False, on_cancel),
            button("Save Changes", ft.Icons.SAVE, True, on_save),
        ],
    )


def _content(scale, buyer: AdminBuyer, state: BuyerRegistrationState,
             on_field_change, on_type_change, on_setting, on_cancel, on_save,
             *, compact: bool, include_settings: bool = True,
             contact_editable: bool = True,
             field_errors: dict[str, str] | None = None) -> list[ft.Control]:
    field_errors = field_errors or {}
    heading = ft.Column(
        spacing=1 * scale,
        controls=[
            ft.Text("Edit Buyer Details", size=(22 if compact else 28) * scale, color="#FFFFFF",
                    font_family="Inter", weight=ft.FontWeight.W_800, no_wrap=True,
                    style=common.text_shadow(scale)),
            ft.Text(f"Update the registered information for {buyer.business_name}.",
                    size=(12 if compact else 15) * scale, color="#FFFFFF", font_family="Inter",
                    no_wrap=True, style=common.text_shadow(scale)),
        ],
    )
    business = _section(
        scale, "Business Information", ft.Icons.STORE,
        [
            _field(scale, "Business Name", ft.Icons.BUSINESS, state.business_name,
                   "Enter business name...", lambda event: on_field_change("business_name", event),
                   error_text=field_errors.get("business_name")),
            _business_type_field(scale, state.business_type, on_type_change,
                                 error_text=field_errors.get("business_type")),
            _field(scale, "Address / Location", ft.Icons.LOCATION_ON, state.address,
                   "Enter address or location...", lambda event: on_field_change("address", event),
                   error_text=field_errors.get("address")),
        ],
    )
    contact = _section(
        scale, "Contact Information", ft.Icons.PHONE,
        [
            _field(scale, "Contact Number", ft.Icons.PHONE, state.contact_number,
                   "Enter phone number...", lambda event: on_field_change("contact_number", event),
                   keyboard_type=ft.KeyboardType.PHONE,
                   disabled=not contact_editable,
                   error_text=field_errors.get("contact_number")),
            *(
                [
                    ft.Text(
                        "Contact editing is unavailable until secure contact storage is configured.",
                        size=11 * scale,
                        color=common.ADMIN_SAGE_MUTED,
                        font_family="Inter",
                    )
                ]
                if not contact_editable
                else []
            ),
            _field(scale, "Email Address", ft.Icons.EMAIL, state.email,
                   "Enter email address...", lambda event: on_field_change("email", event),
                   keyboard_type=ft.KeyboardType.EMAIL,
                   error_text=field_errors.get("email")),
        ],
    )
    settings = _account_settings(scale, state, on_setting, compact=compact)
    actions = _actions(scale, on_cancel, on_save)
    controls: list[ft.Control] = [heading]
    if compact:
        controls.extend([business, contact])
    else:
        controls.append(ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[ft.Container(expand=5, content=business), ft.Container(expand=4, content=contact)],
        ))
    if include_settings:
        controls.append(settings)
    controls.append(actions)
    return controls


def mobile_screen(scale: float, buyer: AdminBuyer, state: BuyerRegistrationState, *,
                  on_back, on_field_change, on_type_change, on_setting, on_save,
                  include_settings: bool = True,
                  contact_editable: bool = True,
                  on_dashboard=None, on_buyers=None, on_offers=None,
                  field_errors: dict[str, str] | None = None) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back),
            ft.Container(
                left=15 * scale, top=160 * scale, width=363 * scale, height=600 * scale,
                bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale, blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7), padding=12 * scale,
                content=ft.Column(
                    expand=True, scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=8 * scale,
                    controls=_content(scale, buyer, state, on_field_change, on_type_change,
                                      on_setting, on_back, on_save, compact=True,
                                      include_settings=include_settings,
                                      contact_editable=contact_editable,
                                      field_errors=field_errors),
                ),
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale, top=782 * scale,
                content=common.mobile_navigation(scale, active="Buyers", on_dashboard=on_dashboard,
                                                 on_buyers=on_buyers, on_offers=on_offers),
            ),
        ],
    )


def desktop_screen(width: float, height: float, buyer: AdminBuyer, state: BuyerRegistrationState, *,
                   on_back, on_field_change, on_type_change, on_setting, on_save,
                   include_settings: bool = True,
                   contact_editable: bool = True,
                   on_dashboard=None, on_buyers=None, on_offers=None,
                   field_errors: dict[str, str] | None = None) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    panel_width = min(content_width - 40 * scale, 980 * scale)
    header = common.desktop_header(scale, active="Buyers", on_dashboard=on_dashboard,
                                   on_buyers=on_buyers, on_offers=on_offers, width=content_width)
    panel = ft.Container(
        left=(width - panel_width) / 2, top=112 * scale, width=panel_width,
        bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale, blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7), padding=14 * scale,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=9 * scale,
            controls=_content(scale, buyer, state, on_field_change, on_type_change,
                              on_setting, on_back, on_save, compact=False,
                              include_settings=include_settings,
                              contact_editable=contact_editable,
                              field_errors=field_errors),
        ),
    )
    return ft.Stack(
        width=width, height=height, clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width, content=header),
            _back_button(scale, on_back, left=side, top=76), panel,
        ],
    )
