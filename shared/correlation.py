"""Correlation ID and trace ID utilities."""

import uuid
import re

# Regex for X-Correlation-ID header validation (from §5.4)
CORRELATION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

# Regex for traceparent validation (from OpenTelemetry)
TRACEPARENT_PATTERN = re.compile(r"^0\-[0-9a-fA-F]{32}\-[0-9a-fA-F]{16}\-[0-9a-fA-F]{2}$")


def generate_correlation_id() -> str:
    """Generate a new correlation ID matching §5.4 pattern."""
    return uuid.uuid4().hex


def is_valid_correlation_id(value: str) -> bool:
    """Check if a value matches the X-Correlation-ID pattern from §5.4."""
    return bool(CORRELATION_ID_PATTERN.match(value))


def is_valid_traceparent(value: str) -> bool:
    """Check if a value matches the OpenTelemetry traceparent pattern."""
    return bool(TRACEPARENT_PATTERN.match(value))


def extract_trace_id(traceparent: str) -> str | None:
    """Extract the trace ID from a traceparent header."""
    if not is_valid_traceparent(traceparent):
        return None
    parts = traceparent.split("-")
    return parts[1] if len(parts) == 4 else None


def extract_span_id(traceparent: str) -> str | None:
    """Extract the span ID from a traceparent header."""
    if not is_valid_traceparent(traceparent):
        return None
    parts = traceparent.split("-")
    return parts[2] if len(parts) == 4 else None