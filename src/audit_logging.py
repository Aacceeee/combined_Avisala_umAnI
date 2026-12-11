from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any


logger = logging.getLogger(__name__)


class PermissionCheckError(RuntimeError):
    """A trusted permission check could not be completed."""


class PermissionDeniedError(PermissionError):
    """The authenticated user does not have the requested permission."""


def require_permission(
    supabase: Any,
    permission: str,
    *,
    resource_id: str | None = None,
) -> None:
    if not isinstance(permission, str) or ":" not in permission:
        raise ValueError("Permissions must use the resource:action format.")

    try:
        response = supabase.rpc(
            "has_permission",
            {"target_permission_key": permission},
        ).execute()
    except Exception as error:
        logger.warning(
            "Permission check failed for %s (%s).",
            permission,
            type(error).__name__,
        )
        raise PermissionCheckError(
            "The account permission could not be verified."
        ) from error

    if getattr(response, "data", None) is True:
        return

    resource, action = permission.rsplit(":", 1)
    legacy_permission = f"{resource}.{action}"
    if legacy_permission != permission:
        try:
            legacy_response = supabase.rpc(
                "has_permission",
                {"target_permission_key": legacy_permission},
            ).execute()
        except Exception as error:
            logger.warning(
                "Legacy permission check failed for %s (%s).",
                legacy_permission,
                type(error).__name__,
            )
            raise PermissionCheckError(
                "The account permission could not be verified."
            ) from error
        if getattr(legacy_response, "data", None) is True:
            return

    record_permission_denial(
        supabase,
        permission,
        permission.split(":", 1)[0],
        resource_id,
    )
    raise PermissionDeniedError("This operation is not permitted.")


def record_permission_denial(
    supabase: Any,
    permission: str,
    resource: str,
    resource_id: str | None = None,
) -> None:
    try:
        result = supabase.functions.invoke(
            "audit-permission-denial",
            {
                "body": {
                    "permission": permission,
                    "resource": resource,
                    "resource_id": resource_id,
                },
                "responseType": "json",
            },
        )
    except Exception:
        logger.exception("Could not submit an authorization-denial audit event.")
        return

    if not isinstance(result, Mapping) or result.get("status") != "success":
        logger.error("The authorization-denial audit endpoint rejected the event.")
