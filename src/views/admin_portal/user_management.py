from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

import flet as ft

import services.validation
from views.admin_portal import common


ROLE_KEYS = ("farmer", "buyer", "admin", "auditor")
CREATE_ROLE_KEYS = ("farmer", "buyer", "admin")
BUSINESS_TYPES = (
    "Palay Trader",
    "Rice Trader",
    "Rice Mill",
    "Cooperative",
    "Other",
)


def _panel(
    title: str,
    subtitle: str,
    content: ft.Control,
    scale: float,
) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(
            horizontal=18 * scale,
            vertical=16 * scale,
        ),
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.15, "#FFFFFF"),
        ),
        border_radius=32 * scale,
        bgcolor="#4D0A0C07",
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        content=ft.Column(
            spacing=8 * scale,
            controls=[
                ft.Text(
                    title,
                    size=19 * scale,
                    weight=ft.FontWeight.W_700,
                    color="#FFFFFF",
                    font_family="Inter",
                ),
                ft.Text(
                    subtitle,
                    size=12 * scale,
                    color=common.ADMIN_SAGE,
                    font_family="Inter",
                ),
                content,
            ],
        ),
    )


def _field(
    label: str,
    scale: float,
) -> ft.TextField:
    return ft.TextField(
        label=label,
        expand=True,
        filled=True,
        fill_color=ft.Colors.with_opacity(0.58, common.ADMIN_CONTROL),
        border_color=ft.Colors.with_opacity(0.18, "#FFFFFF"),
        focused_border_color=common.ADMIN_LIME,
        border_radius=16 * scale,
        content_padding=ft.Padding.symmetric(
            horizontal=14 * scale,
            vertical=12 * scale,
        ),
        label_style=ft.TextStyle(
            color=common.ADMIN_SAGE_MUTED,
            font_family="Inter",
            size=13 * scale,
        ),
        text_style=ft.TextStyle(
            color="#FFFFFF",
            font_family="Inter",
            size=14 * scale,
        ),
    )


def _confirm(
    page: ft.Page | None,
    title: str,
    message: str,
    action: Callable[[], None],
    scale: float,
) -> None:
    if page is None:
        action()
        return

    def close(_event: ft.ControlEvent) -> None:
        page.pop_dialog()

    def confirm_action(_event: ft.ControlEvent) -> None:
        page.pop_dialog()
        action()

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            bgcolor=common.ADMIN_PANEL,
            title=ft.Text(title, color="#FFFFFF", font_family="Inter"),
            content=ft.Text(
                message,
                color=common.ADMIN_SAGE,
                font_family="Inter",
            ),
            actions=[
                ft.TextButton(
                    "Cancel",
                    style=ft.ButtonStyle(
                        color=common.ADMIN_SAGE,
                        shape=ft.RoundedRectangleBorder(radius=22 * scale),
                    ),
                    on_click=close,
                ),
                ft.Button(
                    "Confirm",
                    style=ft.ButtonStyle(
                        color=common.ADMIN_TEXT,
                        bgcolor=common.ADMIN_LIME,
                        shape=ft.RoundedRectangleBorder(radius=22 * scale),
                    ),
                    on_click=confirm_action,
                ),
            ],
        )
    )


def screen(
    width: float,
    height: float,
    *,
    users: Sequence[Mapping[str, object]],
    error: str = "",
    page: ft.Page | None = None,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_refresh: Callable[[ft.ControlEvent], None] | None = None,
    on_create: Callable[[dict[str, str]], None] | None = None,
    on_set_active: Callable[[str, bool], None] | None = None,
    on_assign_role: Callable[[str, str], None] | None = None,
    on_revoke_role: Callable[[str, str], None] | None = None,
    on_reset_password: Callable[[str], None] | None = None,
    on_approve_auditor: Callable[[str], None] | None = None,
) -> ft.Container:
    is_mobile = width < common.MOBILE_BREAKPOINT
    scale = (
        min(width / common.FRAME_WIDTH, height / common.FRAME_HEIGHT, common.MAX_SCALE)
        if is_mobile
        else common.clamp(min(width / 1366, height / 900), 0.78, common.MAX_SCALE)
    )
    email = _field("Email", scale)
    username = _field("Username", scale)
    full_name = _field("Full Name", scale)
    business_name = _field("Business Name", scale)
    business_type = ft.Dropdown(
        label="Business Type",
        expand=True,
        options=[ft.DropdownOption(key=value, text=value) for value in BUSINESS_TYPES],
        filled=True,
        fill_color=ft.Colors.with_opacity(0.58, common.ADMIN_CONTROL),
        border_color=ft.Colors.with_opacity(0.18, "#FFFFFF"),
        focused_border_color=common.ADMIN_LIME,
        border_radius=16 * scale,
        content_padding=ft.Padding.symmetric(
            horizontal=14 * scale,
            vertical=12 * scale,
        ),
        label_style=ft.TextStyle(
            color=common.ADMIN_SAGE_MUTED,
            font_family="Inter",
            size=13 * scale,
        ),
        text_style=ft.TextStyle(
            color="#FFFFFF",
            font_family="Inter",
            size=14 * scale,
        ),
    )
    address = _field("Business Address", scale)
    contact_number = _field("Contact Number", scale)
    phone_number = _field("Phone Number (optional)", scale)
    location = _field("Location (optional)", scale)
    fields = {
        "email": email,
        "username": username,
        "full_name": full_name,
        "business_name": business_name,
        "business_type": business_type,
        "address": address,
        "contact_number": contact_number,
        "phone_number": phone_number,
        "location": location,
    }

    role = ft.Dropdown(
        label="Role",
        value="farmer",
        width=None if is_mobile else 250,
        expand=is_mobile,
        options=[
            ft.DropdownOption(key=value, text=value.title())
            for value in CREATE_ROLE_KEYS
        ],
        filled=True,
        fill_color=ft.Colors.with_opacity(0.58, common.ADMIN_CONTROL),
        border_color=ft.Colors.with_opacity(0.18, "#FFFFFF"),
        focused_border_color=common.ADMIN_LIME,
        border_radius=16 * scale,
        content_padding=ft.Padding.symmetric(
            horizontal=14 * scale,
            vertical=12 * scale,
        ),
        label_style=ft.TextStyle(
            color=common.ADMIN_SAGE_MUTED,
            font_family="Inter",
            size=13 * scale,
        ),
        text_style=ft.TextStyle(
            color="#FFFFFF",
            font_family="Inter",
            size=14 * scale,
        ),
    )
    form_fields = ft.Column(spacing=10 * scale)
    form_error = ft.Text(
        "",
        color="#FFC7C2",
        size=13 * scale,
        font_family="Inter",
    )

    def field_rows(field_names: list[str]) -> list[ft.Control]:
        if is_mobile:
            return [ft.Row(controls=[fields[name]]) for name in field_names]
        rows: list[ft.Control] = []
        for index in range(0, len(field_names), 2):
            rows.append(
                ft.Row(
                    spacing=14 * scale,
                    controls=[
                        fields[name]
                        for name in field_names[index : index + 2]
                    ],
                )
            )
        return rows

    def refresh_role_fields(_event: ft.ControlEvent | None = None) -> None:
        selected_role = role.value if role.value in ROLE_KEYS else "farmer"
        selected_fields = {
            "farmer": ["email", "username", "full_name", "phone_number", "location"],
            "buyer": [
                "email",
                "username",
                "full_name",
                "business_name",
                "business_type",
                "address",
            ],
            "admin": ["email", "username", "full_name"],
            "auditor": ["email", "username", "full_name"],
        }[selected_role]
        visible = set(selected_fields)
        for name, control in fields.items():
            if name not in visible:
                control.value = ""
                control.error_text = None
        form_error.value = ""
        form_fields.controls = field_rows(selected_fields)
        if page is not None:
            page.update()

    role.on_select = refresh_role_fields
    refresh_role_fields()

    def validate_form(selected_role: str) -> dict[str, str] | None:
        for control in fields.values():
            control.error_text = None

        values = {key: (control.value or "").strip() for key, control in fields.items()}
        checks: list[tuple[str, tuple[bool, str | None]]] = [
            ("email", services.validation.email(values["email"])),
            ("username", services.validation.username(values["username"])),
            ("full_name", services.validation.person_name(values["full_name"])),
        ]
        if selected_role == "buyer":
            checks.extend(
                [
                    ("business_name", services.validation.business_name(values["business_name"])),
                    (
                        "business_type",
                        services.validation.dropdown_value(
                            values["business_type"], BUSINESS_TYPES, "Business type"
                        ),
                    ),
                    ("address", services.validation.address(values["address"], "Business address")),
                ]
            )
        elif selected_role == "farmer":
            if values["phone_number"]:
                checks.append(
                    (
                        "phone_number",
                        services.validation.phone(values["phone_number"], "Phone number"),
                    )
                )
            if values["location"]:
                checks.extend(
                    [
                        ("location", services.validation.address(values["location"], "Location")),
                        (
                            "location",
                            services.validation.text_length(
                                values["location"], "Location", max_length=120
                            ),
                        ),
                    ]
                )

        first_error = ""
        for field_name, (valid, message) in checks:
            if not valid:
                fields[field_name].error_text = message
                first_error = first_error or message or "Check the account details."
        if first_error:
            form_error.value = first_error
            if page is not None:
                page.update()
            return None

        payload = {
            key: values[key]
            for key in ("email", "username", "full_name")
        }
        payload["role"] = selected_role
        if selected_role == "buyer":
            payload.update(
                {
                    key: values[key]
                    for key in (
                        "business_name",
                        "business_type",
                        "address",
                    )
                }
            )
        elif selected_role == "farmer":
            payload.update(
                {
                    key: values[key]
                    for key in ("phone_number", "location")
                    if values[key]
                }
            )
        return payload

    def create_account(_event: ft.ControlEvent) -> None:
        if on_create is None:
            return
        selected_role = role.value if role.value in CREATE_ROLE_KEYS else ""
        payload = validate_form(selected_role)
        if payload is None:
            return
        form_error.value = ""
        _confirm(
            page,
            "Send account invitation?",
            (
                "Supabase Auth will send the account invitation to "
                f"{payload['email']} with the {selected_role.title()} role."
            ),
            lambda: on_create(payload),
            scale,
        )

    account_rows: list[ft.Control] = []
    for user in users:
        user_id = str(user.get("user_id") or "")
        user_email = user.get("email")
        roles = user.get("role_keys")
        role_keys = (
            [value for value in roles if isinstance(value, str)]
            if isinstance(roles, list)
            else []
        )
        is_pending_auditor = "auditor_pending" in role_keys
        role_values = (
            [value for value in role_keys if value in ROLE_KEYS]
        )
        is_active_value = user.get("is_active")
        is_active = is_active_value if isinstance(is_active_value, bool) else None
        verification = user.get("verification_status")
        if "buyer" not in role_values:
            verification_text = "Not applicable"
        elif isinstance(verification, str) and verification.strip():
            verification_text = verification.strip()
        else:
            verification_text = "Status unavailable"
        display_name = str(user.get("full_name") or "Name unavailable")
        display_username = str(user.get("username") or "")
        email_text = (
            user_email.strip()
            if isinstance(user_email, str) and user_email.strip()
            else "Email unavailable"
        )

        role_selector = ft.Dropdown(
            label="Role to modify",
            width=None if is_mobile else 150,
            expand=is_mobile,
            value=role_values[0] if role_values else None,
            options=[ft.DropdownOption(key=value, text=value.title()) for value in ROLE_KEYS],
            filled=True,
            fill_color=ft.Colors.with_opacity(0.58, common.ADMIN_CONTROL),
            border_color=ft.Colors.with_opacity(0.18, "#FFFFFF"),
            focused_border_color=common.ADMIN_LIME,
            border_radius=16 * scale,
            label_style=ft.TextStyle(
                color=common.ADMIN_SAGE_MUTED,
                font_family="Inter",
                size=12 * scale,
            ),
            text_style=ft.TextStyle(
                color="#FFFFFF",
                font_family="Inter",
                size=13 * scale,
            ),
        )

        def action_button(
            label: str,
            title: str,
            message: str,
            callback: Callable[[], None] | None,
            *,
            disabled: bool = False,
        ) -> ft.TextButton:
            return ft.TextButton(
                label,
                height=36 * scale,
                style=ft.ButtonStyle(
                    color=common.ADMIN_LIME,
                    overlay_color=ft.Colors.with_opacity(0.10, common.ADMIN_LIME),
                    shape=ft.RoundedRectangleBorder(radius=22 * scale),
                    text_style=ft.TextStyle(
                        font_family="Inter",
                        size=11 * scale,
                        weight=ft.FontWeight.W_600,
                    ),
                ),
                disabled=disabled or callback is None,
                on_click=(
                    lambda _event, title=title, message=message, callback=callback: (
                        _confirm(page, title, message, callback, scale)
                        if callback is not None
                        else None
                    )
                ),
            )

        assign_button = action_button(
            "Assign role",
            "Assign role?",
            f"Add the selected role to {email_text}.",
            (
                lambda uid=user_id, select=role_selector: on_assign_role(
                    uid, select.value or ""
                )
                if select.value in ROLE_KEYS and on_assign_role is not None
                else None
            ),
            disabled=not user_id or role_selector.value not in ROLE_KEYS,
        )
        revoke_button = action_button(
            "Revoke role",
            "Revoke role?",
            f"Remove the selected role from {email_text}.",
            (
                lambda uid=user_id, select=role_selector: on_revoke_role(
                    uid, select.value or ""
                )
                if select.value in ROLE_KEYS and on_revoke_role is not None
                else None
            ),
            disabled=not user_id or role_selector.value not in ROLE_KEYS,
        )
        reset_button = action_button(
            "Send password reset",
            "Send password reset?",
            f"A password reset email will be sent for {email_text}.",
            (
                lambda uid=user_id: on_reset_password(uid)
                if on_reset_password is not None
                else None
            ),
            disabled=(
                not user_id
                or not isinstance(user_email, str)
                or not user_email.strip()
            ),
        )
        active_button = action_button(
            (
                "Deactivate"
                if is_active is True
                else "Reactivate"
                if is_active is False
                else "Status unavailable"
            ),
            "Change account status?",
            (
                f"{email_text} will be marked {'inactive' if is_active else 'active'}."
            ),
            (
                lambda uid=user_id, active=is_active: on_set_active(uid, not active)
                if active is not None and on_set_active is not None
                else None
            ),
            disabled=is_pending_auditor or not user_id or is_active is None,
        )
        approve_button = action_button(
            "Approve Auditor",
            "Approve Auditor request?",
            (
                f"Grant read-only Auditor access to {email_text}. "
                "The account email must already be confirmed."
            ),
            (
                lambda uid=user_id: on_approve_auditor(uid)
                if on_approve_auditor is not None
                else None
            ),
            disabled=(
                not is_pending_auditor
                or not user_id
                or on_approve_auditor is None
            ),
        )

        def update_role_actions(
            _event: ft.ControlEvent,
            *,
            user_id: str = user_id,
            selector: ft.Dropdown = role_selector,
            assign: ft.TextButton = assign_button,
            revoke: ft.TextButton = revoke_button,
        ) -> None:
            has_selected_role = selector.value in ROLE_KEYS
            assign.disabled = (
                not user_id or not has_selected_role or on_assign_role is None
            )
            revoke.disabled = (
                not user_id or not has_selected_role or on_revoke_role is None
            )
            if page is not None:
                page.update()

        role_selector.on_select = update_role_actions
        status_text = (
            "Awaiting Admin approval"
            if is_pending_auditor
            else "Active"
            if is_active is True
            else "Inactive"
            if is_active is False
            else "Status unavailable"
        )
        role_text = (
            "Auditor (pending approval)"
            if is_pending_auditor
            else ", ".join(value.title() for value in role_values)
            or "No role assigned"
        )
        name_cell = ft.Column(
            spacing=2,
            controls=[
                ft.Text(
                    display_name,
                    weight=ft.FontWeight.W_600,
                    color="#FFFFFF",
                    font_family="Inter",
                    size=14 * scale,
                ),
                ft.Text(
                    f"@{display_username}" if display_username else "Username unavailable",
                    size=11 * scale,
                    color=common.ADMIN_SAGE_MUTED,
                    font_family="Inter",
                ),
            ],
        )
        action_controls: list[ft.Control] = (
            [approve_button, reset_button]
            if is_pending_auditor
            else [
                ft.Row(controls=[role_selector]),
                assign_button,
                revoke_button,
                reset_button,
                active_button,
            ]
        )
        if is_mobile:
            account_rows.append(
                ft.Container(
                    padding=14 * scale,
                    border=ft.Border.all(
                        scale,
                        ft.Colors.with_opacity(0.15, "#FFFFFF"),
                    ),
                    border_radius=24 * scale,
                    bgcolor="#4D0A0C07",
                    blur=ft.Blur(10 * scale, 10 * scale),
                    shadow=common.shadow(scale, blur=8, offset_y=5),
                    content=ft.Column(
                        spacing=7 * scale,
                        controls=[
                            name_cell,
                            ft.Text(
                                email_text,
                                selectable=True,
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            ),
                            ft.Text(
                                f"Role: {role_text}",
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            ),
                            ft.Text(
                                f"Account: {status_text}",
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            ),
                            ft.Text(
                                f"Buyer verification: {verification_text}",
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            ),
                            role_selector,
                            ft.Row(
                                wrap=True,
                                spacing=4 * scale,
                                run_spacing=2 * scale,
                                controls=action_controls[1:],
                            ),
                        ],
                    ),
                )
            )
        else:
            account_rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(name_cell),
                        ft.DataCell(
                            ft.Text(
                                email_text,
                                selectable=True,
                                color="#FFFFFF",
                                font_family="Inter",
                                size=12 * scale,
                            )
                        ),
                        ft.DataCell(
                            ft.Text(
                                role_text,
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            )
                        ),
                        ft.DataCell(
                            ft.Text(
                                status_text,
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            )
                        ),
                        ft.DataCell(
                            ft.Text(
                                verification_text,
                                color=common.ADMIN_SAGE,
                                font_family="Inter",
                                size=12 * scale,
                            )
                        ),
                        ft.DataCell(
                            ft.Container(
                                width=420 * scale,
                                content=ft.Row(
                                    wrap=True,
                                    spacing=4 * scale,
                                    run_spacing=2,
                                    controls=action_controls,
                                ),
                            )
                        ),
                    ]
                )
            )

    def desktop_accounts_table() -> ft.Control:
        if error and not users:
            return ft.Container()
        if not users:
            return ft.Text(
                "No account records were returned.",
                color=common.ADMIN_SAGE,
                font_family="Inter",
                size=13 * scale,
            )
        table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Name / username")),
                ft.DataColumn(ft.Text("Email")),
                ft.DataColumn(ft.Text("Role")),
                ft.DataColumn(ft.Text("Status")),
                ft.DataColumn(ft.Text("Verification")),
                ft.DataColumn(ft.Text("Actions")),
            ],
            rows=account_rows,  # type: ignore[arg-type]
            column_spacing=18 * scale,
            horizontal_margin=12 * scale,
            data_row_min_height=76 * scale,
            data_row_max_height=150 * scale,
            heading_row_height=48 * scale,
            divider_thickness=0.6 * scale,
            horizontal_lines=ft.BorderSide(
                0.6 * scale,
                ft.Colors.with_opacity(0.15, "#FFFFFF"),
            ),
            vertical_lines=ft.BorderSide(
                0.3 * scale,
                ft.Colors.with_opacity(0.08, "#FFFFFF"),
            ),
            heading_row_color=ft.Colors.with_opacity(
                0.12,
                common.ADMIN_CONTROL_RAISED,
            ),
            data_row_color=ft.Colors.with_opacity(0.02, "#FFFFFF"),
            bgcolor=ft.Colors.with_opacity(0.02, common.ADMIN_PANEL),
            data_text_style=ft.TextStyle(
                color="#FFFFFF",
                size=12 * scale,
                font_family="Inter",
            ),
            heading_text_style=ft.TextStyle(
                color=common.ADMIN_LIME,
                weight=ft.FontWeight.W_700,
                size=12 * scale,
                font_family="Inter",
            ),
        )
        return ft.Row(
            scroll=ft.ScrollMode.AUTO,
            controls=[table],
        )

    def desktop_field_layout() -> ft.Control:
        return ft.Column(
            spacing=10 * scale,
            controls=[
                ft.Row(controls=[role]),
                form_fields,
                form_error,
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.Button(
                            "Send invitation",
                            icon=ft.Icons.MAIL_OUTLINE,
                            height=46 * scale,
                            style=ft.ButtonStyle(
                                color=common.ADMIN_TEXT,
                                bgcolor=common.ADMIN_LIME,
                                shape=ft.RoundedRectangleBorder(
                                    radius=24 * scale
                                ),
                                text_style=ft.TextStyle(
                                    font_family="Inter",
                                    size=13 * scale,
                                    weight=ft.FontWeight.W_700,
                                ),
                            ),
                            on_click=create_account,
                        )
                    ],
                ),
            ],
        )

    def mobile_field_layout() -> ft.Control:
        role.width = None
        role.expand = True
        return ft.Column(
            spacing=10 * scale,
            controls=[
                ft.Row(controls=[role]),
                form_fields,
                form_error,
                ft.Row(
                    controls=[
                        ft.Button(
                            "Send invitation",
                            icon=ft.Icons.MAIL_OUTLINE,
                            expand=True,
                            height=46 * scale,
                            style=ft.ButtonStyle(
                                color=common.ADMIN_TEXT,
                                bgcolor=common.ADMIN_LIME,
                                shape=ft.RoundedRectangleBorder(
                                    radius=24 * scale
                                ),
                                text_style=ft.TextStyle(
                                    font_family="Inter",
                                    size=13 * scale,
                                    weight=ft.FontWeight.W_700,
                                ),
                            ),
                            on_click=create_account,
                        )
                    ]
                ),
            ],
        )

    account_content = (
        ft.Column(spacing=10, controls=account_rows)
        if is_mobile and users
        else ft.Column(
            spacing=10,
            controls=[
                desktop_accounts_table(),
            ],
        )
    )
    error_panel: ft.Control | None = (
        ft.Container(
            padding=12 * scale,
            border=ft.Border.all(
                scale,
                ft.Colors.with_opacity(0.20, "#FFC7C2"),
            ),
            border_radius=16 * scale,
            bgcolor=ft.Colors.with_opacity(0.12, "#8B2F2A"),
            content=ft.Text(
                error,
                color="#FFDAD6",
                selectable=True,
                font_family="Inter",
                size=12 * scale,
            ),
        )
        if error
        else None
    )
    intro = ft.Text(
        "Farmer and Buyer invitations collect only their relevant profile details. "
        "Admin and Auditor accounts are invited with the approved role through the "
        "existing restricted provisioning flow.",
        size=12 * scale,
        color=common.ADMIN_SAGE,
        font_family="Inter",
    )
    invitation_panel = _panel(
        "Invite an account",
        "Fields adapt to the selected role. Farmer phone and location are optional.",
        mobile_field_layout() if is_mobile else desktop_field_layout(),
        scale,
    )
    existing_section = _panel(
        "Existing accounts",
        "Manage account roles, activation, verification, and password recovery.",
        ft.Column(
            spacing=12 * scale,
            controls=[
                *([error_panel] if error_panel is not None else []),
                *(
                    [
                        ft.Text(
                            "The records below are from the last successful load and may be stale.",
                            color=common.ADMIN_SAGE_MUTED,
                            size=12 * scale,
                            font_family="Inter",
                        )
                    ]
                    if error and users
                    else []
                ),
                *(
                    [account_content]
                    if users or not error
                    else [
                        ft.Text(
                            "The account list is unavailable until the load error above is resolved.",
                            color=common.ADMIN_SAGE,
                            size=13 * scale,
                            font_family="Inter",
                        )
                    ]
                ),
            ],
        ),
        scale,
    )

    title = ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(
                ft.Icons.ADMIN_PANEL_SETTINGS,
                color="#FFFFFF",
                size=28 * scale,
            ),
            ft.Text(
                "Admin · User Access",
                size=24 * scale,
                weight=ft.FontWeight.W_800,
                color="#FFFFFF",
                font_family="Inter",
                style=common.text_shadow(scale),
            ),
        ],
    )
    navigation_actions = ft.Row(
        spacing=4 * scale,
        controls=[
            ft.TextButton(
                "Back",
                icon=ft.Icons.ARROW_BACK,
                style=ft.ButtonStyle(
                    color=common.ADMIN_LIME,
                    shape=ft.RoundedRectangleBorder(radius=22 * scale),
                    text_style=ft.TextStyle(font_family="Inter", size=12 * scale),
                ),
                on_click=on_back,
            ),
            ft.TextButton(
                "Refresh",
                icon=ft.Icons.REFRESH,
                style=ft.ButtonStyle(
                    color=common.ADMIN_LIME,
                    shape=ft.RoundedRectangleBorder(radius=22 * scale),
                    text_style=ft.TextStyle(font_family="Inter", size=12 * scale),
                ),
                on_click=on_refresh,
            ),
        ],
    )
    heading: ft.Control = (
        ft.Column(
            spacing=6 * scale,
            controls=[title, navigation_actions],
        )
        if is_mobile
        else ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[title, navigation_actions],
        )
    )

    content = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=14 * scale,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[heading, intro, invitation_panel, existing_section],
    )
    if is_mobile:
        return ft.Container(
            expand=True,
            padding=12 * scale,
            content=content,
        )
    return ft.Container(
        expand=True,
        alignment=ft.Alignment.TOP_CENTER,
        padding=18 * scale,
        content=ft.Container(
            width=min(width - 36 * scale, 1440 * scale),
            expand=True,
            content=content,
        ),
    )
