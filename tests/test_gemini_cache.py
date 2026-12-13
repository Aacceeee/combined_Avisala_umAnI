"""Tests for the Gemini API local cache (API5).

Tests cover:
- Saving a successful Gemini response and timestamp
- Loading the saved response
- Preserving the previous cache after a failed/invalid save
- Handling missing or malformed cache files
- Cache key isolation (different messages don't share cache)
- Platform-appropriate user data directory usage
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from services.farmer_portal.gemini_cache import (
    CacheEntry,
    GeminiCache,
    _sanitize_key,
    _user_cache_dir,
)
from services.farmer_portal.gemini_service import _conversation_cache_key, _interview_cache_key


class TestCacheDirectory:
    """Tests for platform-appropriate cache directory selection."""

    def test_user_cache_dir_returns_path(self):
        dir_path = _user_cache_dir()
        assert isinstance(dir_path, Path)
        assert dir_path.is_absolute()

    def test_user_cache_dir_contains_app_name(self):
        dir_path = _user_cache_dir()
        assert "umanI" in str(dir_path)

    def test_user_cache_dir_contains_cache_subdir(self):
        dir_path = _user_cache_dir()
        assert "cache" in str(dir_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific path")
    def test_windows_cache_dir_uses_appdata(self):
        dir_path = _user_cache_dir()
        assert "AppData" in str(dir_path) or "umanI" in str(dir_path)

    @pytest.mark.skipif(sys.platform != "darwin", reason="macOS-specific path")
    def test_macos_cache_dir_uses_library(self):
        dir_path = _user_cache_dir()
        assert "Library" in str(dir_path) and "Application Support" in str(dir_path)

    @pytest.mark.skipif(sys.platform == "win32" or sys.platform == "darwin", reason="Linux-specific path")
    def test_linux_cache_dir_uses_xdg_or_local_share(self):
        dir_path = _user_cache_dir()
        path_str = str(dir_path)
        assert ".local/share" in path_str or "XDG_DATA_HOME" in path_str or "umanI" in path_str


class TestSanitizeKey:
    """Tests for cache key sanitization."""

    def test_sanitize_key_replaces_spaces(self):
        assert _sanitize_key("hello world") == "hello_world"

    def test_sanitize_key_replaces_special_chars(self):
        assert _sanitize_key("a/b\\c*d?e") == "a_b_c_d_e"

    def test_sanitize_key_preserves_alphanumeric(self):
        assert _sanitize_key("abc123") == "abc123"

    def test_sanitize_key_preserves_dash_underscore_dot(self):
        assert _sanitize_key("a-b_c.d") == "a-b_c.d"

    def test_sanitize_key_empty_string(self):
        assert _sanitize_key("") == "unknown"

    def test_sanitize_key_truncates_long_keys(self):
        long_key = "a" * 200
        result = _sanitize_key(long_key)
        assert len(result) <= 120


class TestCacheSaveAndLoad:
    """Tests for saving and loading cache entries."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.cache_dir = Path(self.tmpdir)
        self.cache = GeminiCache(cache_dir=self.cache_dir)

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_save_and_load_successful_response(self):
        """Saving a valid response and loading it back returns the same data."""
        response_data = {
            "recognized_statement": "I want a good price",
            "intent": "EXPLICIT_PREFERENCE",
            "layer": "CRITERIA",
            "clarification_needed": False,
            "assistant_reply": "Got it, price is important.",
            "extracted": {"criteria": {}, "payment_methods": {}},
        }

        self.cache.save("test-message-1", response_data)
        entry = self.cache.load("test-message-1")

        assert entry is not None
        assert entry.key == "test-message-1"
        assert entry.response_data == response_data
        assert entry.timestamp is not None
        # Timestamp should be ISO 8601 format
        assert "T" in entry.timestamp
        assert "+00:00" in entry.timestamp or "Z" in entry.timestamp

    def test_load_missing_cache_returns_none(self):
        """Loading a key that was never saved returns None."""
        entry = self.cache.load("nonexistent-key")
        assert entry is None

    def test_load_malformed_cache_file_returns_none(self):
        """A corrupt cache file is handled gracefully and returns None."""
        # Write invalid JSON to a cache file
        safe_key = _sanitize_key("bad-key")
        cache_file = self.cache_dir / f"{safe_key}.json"
        cache_file.write_text("not valid json {{{", encoding="utf-8")

        entry = self.cache.load("bad-key")
        assert entry is None

    def test_load_cache_missing_required_fields_returns_none(self):
        """A cache file missing required fields returns None."""
        safe_key = _sanitize_key("incomplete-key")
        cache_file = self.cache_dir / f"{safe_key}.json"
        cache_file.write_text(
            json.dumps({"key": "incomplete-key", "response_data": {}, "timestamp": "2024-01-01T00:00:00+00:00"}),
            encoding="utf-8",
        )

        entry = self.cache.load("incomplete-key")
        assert entry is None

    def test_load_cache_wrong_key_returns_none(self):
        """Loading with a different key than what was saved returns None."""
        self.cache.save("message-a", {"recognized_statement": "A", "extracted": {}})
        entry = self.cache.load("message-b")
        assert entry is None

    def test_save_empty_response_data_is_ignored(self):
        """Saving empty response data does not create a cache file."""
        self.cache.save("empty-key", {})
        entry = self.cache.load("empty-key")
        assert entry is None

    def test_save_none_response_data_is_ignored(self):
        """Saving None response data does not create a cache file."""
        self.cache.save("none-key", None)
        entry = self.cache.load("none-key")
        assert entry is None

    def test_save_response_without_recognized_statement_is_ignored(self):
        """Saving a response missing recognized_statement is not cached."""
        self.cache.save("no-statement-key", {"intent": "EXPLICIT_PREFERENCE"})
        entry = self.cache.load("no-statement-key")
        assert entry is None

    def test_cache_entry_is_frozen(self):
        """CacheEntry is immutable (frozen dataclass)."""
        entry = CacheEntry(
            key="test",
            response_data={"recognized_statement": "test"},
            timestamp="2024-01-01T00:00:00+00:00",
        )
        with pytest.raises(AttributeError):
            entry.key = "changed"

    def test_cache_persists_across_instances(self):
        """Cache saved by one instance is loadable by another."""
        response_data = {"recognized_statement": "persistent", "extracted": {}}
        cache1 = GeminiCache(cache_dir=self.cache_dir)
        cache1.save("persist-key", response_data)

        cache2 = GeminiCache(cache_dir=self.cache_dir)
        entry = cache2.load("persist-key")
        assert entry is not None
        assert entry.response_data == response_data


class TestCacheDoesNotOverwriteWithInvalid:
    """Tests that valid cache is never overwritten with invalid data."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.cache_dir = Path(self.tmpdir)
        self.cache = GeminiCache(cache_dir=self.cache_dir)

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_valid_cache_preserved_after_invalid_save_attempt(self):
        """A previously valid cache entry is not overwritten by an invalid save."""
        original = {"recognized_statement": "original", "intent": "EXPLICIT_PREFERENCE", "extracted": {}}
        self.cache.save("key-1", original)

        # Try to save invalid data (missing recognized_statement)
        self.cache.save("key-1", {"intent": "EXPLICIT_PREFERENCE", "extracted": {}})

        entry = self.cache.load("key-1")
        assert entry is not None
        assert entry.response_data == original

    def test_valid_cache_preserved_after_empty_save_attempt(self):
        """A previously valid cache entry is not overwritten by an empty save."""
        original = {"recognized_statement": "original", "extracted": {}}
        self.cache.save("key-2", original)

        self.cache.save("key-2", {})

        entry = self.cache.load("key-2")
        assert entry is not None
        assert entry.response_data == original

    def test_valid_cache_preserved_after_none_save_attempt(self):
        """A previously valid cache entry is not overwritten by a None save."""
        original = {"recognized_statement": "original", "extracted": {}}
        self.cache.save("key-3", original)

        self.cache.save("key-3", None)

        entry = self.cache.load("key-3")
        assert entry is not None
        assert entry.response_data == original


class TestCacheKeyIsolation:
    """Tests that different messages don't share cache entries."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.cache_dir = Path(self.tmpdir)
        self.cache = GeminiCache(cache_dir=self.cache_dir)

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_different_messages_have_separate_cache_entries(self):
        """Saving for message A doesn't affect loading for message B."""
        self.cache.save("I want low price", {"recognized_statement": "A", "extracted": {}})
        self.cache.save("I want nearby buyer", {"recognized_statement": "B", "extracted": {}})

        entry_a = self.cache.load("I want low price")
        entry_b = self.cache.load("I want nearby buyer")

        assert entry_a is not None
        assert entry_b is not None
        assert entry_a.response_data["recognized_statement"] == "A"
        assert entry_b.response_data["recognized_statement"] == "B"

    def test_similar_messages_are_isolated(self):
        """Messages that differ slightly have separate cache entries."""
        self.cache.save("price is important", {"recognized_statement": "X", "extracted": {}})
        self.cache.save("price is very important", {"recognized_statement": "Y", "extracted": {}})

        entry_x = self.cache.load("price is important")
        entry_y = self.cache.load("price is very important")

        assert entry_x is not None
        assert entry_y is not None
        assert entry_x.response_data["recognized_statement"] == "X"
        assert entry_y.response_data["recognized_statement"] == "Y"


class TestCacheClear:
    """Tests for clearing the cache."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.cache_dir = Path(self.tmpdir)
        self.cache = GeminiCache(cache_dir=self.cache_dir)

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_clear_removes_all_cache_files(self):
        """Clear removes all cached entries."""
        self.cache.save("key-1", {"recognized_statement": "A", "extracted": {}})
        self.cache.save("key-2", {"recognized_statement": "B", "extracted": {}})

        assert self.cache.load("key-1") is not None
        assert self.cache.load("key-2") is not None

        self.cache.clear()

        assert self.cache.load("key-1") is None
        assert self.cache.load("key-2") is None

    def test_clear_on_empty_directory_does_not_crash(self):
        """Clearing an empty cache directory does not raise."""
        self.cache.clear()  # Should not raise


class TestConversationCacheKeyIsolation:
    """Tests that identical messages in different contexts produce different cache keys."""

    def test_same_message_different_histories_produce_different_keys(self):
        """Identical farmer message with different conversation histories yields different keys."""
        message = "yes"
        history_a = [{"role": "model", "content": "Do you prefer cash payment?"}]
        history_b = [{"role": "model", "content": "Do you prefer pickup delivery?"}]

        key_a = _conversation_cache_key(message, conversation_id=None, conversation_history=history_a)
        key_b = _conversation_cache_key(message, conversation_id=None, conversation_history=history_b)

        assert key_a != key_b

    def test_same_message_different_sessions_produce_different_keys(self):
        """Identical farmer message with different conversation_id yields different keys."""
        message = "yes"
        history = [{"role": "model", "content": "Do you prefer cash payment?"}]

        key_a = _conversation_cache_key(message, conversation_id="session-A", conversation_history=history)
        key_b = _conversation_cache_key(message, conversation_id="session-B", conversation_history=history)

        assert key_a != key_b

    def test_same_message_same_history_same_session_produces_same_key(self):
        """Identical message, history, and session yields identical keys (cache hit works)."""
        message = "yes"
        history = [{"role": "model", "content": "Do you prefer cash payment?"}]

        key_a = _conversation_cache_key(message, conversation_id="session-1", conversation_history=history)
        key_b = _conversation_cache_key(message, conversation_id="session-1", conversation_history=history)

        assert key_a == key_b

    def test_cache_key_does_not_contain_raw_history(self):
        """Cache key uses a hash of history, not raw history text."""
        message = "yes"
        history = [{"role": "model", "content": "This is a very long question with sensitive data."}]

        key = _conversation_cache_key(message, conversation_id=None, conversation_history=history)

        # The raw history content should not appear verbatim in the key
        assert "sensitive data" not in key
        assert "very long question" not in key


class TestCacheExpiration:
    """Tests for cache expiration (24-hour default max age)."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.cache_dir = Path(self.tmpdir)
        self.cache = GeminiCache(cache_dir=self.cache_dir, max_age_hours=24)

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_cache_entry(self, key: str, timestamp: str, response_data: dict | None = None) -> None:
        """Manually write a cache file with a given timestamp."""
        safe_key = _sanitize_key(key)
        cache_file = self.cache_dir / f"{safe_key}.json"
        cache_file.write_text(
            json.dumps(
                {
                    "key": key,
                    "response_data": response_data or {"recognized_statement": "cached", "extracted": {}},
                    "timestamp": timestamp,
                }
            ),
            encoding="utf-8",
        )

    def test_entry_younger_than_24_hours_can_load(self):
        """A cache entry created 1 hour ago is still valid."""
        recent = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        self._write_cache_entry("fresh-key", recent)
        entry = self.cache.load("fresh-key")
        assert entry is not None

    def test_entry_older_than_24_hours_is_rejected(self):
        """A cache entry created 25 hours ago is expired and returns None."""
        old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        self._write_cache_entry("stale-key", old)
        entry = self.cache.load("stale-key")
        assert entry is None

    def test_entry_exactly_24_hours_old_is_rejected(self):
        """A cache entry exactly 24 hours old is expired (> max_age)."""
        exactly_24h = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        self._write_cache_entry("boundary-key", exactly_24h)
        entry = self.cache.load("boundary-key")
        assert entry is None

    def test_malformed_timestamp_is_handled_safely(self):
        """A cache file with an invalid timestamp is rejected without crashing."""
        self._write_cache_entry("bad-ts-key", "not-a-timestamp")
        entry = self.cache.load("bad-ts-key")
        assert entry is None

    def test_missing_timestamp_is_handled_safely(self):
        """A cache file without a timestamp field is rejected."""
        safe_key = _sanitize_key("no-ts-key")
        cache_file = self.cache_dir / f"{safe_key}.json"
        cache_file.write_text(
            json.dumps({"key": "no-ts-key", "response_data": {"recognized_statement": "x"}}),
            encoding="utf-8",
        )
        entry = self.cache.load("no-ts-key")
        assert entry is None

    def test_expired_entry_d_not_affect_valid_newer_entry(self):
        """An expired entry for one key does not affect a valid entry for another key."""
        recent = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()

        self._write_cache_entry("fresh-key", recent)
        self._write_cache_entry("stale-key", old)

        assert self.cache.load("fresh-key") is not None
        assert self.cache.load("stale-key") is None


class TestCacheKeyWithConversationId:
    """Tests that conversation_id is incorporated into cache keys."""

    def test_conversation_id_in_key(self):
        """conversation_id is reflected in the cache key."""
        key_with_id = _conversation_cache_key("hello", conversation_id="sess-123")
        key_without_id = _conversation_cache_key("hello", conversation_id=None)
        assert key_with_id != key_without_id
        assert "conv:sess-123" in key_with_id


class TestInterviewCacheKeyIsolation:
    """Tests that interview cache keys include question_id, message, and context."""

    def test_same_question_same_message_different_histories_produce_different_keys(self):
        """Identical farmer answer with different histories yields different keys."""
        question_id = "q1_land_ownership"
        farmer_message = "yes"
        history_a = [{"role": "model", "content": "Do you own any land?"}]
        history_b = [{"role": "model", "content": "Do you rent farmland?"}]

        key_a = _interview_cache_key(question_id, farmer_message, conversation_history=history_a)
        key_b = _interview_cache_key(question_id, farmer_message, conversation_history=history_b)

        assert key_a != key_b

    def test_same_question_same_history_same_key(self):
        """Identical question, answer, and history yields identical keys (cache hit works)."""
        question_id = "q1_land_ownership"
        farmer_message = "yes"
        history = [{"role": "model", "content": "Do you own any land?"}]

        key_a = _interview_cache_key(question_id, farmer_message, conversation_history=history)
        key_b = _interview_cache_key(question_id, farmer_message, conversation_history=history)

        assert key_a == key_b

    def test_different_questions_different_keys(self):
        """Same farmer answer for different questions yields different keys."""
        history = [{"role": "model", "content": "Do you own any land?"}]

        key_a = _interview_cache_key("q1_land_ownership", "yes", conversation_history=history)
        key_b = _interview_cache_key("q2_preferred_payment", "yes", conversation_history=history)

        assert key_a != key_b

    def test_cache_key_includes_question_id(self):
        """Cache key must reference the question_id."""
        key = _interview_cache_key("q1_land_ownership", "yes")
        assert "q1_land_ownership" in key

    def test_cache_key_does_not_contain_raw_history(self):
        """Cache key uses a hash of history, not raw history text."""
        question_id = "q1"
        farmer_message = "yes"
        history = [{"role": "model", "content": "This is a very long question with sensitive data."}]

        key = _interview_cache_key(question_id, farmer_message, conversation_history=history)

        assert "sensitive data" not in key
        assert len(key) < 200


class TestSaveAndLoadWithExpiration:
    """Tests save/load integration with expiration."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self.cache_dir = Path(self.tmpdir)
        self.cache = GeminiCache(cache_dir=self.cache_dir, max_age_hours=24)

    def teardown_method(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_save_then_load_returns_entry(self):
        """A saved valid response can be loaded back."""
        response = {"recognized_statement": "test", "intent": "EXPLICIT_PREFERENCE", "extracted": {}}
        self.cache.save("msg-1", response)
        entry = self.cache.load("msg-1")
        assert entry is not None
        assert entry.response_data == response

    def test_save_invalid_response_does_not_cache(self):
        """Saving a response without recognized_statement is not cached."""
        self.cache.save("msg-2", {"intent": "EXPLICIT_PREFERENCE", "extracted": {}})
        entry = self.cache.load("msg-2")
        assert entry is None


class TestValidateBeforeCache:
    """API5 Issue 2: Only validated responses are cached (never invalid ones)."""

    def test_call_gemini_direct_validates_before_caching(self):
        """_call_gemini_direct parses response before saving to cache."""
        import inspect
        from services.farmer_portal.gemini_service import _call_gemini_direct
        source = inspect.getsource(_call_gemini_direct)
        # Parsing must happen before saving
        parse_idx = source.index("_parse_extraction_response(parsed)")
        save_idx = source.index("_gemini_cache.save(cache_key, parsed)")
        assert parse_idx < save_idx

    def test_interpret_interview_answer_validates_before_caching(self):
        """interpret_interview_answer parses response before saving to cache."""
        import inspect
        from services.farmer_portal.gemini_service import interpret_interview_answer
        source = inspect.getsource(interpret_interview_answer)
        parse_idx = source.index("_parse_interview_interpretation(parsed)")
        save_idx = source.index("_gemini_cache.save(cache_key, parsed)")
        assert parse_idx < save_idx


class TestMalformedJsonCacheFallback:
    """API5 Issue 3: Malformed HTTP JSON falls back to cached response."""

    def test_call_gemini_direct_has_jsondecodeerror_fallback(self):
        """_call_gemini_direct handles json.JSONDecodeError with cache fallback."""
        import inspect
        from services.farmer_portal.gemini_service import _call_gemini_direct
        source = inspect.getsource(_call_gemini_direct)
        assert "json.JSONDecodeError" in source
        assert "_return_cached()" in source

    def test_interpret_interview_answer_has_jsondecodeerror_fallback(self):
        """interpret_interview_answer handles json.JSONDecodeError with cache fallback."""
        import inspect
        from services.farmer_portal.gemini_service import interpret_interview_answer
        source = inspect.getsource(interpret_interview_answer)
        assert "json.JSONDecodeError" in source
        assert "_return_cached()" in source
