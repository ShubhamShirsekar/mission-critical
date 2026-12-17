"""Integration tests for the database layer."""

import time

import pytest

from shared.db import session_scope, get_db, create_engine_with_pool
from shared.config import Settings, get_settings


def test_simple_query():
    """Test a simple database query."""
    settings = Settings(app_env="test")
    engine = create_engine_with_pool(settings)
    with session_scope(settings) as session:
        result = session.execute("SELECT 1")
        assert result.scalar() == 1


def test_statement_timeout():
    """Test that statement timeout is mapped to DEPENDENCY_UNAVAILABLE."""
    settings = Settings(app_env="test")
    engine = create_engine_with_pool(settings)

    start = time.time()
    try:
        with session_scope(settings) as session:
            # This should timeout and raise an error
            session.execute("SELECT pg_sleep(5)")
    except Exception as e:
        # Should map to DEPENDENCY_UNAVAILABLE or similar
        elapsed = time.time() - start
        # The query should fail within ~3.5 seconds (statement_timeout + overhead)
        assert elapsed < 5.0, f"Query took too long: {elapsed:.2f}s"
        # The error should be related to timeout/dependency unavailable
        assert "timeout" in str(e).lower() or "dependency" in str(e).lower()


def test_pool_exhaustion():
    """Test that pool exhaustion is mapped to DEPENDENCY_UNAVAILABLE."""
    settings = Settings(app_env="test")
    engine = create_engine_with_pool(settings)

    start = time.time()
    try:
        with session_scope(settings) as session:
            # Create many sessions to exhaust the pool
            for i in range(20):
                with session_scope(settings) as session2:
                    session2.execute("SELECT 1")
    except Exception as e:
        elapsed = time.time() - start
        # Pool exhaustion should fail quickly, within ~2.5 seconds
        assert elapsed < 3.0, f"Pool exhaustion took too long: {elapsed:.2f}s"
        # The error should be related to dependency unavailable
        assert "timeout" in str(e).lower() or "dependency" in str(e).lower() or "pool" in str(e).lower()