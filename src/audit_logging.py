from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any


logger = logging.getLogger(__name__)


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
