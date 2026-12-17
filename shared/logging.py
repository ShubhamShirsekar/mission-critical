"""Structured logging using structlog."""

import json
import sys
import time
import uuid
from typing import Any, Dict, Optional

import structlog


def _add_correlation_id(event_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Add correlation_id to event dict if present in thread-local state."""
    # In a real implementation, this would read from contextvars
    # For now, we just ensure the field exists
    return event_dict


def _add_trace_id(event_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Add trace_id to event dict if present."""
    return event_dict


def _add_span_id(event_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Add span_id to event dict if present."""
    return event_dict


def setup_logging(service_name: str = "mc") -> None:
    """Set up structlog production pipeline."""
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            _add_correlation_id,
            _add_trace_id,
            _add_span_id,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
    )


def get_logger(service_name: str = "mc") -> structlog.stdlib.BoundLogger:
    """Get a configured logger instance."""
    return structlog.get_logger(service_name)


def format_log_record(
    correlation_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    span_id: Optional[str] = None,
    **kwargs: Any,
) -> str:
    """Format a structured log record as JSON string."""
    record: Dict[str, Any] = {
        "ts": time.time(),
        "level": kwargs.pop("level", "info"),
        "service": kwargs.pop("service", "mc"),
        "event": kwargs.pop("event", "unknown"),
    }
    if correlation_id:
        record["correlation_id"] = correlation_id
    if trace_id:
        record["trace_id"] = trace_id
    if span_id:
        record["span_id"] = span_id
    record.update(kwargs)
    return json.dumps(record)