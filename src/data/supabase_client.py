import os
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values, load_dotenv
from httpx import Client as HttpxClient, Timeout
from supabase import Client, ClientOptions, create_client
from supabase_functions._sync.functions_client import _RedirectGuardClient

_process_environment = set(os.environ)
load_dotenv()
_staging_env_file = Path(__file__).resolve().parents[2] / ".env.staging"
if os.getenv("SUPABASE_ENVIRONMENT", "").strip().lower() in {"", "staging"}:
    for name, value in dotenv_values(_staging_env_file).items():
        if name not in _process_environment and value is not None:
            os.environ[name] = value

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")
SUPABASE_ENVIRONMENT = os.getenv("SUPABASE_ENVIRONMENT", "default").strip().lower()
SUPABASE_STAGING_URL = os.getenv("SUPABASE_STAGING_URL")
SUPABASE_STAGING_PUBLISHABLE_KEY = os.getenv(
    "SUPABASE_STAGING_PUBLISHABLE_KEY"
)


def _supabase_credentials() -> tuple[str, str]:
    if SUPABASE_ENVIRONMENT == "staging":
        url = SUPABASE_STAGING_URL
        key = SUPABASE_STAGING_PUBLISHABLE_KEY
        environment_label = "staging"
    elif SUPABASE_ENVIRONMENT in {"default", "development", "production"}:
        url = SUPABASE_URL
        key = SUPABASE_PUBLISHABLE_KEY
        environment_label = SUPABASE_ENVIRONMENT
    else:
        raise RuntimeError("SUPABASE_ENVIRONMENT must be staging, development, or production.")

    if not url or not key:
        raise RuntimeError(
            f"Supabase {environment_label} environment variables are missing."
        )
    return url, key


def supabase_credentials_configured() -> bool:
    try:
        _supabase_credentials()
    except RuntimeError:
        return False
    return True


def create_supabase_http_client() -> HttpxClient:
    return _RedirectGuardClient(
        timeout=Timeout(120),
        follow_redirects=True,
        http2=True,
    )


def get_supabase_client(
    *,
    flow_type: Literal["pkce", "implicit"] = "pkce",
) -> Client:
    supabase_url, publishable_key = _supabase_credentials()

    return create_client(
        supabase_url,
        publishable_key,
        options=ClientOptions(
            flow_type=flow_type,
            httpx_client=create_supabase_http_client(),
        ),
    )