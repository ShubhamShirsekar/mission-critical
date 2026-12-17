"""Unit tests for shared logging module."""

import json

import pytest


@pytest.mark.unit
class TestFormatLogRecord:
    """Test log record formatting."""

    def test_basic_format(self):
        """Test basic JSON log record formatting."""
        from shared.logging import format_log_record

        record = format_log_record(
            correlation_id="abc123",
            trace_id="def456",
            span_id="0123",
            level="info",
            service="mc",
            event="test_event",
        )
        parsed = json.loads(record)
        assert parsed["correlation_id"] == "abc123"
        assert parsed["trace_id"] == "def456"
        assert parsed["span_id"] == "0123"
        assert parsed["level"] == "info"
        assert parsed["service"] == "mc"
        assert parsed["event"] == "test_event"

    def test_minimal_format(self):
        """Test minimal JSON log record without optional fields."""
        from shared.logging import format_log_record

        record = format_log_record(level="debug", service="mc")
        parsed = json.loads(record)
        assert parsed["level"] == "debug"
        assert parsed["service"] == "mc"
        assert "correlation_id" not in parsed or parsed["correlation_id"] is None
        assert "trace_id" not in parsed or parsed["trace_id"] is None
        assert "span_id" not in parsed or parsed["span_id"] is None


@pytest.mark.unit
class TestGetLogger:
    """Test logger retrieval."""

    def test_get_logger_returns_structlog(self):
        """get_logger should return a structlog instance."""
        from shared.logging import get_logger

        logger = get_logger("mc")
        assert logger is not None


@pytest.mark.unit
class TestSetupLogging:
    """Test logging setup."""

    def test_setup_logging_no_error(self):
        """setup_logging should not raise an error."""
        from shared.logging import setup_logging

        setup_logging("mc")


@pytest.mark.unit
class TestContextVars:
    """Test that context variables can be used with structlog."""

    def test_json_contains_required_fields(self):
        """Log records should contain the required fields from §9.1."""
        from shared.logging import format_log_record

        # Test with correlation_id (simulating request context)
        record = format_log_record(
            correlation_id="test-123",
            trace_id="test-456",
            span_id="test-789",
            level="info",
            service="mc",
            event="test_request",
        )
        parsed = json.loads(record)

        # §9.1 requires: ts, level, service, event, correlation_id, trace_id, span_id
        required_fields = ["ts", "level", "service", "event", "correlation_id", "trace_id", "span_id"]
        for field in required_fields:
            assert field in parsed, f"Missing required field: {field}"

        # Type checks
        assert isinstance(parsed["ts"], float)
        assert isinstance(parsed["level"], str)
        assert isinstance(parsed["service"], str)
        assert isinstance(parsed["event"], str)
        assert isinstance(parsed["correlation_id"], str)
        assert isinstance(parsed["trace_id"], str)
        assert isinstance(parsed["span_id"], str)