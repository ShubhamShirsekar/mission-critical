import os
import sys

# Add the project root to the path so shared/ can be imported
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

"""Unit tests for shared auth module."""

import pytest

from shared.auth import (
    create_access_token,
    verify_token,
    get_current_user,
    require_roles,
    Principal,
    check_permission,
    has_any_role,
    Role,
    PERMISSION_MATRIX,
)


class TestCreateAccessToken:
    """Test JWT token creation."""

    @pytest.mark.unit
    def test_create_token(self):
        """Token should be creatable and verifiable."""
        token = create_access_token("testuser")
        payload = verify_token(token)
        assert payload["sub"] == "testuser"


class TestVerifyToken:
    """Test JWT token verification."""

    @pytest.mark.unit
    def test_valid_token(self):
        """Valid token should be verifiable."""
        token = create_access_token("testuser")
        payload = verify_token(token)
        assert payload["sub"] == "testuser"

    @pytest.mark.unit
    def test_expired_token(self):
        """Expired token should raise error."""
        import time
        # Create a token with past expiration
        from datetime import datetime, timedelta, timezone
        expire = datetime.now(timezone.utc) - timedelta(hours=1)
        payload = {"sub": "testuser", "exp": expire, "iat": datetime.now(timezone.utc)}
        import jwt
        token = jwt.encode(payload, "test-secret", algorithm="HS256")
        try:
            verify_token(token)
            assert False, "Should have raised HTTPException"
        except Exception as e:
            assert "expired" in str(e).lower() or "UNAUTHENTICATED" in str(e)


class TestGetCurrentUser:
    """Test getting current user from token."""

    @pytest.mark.unit
    def test_get_user_with_token(self):
        """User should be retrievable with valid token."""
        token = create_access_token("testuser")
        user = get_current_user({"credentials": type("obj", (object,), {"credentials": token})()})
        assert user["id"] == "testuser"

    @pytest.mark.unit
    def test_get_user_missing_token(self):
        """Missing token should raise error."""
        try:
            get_current_user({})
            assert False, "Should have raised HTTPException"
        except Exception as e:
            assert "UNAUTHENTICATED" in str(e)


class TestRequireRoles:
    """Test role requirements."""

    @pytest.mark.unit
    def test_require_receptionist(self):
        """require_roles(receptionist) should allow receptionist."""
        deps = require_roles("receptionist")
        user = {"role": "receptionist"}
        result = deps(user)
        assert result is not None

    @pytest.mark.unit
    def test_require_rejection_wrong_role(self):
        """require_roles(receptionist) should reject nurse."""
        deps = require_roles("receptionist")
        user = {"role": "nurse"}
        result = deps(user)
        assert result is None


class TestPermissionMatrix:
    """Test permission matrix from §5.1."""

    @pytest.mark.unit
    def test_receptionist_permissions(self):
        """Receptionist should have correct permissions."""
        assert check_permission("receptionist", "list_clinicians_slots_patients") is True
        assert check_permission("receptionist", "read_patient_record") is False
        assert check_permission("receptionist", "submit_prescription") is False

    @pytest.mark.unit
    def test_nurse_permissions(self):
        """Nurse should have correct permissions."""
        assert check_permission("nurse", "read_patient_record") is True
        assert check_permission("nurse", "submit_prescription") is False
        assert check_permission("nurse", "view_prescription_status") is True

    @pytest.mark.unit
    def test_physician_permissions(self):
        """Physician should have correct permissions."""
        assert check_permission("physician", "submit_prescription") is True
        assert check_permission("physician", "read_patient_record") is True

    @pytest.mark.unit
    def test_ops_admin_permissions(self):
        """Ops-admin should have correct permissions."""
        assert check_permission("ops_admin", "ops_endpoints") is True
        assert check_permission("ops_admin", "read_patient_record") is False


class TestRoleConstants:
    """Test role constants."""

    @pytest.mark.unit
    def test_role_constants(self):
        """Role constants should have correct values."""
        assert Role.RECEPTIONIST == "receptionist"
        assert Role.NURSE == "nurse"
        assert Role.PHYSICIAN == "physician"
        assert Role.OPS_ADMIN == "ops_admin"


class RoleHasAny:
    """Test has_any_role function."""

    @pytest.mark.unit
    def test_has_any_role(self):
        """has_any_role should work correctly."""
        assert has_any_role("receptionist", ["nurse", "physician"]) is False
        assert has_any_role("receptionist", ["receptionist", "admin"]) is True