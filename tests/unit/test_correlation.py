"""Unit tests for correlation ID utilities."""

import pytest


@pytest.mark.unit
class TestGenerateCorrelationID:
    """Test correlation ID generation."""

    def test_generated_id_is_valid(self):
        """A generated correlation ID should match the §5.4 pattern."""
        from shared.correlation import generate_correlation_id, is_valid_correlation_id

        cid = generate_correlation_id()
        assert is_valid_correlation_id(cid)

    def test_id_length(self):
        """Generated correlation ID should be 32 hex characters (8-64 range)."""
        from shared.correlation import generate_correlation_id

        cid = generate_correlation_id()
        assert 8 <= len(cid) <= 64


@pytest.mark.unit
class TestIsValidCorrelationID:
    """Test correlation ID validation."""

    def test_valid_ids(self):
        """Valid correlation IDs should pass validation."""
        from shared.correlation import is_valid_correlation_id

        assert is_valid_correlation_id("abc123xyz")
        assert is_valid_correlation_id("a" * 8)  # minimum length
        assert is_valid_correlation_id("a" * 64)  # maximum length
        assert is_valid_correlation_id("valid-id_123")
        assert is_valid_correlation_id("VALID_ID")

    def test_invalid_ids(self):
        """Invalid correlation IDs should fail validation."""
        from shared.correlation import is_valid_correlation_id

        assert not is_valid_correlation_id("")  # empty
        assert not is_valid_correlation_id("a" * 7)  # too short
        assert not is_valid_correlation_id("a" * 65)  # too long
        assert not is_valid_correlation_id("has spaces")
        assert not is_valid_correlation_id("special!@#")


@pytest.mark.unit
class TestTraceparent:
    """Test traceparent parsing."""

    def test_valid_traceparent(self):
        """Valid traceparent should be parseable."""
        from shared.correlation import is_valid_traceparent, extract_trace_id, extract_span_id

        tp = "0-1234567890abcdef1234567890abcdef-1234567890abcdef-01"
        assert is_valid_traceparent(tp)
        assert extract_trace_id(tp) == "1234567890abcdef1234567890abcdef"
        assert extract_span_id(tp) == "1234567890abcdef"

    def test_invalid_traceparent(self):
        """Invalid traceparent should fail validation."""
        from shared.correlation import is_valid_traceparent, extract_trace_id

        assert not is_valid_traceparent("invalid")
        assert not is_valid_traceparent("0-1234567890abcdef")  # too short
        assert extract_trace_id("invalid") is None


@pytest.mark.unit
class TestGenerateAndValidate:
    """Test the full generate-and-validate cycle."""

    def test_generate_then_validate(self):
        """Generated ID should validate successfully."""
        from shared.correlation import generate_correlation_id, is_valid_correlation_id

        cid = generate_correlation_id()
        assert is_valid_correlation_id(cid)


@pytest.mark.unit
def test_correlation_id_pattern():
    """Test the correlation ID regex pattern directly."""
    import re

    pattern = r"^[A-Za-z0-9_-]{8,64}$"
    assert re.match(pattern, "valid-id_123")
    assert re.match(pattern, "a" * 8)
    assert re.match(pattern, "a" * 64)
    assert not re.match(pattern, "")
    assert not re.match(pattern, "a" * 7)
    assert not re.match(pattern, "a" * 65)