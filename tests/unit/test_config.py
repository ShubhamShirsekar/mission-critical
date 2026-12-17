"""Unit tests for shared config module."""

import os
import sys

# Add the project root to the path so shared/ can be imported
# From tests/unit/test_config.py, go up 3 levels to project root
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import pytest

from shared.config import Settings, get_settings


class TestSettings:
    """Test Settings defaults match §8.1 specifications."""

    def test_defaults(self):
        """Test that all defaults match §8.1 specifications."""
        s = Settings()

        # APP_ENV defaults to dev
        assert s.app_env in {"dev", "prod", "release-sim"}

        # Service identity
        assert s.service_name == "mc"
        assert s.app_version == "0.1.0"

        # Log level
        assert s.log_level == "INFO"

        # §8.1 database pool defaults
        assert s.database_pool_size == 5
        assert s.database_max_overflow == 5
        assert s.database_pool_timeout == 2.0
        assert s.database_pool_pre_ping is True
        assert s.database_connect_timeout == 2.0
        assert s.database_statement_timeout == 3000

        # §8.1 records gateway defaults
        assert s.records_connect_timeout == 0.5
        assert s.records_read_timeout == 1.5
        assert s.records_max_retries == 2
        assert s.records_backoff_base == 0.1
        assert s.records_backoff_cap == 0.5
        assert s.records_get_deadline == 3.0


class TestGetSettings:
    """Test the cached get_settings function."""

    def test_returns_settings(self):
        """get_settings() should return a Settings instance."""
        s = get_settings()
        assert isinstance(s, Settings)
        assert s.app_env in {"dev", "prod", "release-sim"}