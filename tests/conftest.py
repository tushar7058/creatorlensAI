import os

import pytest
from creatorlens_core.config import Settings


def pytest_sessionstart(session):
    enabled = os.getenv("RUN_INGESTION") == "1" or os.getenv("RUN_DELIVERY") == "1"
    if enabled and not str(Settings().database_url).endswith("/lens_phase1_test"):
        raise pytest.UsageError(
            "Use the isolated lens_phase1_test database for write tests"
        )
