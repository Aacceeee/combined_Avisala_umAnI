from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MESSAGE = (
    "We couldn't sign you in. Check your email address and password, then try again."
)
ACCOUNT_DEACTIVATED_MESSAGE = (
    "Your account has been deactivated by an administrator. Please contact support."
)
LOGIN_LOCKOUT_MESSAGE = (
    "For your security, sign-in is paused after several unsuccessful attempts. "
    "Please wait 15 minutes before trying again."
)
LOCKOUT_CHECK_ERROR_MESSAGE = "Unable to sign in right now. Please try again."


class AuthenticationError(RuntimeError):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.user_message = message


class AccountDeactivatedError(AuthenticationError):
    def __init__(self) -> None:
        super().__init__(ACCOUNT_DEACTIVATED_MESSAGE)


@dataclass(frozen=True)
class AuthenticatedAccount:
    user_id: str
    role: str


def _error_code(error: Exception) -> str:
    return str(getattr(error, "code", "") or "").casefold()


def _is_missing_access_status_rpc(error: Exception) -> bool:
    message = str(error).casefold()
    return _error_code(error) == "pgrst202" or (
        "current_user_access_status" in message and "not find" in message
    )


def _sign_out_after_rejection(supabase: Any) -> None:
    try:
        logout_user(supabase)
    except Exception as error:
        logger.error(
            "Could not revoke the rejected Supabase session (%s).",
            type(error).__name__,
        )


def _record_auth_event(supabase: Any, event: str, values: dict[str, str]) -> bool:
    try:
        supabase.rpc(event, values).execute()
    except Exception:
        logger.exception("Could not persist the authentication audit event %s.", event)
        return False
    return True


def _invoke_login_lockout(
    supabase: Any,
    body: dict[str, str],
) -> Any:
    functions = getattr(supabase, "functions", None)
    invoke = getattr(functions, "invoke", None)
    if not callable(invoke):
        raise RuntimeError("The login lockout Edge Function is unavailable.")
    return invoke(
        "login-lockout",
        {"body": body, "responseType": "json"},
    )


def _login_lockout_response_data(result: Any) -> Mapping[str, Any] | None:
    if isinstance(result, Mapping):
        return result
    data = getattr(result, "data", None)
    return data if isinstance(data, Mapping) else None


def _check_login_lockout(supabase: Any, email: str) -> None:
    try:
        result = _invoke_login_lockout(
            supabase,
            {"action": "check", "email": email},
        )
    except Exception as error:
        logger.exception("Could not check the server-side login lockout.")
        raise AuthenticationError(LOCKOUT_CHECK_ERROR_MESSAGE) from error

    response_data = _login_lockout_response_data(result)
    if response_data is not None and response_data.get("status") == "ready":
        return
    if response_data is not None and response_data.get("status") == "locked":
        raise AuthenticationError(LOGIN_LOCKOUT_MESSAGE)
    if response_data is not None and response_data.get("status") == "failed":
        raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE)
    raise AuthenticationError(LOCKOUT_CHECK_ERROR_MESSAGE)


def _record_failed_login(
    supabase: Any,
    email: str,
) -> None:
    try:
        result = _invoke_login_lockout(
            supabase,
            {"action": "failure", "email": email},
        )
    except Exception as error:
        logger.exception("Could not record the failed login with the server.")
        raise AuthenticationError(LOCKOUT_CHECK_ERROR_MESSAGE) from error
    response_data = _login_lockout_response_data(result)
    if response_data is None or response_data.get("status") != "recorded":
        logger.error("The server rejected the failed-login audit event.")
        raise AuthenticationError(LOCKOUT_CHECK_ERROR_MESSAGE)


def _clear_successful_login_lockout(supabase: Any) -> None:
    try:
        result = _invoke_login_lockout(supabase, {"action": "clear"})
    except Exception as error:
        logger.exception("Could not clear the successful account login lockout.")
        _sign_out_after_rejection(supabase)
        raise AuthenticationError(LOCKOUT_CHECK_ERROR_MESSAGE) from error

    response_data = _login_lockout_response_data(result)
    if response_data is not None and response_data.get("status") == "cleared":
        return

    _sign_out_after_rejection(supabase)
    if response_data is not None and response_data.get("status") == "failed":
        raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE)
    raise AuthenticationError(LOCKOUT_CHECK_ERROR_MESSAGE)


def _legacy_account_status(
    supabase: Any, user_id: str
) -> tuple[str | None, bool | None]:
    try:
        profile_response = (
            supabase.table("profiles")
            .select("role")
            .eq("id", user_id)
            .maybe_single()
            .execute()
        )
    except Exception as error:
        raise AuthenticationError(
            "Unable to load your account profile. Please try again."
        ) from error

    profile = getattr(profile_response, "data", None)
    if not isinstance(profile, dict):
        return None, None

    role = profile.get("role")
    if not isinstance(role, str):
        return None, None
    role = role.casefold()
    return role, True


def _account_status(supabase: Any, user_id: str) -> tuple[str | None, bool | None]:
    rpc = getattr(supabase, "rpc", None)
    if not callable(rpc):
        logger.warning(
            "The Supabase client has no account-status RPC support; using the "
            "legacy profile role lookup for login routing."
        )
        return _legacy_account_status(supabase, user_id)

    try:
        response = rpc("current_user_access_status").execute()
    except NotImplementedError:
        logger.warning(
            "The account-status RPC is unavailable in this client; using the "
            "legacy profile role lookup for login routing."
        )
        return _legacy_account_status(supabase, user_id)
    except Exception as error:
        if _is_missing_access_status_rpc(error):
            logger.warning(
                "RBAC account-status RPC is not deployed; using the legacy "
                "profile role lookup for login routing."
            )
            return _legacy_account_status(supabase, user_id)
        raise AuthenticationError(
            "Unable to verify your account status. Please try again."
        ) from error

    rows = getattr(response, "data", None)
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        return None, None

    role = rows[0].get("role_key")
    active = rows[0].get("is_active")
    if not isinstance(role, str) or not isinstance(active, bool):
        return None, None
    return role.casefold(), active


def _invalid_credentials(error: Exception) -> bool:
    code = _error_code(error)
    message = str(getattr(error, "message", error)).casefold()
    return code in {
        "email_not_confirmed",
        "invalid_credentials",
        "invalid_login_credentials",
    } or "invalid login credentials" in message


def _user_message(error: Exception) -> str:
    code = _error_code(error)
    message = str(getattr(error, "message", error)).casefold()
    if code == "email_not_confirmed" or "email not confirmed" in message:
        return INVALID_CREDENTIALS_MESSAGE
    if _invalid_credentials(error):
        return INVALID_CREDENTIALS_MESSAGE
    return "Unable to sign in right now. Please try again."


def authenticate_user(
    supabase: Any,
    email: str,
    password: str,
) -> AuthenticatedAccount:
    normalized_email = email.strip()
    _check_login_lockout(supabase, normalized_email)
    try:
        response = supabase.auth.sign_in_with_password(
            {"email": normalized_email, "password": password}
        )
    except Exception as error:
        if _invalid_credentials(error):
            _record_failed_login(supabase, normalized_email)
        raise AuthenticationError(_user_message(error)) from error

    user = getattr(response, "user", None)
    user_id = getattr(user, "id", None)
    if not isinstance(user_id, str) or not user_id:
        _record_failed_login(supabase, normalized_email)
        raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE)

    _clear_successful_login_lockout(supabase)
    if not _record_auth_event(supabase, "record_login_success", {}):
        _sign_out_after_rejection(supabase)
        raise AuthenticationError(
            "Unable to complete sign-in because the security audit could not be recorded."
        )
    try:
        role, active = _account_status(supabase, user_id)
    except AuthenticationError:
        _sign_out_after_rejection(supabase)
        raise

    if role == "auditor_pending":
        _sign_out_after_rejection(supabase)
        raise AuthenticationError(
            "Your Auditor access request is awaiting Admin approval."
        )
    if role not in {"farmer", "buyer", "admin", "auditor"}:
        _sign_out_after_rejection(supabase)
        raise AuthenticationError("This account is not authorized to access a portal.")
    if active is None:
        _sign_out_after_rejection(supabase)
        raise AuthenticationError(
            "Unable to verify your account status. Please contact support."
        )
    if not active:
        _sign_out_after_rejection(supabase)
        raise AccountDeactivatedError()
    return AuthenticatedAccount(user_id=user_id, role=role)


def reauthenticate_current_user(
    supabase: Any,
    password: str,
) -> AuthenticatedAccount:
    try:
        response = supabase.auth.get_user()
    except Exception as error:
        raise AuthenticationError(
            "Could not verify your identity. Please sign in again."
        ) from error

    user = getattr(response, "user", None)
    user_id = getattr(user, "id", None)
    email = getattr(user, "email", None)
    if not isinstance(user_id, str) or not user_id or not isinstance(email, str):
        raise AuthenticationError(
            "Could not verify your identity. Please sign in again."
        )

    account = authenticate_user(supabase, email, password)
    if account.user_id != user_id:
        _sign_out_after_rejection(supabase)
        raise AuthenticationError(INVALID_CREDENTIALS_MESSAGE)
    return account


def logout_user(supabase: Any) -> None:
    revocation_failed = False
    try:
        response = supabase.rpc("revoke_current_auth_session", {}).execute()
        if getattr(response, "data", None) is not True:
            revocation_failed = True
    except Exception:
        revocation_failed = True

    sign_out_failed = False
    try:
        supabase.auth.sign_out({"scope": "local"})
    except Exception:
        sign_out_failed = True

    if revocation_failed:
        raise RuntimeError(
            "The server session revocation could not be confirmed."
        ) from None
    if sign_out_failed:
        raise RuntimeError("The local Supabase session could not be cleared.") from None
