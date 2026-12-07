"""Local cache for Gemini API responses.

Implements API5: caches the last successful Gemini response locally in a
JSON file in the platform-appropriate user data directory, records the fetch
timestamp, and makes the cached response available when the API is
unavailable. Never overwrites a valid cache with an unsuccessful, empty,
malformed, or invalid response.
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


APP_NAME = "umanI"
CACHE_SUBDIR = "cache"
CACHE_FILE_EXTENSION = ".json"

# Default maximum age for cached responses: 24 hours.
DEFAULT_MAX_AGE_HOURS = 24


@dataclass(frozen=True)
class CacheEntry:
    """A single cached Gemini response."""

    key: str
    response_data: dict
    timestamp: str  # ISO 8601 UTC timestamp


def _user_cache_dir() -> Path:
    """Return the platform-appropriate user cache directory for this app."""
    home = Path.home()
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA", str(home))
        return Path(base) / APP_NAME / CACHE_SUBDIR
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / APP_NAME / CACHE_SUBDIR
    # Linux and other POSIX platforms
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / APP_NAME / CACHE_SUBDIR
    return home / ".local" / "share" / APP_NAME / CACHE_SUBDIR


def _sanitize_key(key: str) -> str:
    """Sanitize a cache key into a safe filename."""
    # Replace any character that is not alphanumeric, dash, underscore, or dot
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", key)
    # Limit filename length
    if len(safe) > 120:
        safe = safe[:120]
    return safe or "unknown"


class GeminiCache:
    """File-based JSON cache for Gemini API responses.

    Each cache entry is stored as a separate JSON file named after a
    sanitized cache key. The file contains the response data and an ISO
    8601 UTC timestamp.
    """

    def __init__(self, cache_dir: Path | None = None, max_age_hours: float = DEFAULT_MAX_AGE_HOURS) -> None:
        self._dir = cache_dir or _user_cache_dir()
        self._max_age = timedelta(hours=max_age_hours)
        self._dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        return self._dir / f"{_sanitize_key(key)}{CACHE_FILE_EXTENSION}"

    def save(self, key: str, response_data: dict) -> None:
        """Save a successful Gemini response to the cache.

        Does nothing if response_data is empty or missing required fields.
        """
        if not response_data or not isinstance(response_data, dict):
            return
        # Only cache responses that appear valid (have recognized_statement)
        if "recognized_statement" not in response_data:
            return

        entry = CacheEntry(
            key=key,
            response_data=response_data,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        path = self._path_for(key)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "key": entry.key,
                        "response_data": entry.response_data,
                        "timestamp": entry.timestamp,
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        except (OSError, ValueError, TypeError):
            # Never crash the app because of cache write failures
            pass

    def _is_expired(self, timestamp: str) -> bool:
        """Check whether a cache timestamp is older than the max age.

        Returns True if the entry is expired, False otherwise.
        Invalid or unparseable timestamps are treated as expired.
        """
        try:
            parsed = datetime.fromisoformat(timestamp)
        except (ValueError, TypeError):
            return True
        # Ensure timezone-aware comparison
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - parsed > self._max_age

    def load(self, key: str) -> CacheEntry | None:
        """Load a cached response for the given key.

        Returns None if the cache file is missing, unreadable, malformed,
        missing required fields, or expired.
        """
        path = self._path_for(key)
        if not path.is_file():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError, json.JSONDecodeError):
            return None

        if not isinstance(data, dict):
            return None
        response_data = data.get("response_data")
        timestamp = data.get("timestamp")
        if not isinstance(response_data, dict) or not isinstance(timestamp, str):
            return None
        if "recognized_statement" not in response_data:
            return None

        stored_key = data.get("key")
        if stored_key != key:
            return None

        if self._is_expired(timestamp):
            return None

        return CacheEntry(
            key=key,
            response_data=response_data,
            timestamp=timestamp,
        )

    def clear(self) -> None:
        """Remove all cache files."""
        try:
            for path in self._dir.glob(f"*{CACHE_FILE_EXTENSION}"):
                path.unlink()
        except OSError:
            pass
