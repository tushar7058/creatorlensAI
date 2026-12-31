import os
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from creatorlens.api.main import app
from creatorlens_core.config import Settings
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test@localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost/0")


def test_live_and_ready(monkeypatch, offline):
    with TestClient(app) as client:
        probe = AsyncMock()
        monkeypatch.setattr(app.state, "probe", probe)
        assert client.get("/api/v1/health/live").json() == {"status": "live"}
        probe.assert_not_called()
        assert client.get("/api/v1/health/ready").json() == {"status": "ready"}
        probe.assert_awaited_once()


@pytest.mark.parametrize("failure", [TimeoutError(), ConnectionError("private-token")])
def test_unavailable(monkeypatch, failure, offline):
    with TestClient(app) as client:
        monkeypatch.setattr(app.state, "probe", AsyncMock(side_effect=failure))
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503
        error = response.json()["error"]
        assert error["code"] == "DEPENDENCY_UNAVAILABLE"
        assert UUID(error["request_id"])
        assert "private-token" not in response.text


def test_config(monkeypatch, offline):
    monkeypatch.setenv("DATABASE_URL", "invalid-private-token")
    with pytest.raises(ValidationError) as error:
        Settings()
    assert "private-token" not in str(error.value)


@pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="requires Compose")
def test_real_services():
    with TestClient(app) as client:
        assert client.get("/api/v1/health/ready").status_code == 200
