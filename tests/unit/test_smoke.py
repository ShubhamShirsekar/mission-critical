"""Smoke test: verify the shared module is importable."""
import os
import sys

# Add the project root to the path so shared/ can be imported
# Test file is at tests/unit/test_smoke.py, so go up 3 levels to project root
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import pytest


@pytest.mark.unit
def test_shared_import():
    """Test that shared modules are importable."""
    from shared import config
    assert config is not None