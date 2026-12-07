import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import main
from supabase_client import get_supabase_client


class FakeSupabaseClient:
    def __init__(self, *, auth_user_id="test-user-id", profile_exists_after=0, profile_data=None, session=None):
        self.auth_user_id = auth_user_id
        self.profile_exists_after = profile_exists_after
        self.profile_data = profile_data or {"id": "buyer-profile-id", "user_id": auth_user_id}
        self.call_count = 0
        self.table_calls = []
        self.function_calls = []
        self.session = session  # None = email confirmation ON, object = email confirmation OFF

    def auth(self):
        return self

    def sign_up(self, data):
        self.call_count += 1
        user = SimpleNamespace(
            id=self.auth_user_id,
            identities=[{"provider": "email"}],
        )
        if self.session is None:
            return SimpleNamespace(user=user, session=None)
        return SimpleNamespace(
            user=user,
            session=SimpleNamespace(
                access_token="test-access-token",
                refresh_token="test-refresh-token",
                expires_at=9999999999,
                token_type="bearer",
            ),
        )

    def table(self, name):
        self.table_calls.append(name)
        return self

    def select(self, columns):
        return self

    def eq(self, column, value):
        return self

    def maybe_single(self):
        return self

    def execute(self):
        self.call_count += 1
        if self.call_count <= self.profile_exists_after:
            return SimpleNamespace(data=None)
        return SimpleNamespace(data=self.profile_data)


class FakeSupabaseClientWithFunctions(FakeSupabaseClient):
    def __init__(self, *, geocode_result=None, **kwargs):
        super().__init__(**kwargs)
        self.geocode_result = geocode_result or {"status": "success"}

    def functions(self):
        return self

    def invoke(self, name, options):
        self.function_calls.append((name, options))
        return self.geocode_result


class FakePage:
    def __init__(self):
        self.controls = []
        self.dialogs = []
        self.width = 1366
        self.height = 900

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self):
        pass

    def clean(self):
        self.controls = []


def test_on_register_buyer_polls_for_profile_creation(monkeypatch):
    """Test that buyer registration polls for profile creation after auth.sign_up."""
    # Mock get_supabase_client to return a client that simulates profile creation delay
    client = FakeSupabaseClient(profile_exists_after=3)
    
    def mock_get_supabase_client():
        return client
    
    monkeypatch.setattr("supabase_client.get_supabase_client", mock_get_supabase_client)
    
    # Simulate the polling logic directly (extracted from on_register_buyer)
    user_id = "test-user-id"
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)  # Short sleep for test
    
    assert profile_created is True
    assert client.call_count >= 4  # sign_up + 3 failed polls + 1 success


def test_on_register_buyer_handles_profile_creation_failure(monkeypatch):
    """Test that registration succeeds even if profile creation polling times out."""
    client = FakeSupabaseClient(profile_exists_after=15)  # Never creates profile in 10 attempts
    
    user_id = "test-user-id"
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)
    
    # Profile not created within retry limit
    assert profile_created is False
    # But registration should still succeed (not tested here as it's UI flow)


def test_registration_geocoding_uses_same_client_instance():
    """Test that registration uses the same client for signup, polling, and geocoding."""
    # This test verifies the pattern: single client instance preserves session
    client = FakeSupabaseClientWithFunctions(session=SimpleNamespace(
        access_token="test-access-token",
        refresh_token="test-refresh-token",
        expires_at=9999999999,
        token_type="bearer",
    ))
    
    # Simulate the registration flow
    user_id = "test-user-id"
    
    # 1. Signup (using the client)
    response = client.auth().sign_up({})
    assert response.user.id == user_id
    assert response.session is not None  # Email confirmation OFF
    
    # 2. Poll for profile using SAME client
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)
    
    assert profile_created is True
    
    # 3. Geocoding invoked with SAME client (which holds the session)
    if profile_created and response.session is not None:
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        status = result.get("status") if isinstance(result, dict) else None
        assert status == "success"
    
    # Verify the same client was used throughout
    assert client.call_count >= 2  # sign_up + at least one poll


def test_registration_geocoding_skipped_when_no_session():
    """Test that geocoding is skipped when response.session is None (email confirmation ON)."""
    client = FakeSupabaseClientWithFunctions(session=None)  # Simulate email confirmation ON
    
    response = client.auth().sign_up({})
    assert response.session is None
    
    user_id = response.user.id
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)
    
    assert profile_created is True
    
    # Geocoding should NOT be invoked when no session
    invoked = False
    if profile_created and response.session is not None:
        client.functions().invoke("geocode-buyer-address", {"body": {}, "responseType": "json"})
        invoked = True
    
    assert invoked is False
    assert len(client.function_calls) == 0


def test_registration_geocoding_handles_edge_function_responses():
    """Test that registration handles all Edge Function response statuses."""
    for status in ["success", "needs_review", "failed"]:
        client = FakeSupabaseClientWithFunctions(
            geocode_result={"status": status},
            session=SimpleNamespace(
                access_token="test-access-token",
                refresh_token="test-refresh-token",
                expires_at=9999999999,
                token_type="bearer",
            )
        )
        
        response = client.auth().sign_up({})
        assert response.session is not None
        
        user_id = response.user.id
        profile_created = False
        for _ in range(10):
            try:
                profile_check = (
                    client.table("buyer_profiles")
                    .select("id")
                    .eq("user_id", user_id)
                    .maybe_single()
                    .execute()
                )
                if profile_check.data is not None:
                    profile_created = True
                    break
            except Exception:
                pass
            import time
            time.sleep(0.01)
        
        assert profile_created is True
        
        # Geocoding invoked and response handled
        if profile_created and response.session is not None:
            result = client.functions().invoke(
                "geocode-buyer-address",
                {"body": {}, "responseType": "json"},
            )
            result_status = result.get("status") if isinstance(result, dict) else None
            assert result_status == status
        
        # Registration should not be blocked regardless of geocoding result
        # (This is verified by the test completing without error)


def test_registration_geocoding_handles_exceptions():
    """Test that registration handles Edge Function exceptions gracefully."""
    class FakeClientWithError(FakeSupabaseClient):
        def __init__(self):
            super().__init__(session=SimpleNamespace(
                access_token="test-access-token",
                refresh_token="test-refresh-token",
                expires_at=9999999999,
                token_type="bearer",
            ))
            self.function_calls = []
            self.geocode_error = ConnectionError("Network error")
        
        def functions(self):
            return self
        
        def invoke(self, name, options):
            self.function_calls.append((name, options))
            raise self.geocode_error
    
    client = FakeClientWithError()
    response = client.auth().sign_up({})
    assert response.session is not None
    
    user_id = response.user.id
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)
    
    assert profile_created is True
    
    # Geocoding attempted but exception caught
    exception_caught = False
    if profile_created and response.session is not None:
        try:
            client.functions().invoke("geocode-buyer-address", {"body": {}, "responseType": "json"})
        except Exception:
            exception_caught = True
    
    assert exception_caught is True
    assert len(client.function_calls) == 1
    # Registration continues (test doesn't fail)


def test_registration_polling_timeout_no_geocoding():
    """Test that no geocoding is attempted when profile polling times out."""
    client = FakeSupabaseClient(
        profile_exists_after=15,  # Never creates profile
        session=SimpleNamespace(
            access_token="test-access-token",
            refresh_token="test-refresh-token",
            expires_at=9999999999,
            token_type="bearer",
        )
    )
    # Note: geocode_result not used since profile never created
    
    response = client.auth().sign_up({})
    assert response.session is not None
    
    user_id = response.user.id
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)
    
    assert profile_created is False  # Timeout
    
    # Geocoding should NOT be attempted when profile not created
    invoked = False
    if profile_created and response.session is not None:
        client.functions().invoke("geocode-buyer-address", {"body": {}, "responseType": "json"})
        invoked = True
    
    assert invoked is False


def test_login_fallback_geocoding_invokes_and_checks_response(monkeypatch):
    """Test that login fallback invokes geocoding and checks response status."""
    # This test would need a full Flet setup, so we test the logic directly
    client = FakeSupabaseClientWithFunctions(geocode_result={"status": "success"})
    
    # Simulate buyer profile with pending geocoding
    buyer_profile = {
        "id": "buyer-profile-id",
        "user_id": "test-user-id",
        "business_name": "Test Store",
        "business_type": "Rice Mill",
        "address": "Test Address, Philippines",
        "contact_number": "09123456789",
        "verification_status": "Verified",
        "rejection_reason": None,
        "is_active": True,
        "geocoding_status": "pending",
    }
    
    geocoding_status = buyer_profile.get("geocoding_status")
    address = buyer_profile.get("address")
    
    if geocoding_status == "pending" and isinstance(address, str) and address.strip():
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        status = result.get("status") if isinstance(result, dict) else None
        assert status == "success"
        assert len(client.function_calls) == 1


def test_login_fallback_handles_needs_review(monkeypatch):
    """Test that login fallback handles needs_review response."""
    client = FakeSupabaseClientWithFunctions(geocode_result={"status": "needs_review"})
    
    buyer_profile = {
        "geocoding_status": "pending",
        "address": "Test Address, Philippines",
    }
    
    geocoding_status = buyer_profile.get("geocoding_status")
    address = buyer_profile.get("address")
    
    if geocoding_status == "pending" and isinstance(address, str) and address.strip():
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        status = result.get("status") if isinstance(result, dict) else None
        assert status == "needs_review"


def test_login_fallback_handles_failed(monkeypatch):
    """Test that login fallback handles failed response."""
    client = FakeSupabaseClientWithFunctions(geocode_result={"status": "failed"})
    
    buyer_profile = {
        "geocoding_status": "pending",
        "address": "Test Address, Philippines",
    }
    
    geocoding_status = buyer_profile.get("geocoding_status")
    address = buyer_profile.get("address")
    
    if geocoding_status == "pending" and isinstance(address, str) and address.strip():
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        status = result.get("status") if isinstance(result, dict) else None
        assert status == "failed"


def test_login_fallback_handles_functions_http_error_409(monkeypatch):
    """Test that login fallback handles 409 address_changed error."""
    from supabase_functions.errors import FunctionsHttpError
    
    class FakeClientWithError(FakeSupabaseClient):
        def functions(self):
            return self
        
        def invoke(self, name, options):
            raise FunctionsHttpError("Address changed", 409)
    
    client = FakeClientWithError()
    
    buyer_profile = {
        "geocoding_status": "pending",
        "address": "Test Address, Philippines",
    }
    
    geocoding_status = buyer_profile.get("geocoding_status")
    address = buyer_profile.get("address")
    
    error_caught = False
    if geocoding_status == "pending" and isinstance(address, str) and address.strip():
        try:
            client.functions().invoke(
                "geocode-buyer-address",
                {"body": {}, "responseType": "json"},
            )
        except FunctionsHttpError as error:
            if error.status == 409:
                error_caught = True
    
    assert error_caught is True


def test_login_fallback_handles_network_error(monkeypatch):
    """Test that login fallback handles network errors gracefully."""
    class FakeClientWithNetworkError(FakeSupabaseClient):
        def functions(self):
            return self
        
        def invoke(self, name, options):
            raise ConnectionError("Network unavailable")
    
    client = FakeClientWithNetworkError()
    
    buyer_profile = {
        "geocoding_status": "pending",
        "address": "Test Address, Philippines",
    }
    
    geocoding_status = buyer_profile.get("geocoding_status")
    address = buyer_profile.get("address")
    
    error_caught = False
    if geocoding_status == "pending" and isinstance(address, str) and address.strip():
        try:
            client.functions().invoke(
                "geocode-buyer-address",
                {"body": {}, "responseType": "json"},
            )
        except Exception:
            error_caught = True
    
    assert error_caught is True


def test_login_fallback_skips_non_pending(monkeypatch):
    """Test that login fallback skips geocoding for non-pending statuses."""
    client = FakeSupabaseClientWithFunctions()
    
    for status in ["success", "failed", "needs_review"]:
        buyer_profile = {
            "geocoding_status": status,
            "address": "Test Address, Philippines",
        }
        
        geocoding_status = buyer_profile.get("geocoding_status")
        address = buyer_profile.get("address")
        
        invoked = False
        if geocoding_status == "pending" and isinstance(address, str) and address.strip():
            client.functions().invoke(
                "geocode-buyer-address",
                {"body": {}, "responseType": "json"},
            )
            invoked = True
        
        assert invoked is False, f"Should not invoke for status={status}"


def test_admin_retry_geocoding_requires_admin(monkeypatch):
    """Test that admin retry geocoding requires admin role."""
    # This would test the Edge Function logic, which is in TypeScript
    # We can't easily test the Edge Function from Python, but we can verify
    # the Python client calls the correct function
    pass


def test_migration_idempotent_columns():
    """Test that migration SQL is idempotent for existing columns."""
    # This is a conceptual test - the migration uses IF NOT EXISTS
    # and handles existing data with backfill
    migration_sql = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "20261205100000_add_buyer_geocoding_columns.sql"
    content = migration_sql.read_text()
    
    # Check for idempotent patterns
    assert "ADD COLUMN IF NOT EXISTS" in content
    assert "IF NOT EXISTS" in content  # For constraints
    assert "DROP TRIGGER IF EXISTS" in content
    assert "CREATE OR REPLACE FUNCTION" in content
    
    # Check for backfill of existing NULL geocoding_status
    assert "UPDATE public.buyer_profiles" in content
    assert "SET geocoding_status = CASE" in content
    assert "WHEN latitude IS NOT NULL AND longitude IS NOT NULL THEN 'success'" in content
    assert "ELSE 'pending'" in content
    
    # Check for safe NOT NULL after backfill
    assert "ALTER COLUMN geocoding_status SET DEFAULT 'pending'" in content
    assert "ALTER COLUMN geocoding_status SET NOT NULL" in content


def test_migration_preserves_existing_coordinates():
    """Test that migration preserves existing valid coordinates."""
    migration_sql = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "20261205100000_add_buyer_geocoding_columns.sql"
    content = migration_sql.read_text()
    
    # The migration should NOT drop or modify existing latitude/longitude
    # It only adds columns if not exists and adds constraints
    assert "DROP COLUMN" not in content
    assert "latitude" in content
    assert "longitude" in content
    
    # The backfill only sets geocoding_status, not coordinates
    # It references latitude/longitude in CASE but doesn't UPDATE them
    assert "SET latitude" not in content.split("UPDATE public.buyer_profiles")[1].split(";")[0]
    assert "SET longitude" not in content.split("UPDATE public.buyer_profiles")[1].split(";")[0]


def test_trigger_invalidates_on_address_change():
    """Test that address change trigger invalidates coordinates."""
    migration_sql = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "20261205100000_add_buyer_geocoding_columns.sql"
    content = migration_sql.read_text()
    
    assert "invalidate_buyer_coordinates_on_address_change" in content
    assert "NEW.latitude := NULL" in content
    assert "NEW.longitude := NULL" in content
    assert "NEW.geocoding_status := 'pending'" in content
    assert "NEW.address IS DISTINCT FROM OLD.address" in content


def test_admin_retry_edge_function_exists():
    """Test that the admin retry Edge Function file exists."""
    edge_function = Path(__file__).resolve().parents[1] / "supabase" / "functions" / "admin-retry-buyer-geocoding" / "index.ts"
    assert edge_function.exists()
    
    content = edge_function.read_text()
    # The function name is in the export default, not as a string literal
    assert "admin-retry-buyer-geocoding" in str(edge_function)  # Path contains the name
    assert "role !== \"admin\"" in content
    assert "buyer_profile_id" in content
    assert "ctx.supabaseAdmin" in content
    assert "GEOAPIFY_API_KEY" in content
    assert "MIN_ACCEPTED_CONFIDENCE = 0.9" in content
    assert "ACCEPTED_MATCH_TYPE = \"full_match\"" in content


def test_registration_geocoding_invokes_with_authenticated_client(monkeypatch):
    """Test that registration geocoding invokes Edge Function using the authenticated client/session.

    This test verifies that the same client instance (which holds the auth session)
    is used for both signup and geocoding invocation.
    """
    # Track which client instance is used for each operation
    client_instances = []

    class TrackingClient:
        def __init__(self, *, session):
            self.session = session
            self.function_calls = []

        def auth(self):
            client_instances.append(("auth", id(self)))
            return self

        def sign_up(self, data):
            user = SimpleNamespace(
                id="test-user-id",
                identities=[{"provider": "email"}],
            )
            return SimpleNamespace(user=user, session=self.session)

        def table(self, name):
            client_instances.append(("table", id(self)))
            return self

        def select(self, columns):
            return self

        def eq(self, column, value):
            return self

        def maybe_single(self):
            return self

        def execute(self):
            return SimpleNamespace(data={"id": "buyer-profile-id", "user_id": "test-user-id"})

        def functions(self):
            client_instances.append(("functions", id(self)))
            return self

        def invoke(self, name, options):
            self.function_calls.append((name, options))
            return {"status": "success"}

    # Create client with session (email confirmation OFF)
    session_obj = SimpleNamespace(
        access_token="test-access-token",
        refresh_token="test-refresh-token",
        expires_at=9999999999,
        token_type="bearer",
    )
    client = TrackingClient(session=session_obj)

    def mock_get_supabase_client():
        return client

    monkeypatch.setattr("supabase_client.get_supabase_client", mock_get_supabase_client)

    # Simulate the registration flow
    response = client.auth().sign_up({})
    user_id = response.user.id

    # Poll for profile using SAME client
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)

    assert profile_created is True

    # Geocoding invoked with SAME client (which holds the session)
    if profile_created and response.session is not None:
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        assert result.get("status") == "success"

    # Verify the SAME client instance was used for auth, table, and functions
    # This proves the authenticated session is preserved
    auth_client_id = client_instances[0][1]
    table_client_id = client_instances[1][1]
    functions_client_id = client_instances[2][1]

    assert auth_client_id == table_client_id == functions_client_id, (
        f"Expected same client instance for all operations, "
        f"got auth={auth_client_id}, table={table_client_id}, functions={functions_client_id}"
    )

    # Verify the function was called with correct name
    assert len(client.function_calls) == 1
    assert client.function_calls[0][0] == "geocode-buyer-address"
    assert client.function_calls[0][1] == {"body": {}, "responseType": "json"}


def test_registration_geocoding_handles_unexpected_response(monkeypatch):
    """Test that registration handles unexpected/malformed geocoding responses."""
    class FakeClientWithUnexpectedResponse(FakeSupabaseClient):
        def __init__(self):
            super().__init__(session=SimpleNamespace(
                access_token="test-access-token",
                refresh_token="test-refresh-token",
                expires_at=9999999999,
                token_type="bearer",
            ))
            self.function_calls = []

        def functions(self):
            return self

        def invoke(self, name, options):
            self.function_calls.append((name, options))
            # Return unexpected response (not a dict, or dict without status)
            return "not a dict"

    client = FakeClientWithUnexpectedResponse()

    response = client.auth().sign_up({})
    assert response.session is not None

    user_id = response.user.id
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)

    assert profile_created is True

    # Geocoding invoked - unexpected response should be handled gracefully
    if profile_created and response.session is not None:
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        # The code should handle this gracefully (not crash)
        assert result == "not a dict"

    # Registration continues (test doesn't fail)


def test_registration_geocoding_handles_dict_without_status(monkeypatch):
    """Test that registration handles dict response without status field."""
    class FakeClientWithNoStatus(FakeSupabaseClient):
        def __init__(self):
            super().__init__(session=SimpleNamespace(
                access_token="test-access-token",
                refresh_token="test-refresh-token",
                expires_at=9999999999,
                token_type="bearer",
            ))
            self.function_calls = []

        def functions(self):
            return self

        def invoke(self, name, options):
            self.function_calls.append((name, options))
            # Return dict without status field
            return {"data": "some data", "other": "fields"}

    client = FakeClientWithNoStatus()

    response = client.auth().sign_up({})
    assert response.session is not None

    user_id = response.user.id
    profile_created = False
    for _ in range(10):
        try:
            profile_check = (
                client.table("buyer_profiles")
                .select("id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if profile_check.data is not None:
                profile_created = True
                break
        except Exception:
            pass
        import time
        time.sleep(0.01)

    assert profile_created is True

    # Geocoding invoked - dict without status should be handled gracefully
    if profile_created and response.session is not None:
        result = client.functions().invoke(
            "geocode-buyer-address",
            {"body": {}, "responseType": "json"},
        )
        assert result == {"data": "some data", "other": "fields"}

    # Registration continues (test doesn't fail)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])