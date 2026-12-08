from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

import flet as ft


ROLE_KEYS = ("farmer", "buyer", "admin", "auditor")


def screen(
    width: float,
    height: float,
    *,
    users: Sequence[Mapping[str, object]],
    error: str = "",
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_refresh: Callable[[ft.ControlEvent], None] | None = None,
    on_create: Callable[[dict[str, str]], None] | None = None,
    on_set_active: Callable[[str, bool], None] | None = None,
    on_assign_role: Callable[[str, str], None] | None = None,
    on_revoke_role: Callable[[str, str], None] | None = None,
) -> ft.Container:
    email = ft.TextField(label="Email", width=290)
    username = ft.TextField(label="Username", width=190)
    full_name = ft.TextField(label="Full name", width=240)
    role = ft.Dropdown(
        label="Role",
        width=150,
        value="farmer",
        options=[ft.DropdownOption(key=value, text=value.title()) for value in ROLE_KEYS],
    )
    business_name = ft.TextField(label="Business name (Buyer)", width=230)
    business_type = ft.Dropdown(
        label="Business type (Buyer)",
        width=200,
        options=[
            ft.DropdownOption(key=value, text=value)
            for value in ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other")
        ],
    )
    address = ft.TextField(label="Address (Buyer)", width=260)
    contact_number = ft.TextField(label="Contact number (Buyer)", width=200)
    phone_number = ft.TextField(label="Phone number (Farmer)", width=200)
    location = ft.TextField(label="Location (Farmer)", width=240)

    def create_account(_event: ft.ControlEvent) -> None:
        if on_create is None:
            return
        on_create(
            {
                "email": email.value or "",
                "username": username.value or "",
                "full_name": full_name.value or "",
                "role": role.value or "farmer",
                "business_name": business_name.value or "",
                "business_type": business_type.value or "",
                "address": address.value or "",
                "contact_number": contact_number.value or "",
                "phone_number": phone_number.value or "",
                "location": location.value or "",
            }
        )

    account_rows: list[ft.Control] = []
    for user in users:
        user_id = str(user.get("user_id") or "")
        roles = user.get("role_keys")
        role_values = (
            [value for value in roles if isinstance(value, str) and value in ROLE_KEYS]
            if isinstance(roles, list)
            else []
        )
        current_role = role_values[0] if role_values else "farmer"
        role_selector = ft.Dropdown(
            width=145,
            value=current_role,
            options=[
                ft.DropdownOption(key=value, text=value.title())
                for value in ROLE_KEYS
            ],
        )
        is_active = user.get("is_active") is True
        account_rows.append(
            ft.Container(
                padding=12,
                border=ft.Border.all(1, "#D9D9D9"),
                border_radius=12,
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Text(
                            f"{user.get('full_name') or user.get('username') or 'Account'}  ·  "
                            f"{user.get('email') or 'No email'}",
                            selectable=True,
                        ),
                        ft.Text(
                            f"ID: {user_id}   Roles: {', '.join(role_values) or 'none'}   "
                            f"Status: {'Active' if is_active else 'Inactive'}",
                            selectable=True,
                        ),
                        ft.Row(
                            wrap=True,
                            controls=[
                                role_selector,
                                ft.TextButton(
                                    "Assign role",
                                    on_click=lambda _event, uid=user_id, select=role_selector: (
                                        on_assign_role(uid, select.value or "")
                                        if on_assign_role is not None
                                        else None
                                    ),
                                ),
                                ft.TextButton(
                                    "Revoke role",
                                    on_click=lambda _event, uid=user_id, select=role_selector: (
                                        on_revoke_role(uid, select.value or "")
                                        if on_revoke_role is not None
                                        else None
                                    ),
                                ),
                                ft.TextButton(
                                    "Deactivate" if is_active else "Reactivate",
                                    on_click=lambda _event, uid=user_id, active=is_active: (
                                        on_set_active(uid, not active)
                                        if on_set_active is not None
                                        else None
                                    ),
                                ),
                            ],
                        ),
                    ],
                ),
            )
        )

    controls: list[ft.Control] = [
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Text("Admin · User access", size=24, weight=ft.FontWeight.BOLD),
                ft.Row(
                    controls=[
                        ft.TextButton("Back", on_click=on_back),
                        ft.TextButton("Refresh", on_click=on_refresh),
                    ]
                ),
            ],
        ),
        ft.Text(
            "Invited Admin and Auditor accounts are provisioned through the restricted "
            "Farmer/Buyer signup trigger, then assigned their approved role.",
            size=12,
        ),
        ft.Text("Invite an account", size=18, weight=ft.FontWeight.W_600),
        ft.Row(wrap=True, controls=[email, username, full_name, role]),
        ft.Row(wrap=True, controls=[business_name, business_type, address, contact_number]),
        ft.Row(wrap=True, controls=[phone_number, location]),
        ft.Button("Send invitation", on_click=create_account),
    ]
    if error:
        controls.append(ft.Text(error, color="#B3261E"))
    controls.extend(
        [
            ft.Text("Existing accounts", size=18, weight=ft.FontWeight.W_600),
            *(account_rows or [ft.Text("No account records were returned.")]),
        ]
    )

    scale = max(0.75, min(width / 1100, height / 820, 1.15))
    return ft.Container(
        expand=True,
        padding=18 * scale,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=12 * scale,
            controls=controls,
        ),
    )
