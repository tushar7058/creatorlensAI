from unittest.mock import AsyncMock
from uuid import uuid4

from creatorlens.api.main import app
from fastapi.testclient import TestClient
from redis.exceptions import RedisError


def test_sessions(monkeypatch):
    from time import monotonic

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    secret = uuid4().hex
    monkeypatch.setenv("ADMIN_API_KEY", secret)
    origin = "http://127.0.0.1:8000"
    path = "/api/v1/session"
    with TestClient(
        app, base_url=origin, headers={"Origin": origin, "X-Dashboard": "1"}
    ) as c:
        cache = AsyncMock()
        app.state.cache = cache
        cache.getdel.side_effect = [b"viewer", None]
        headers = {"X-Login-Code": uuid4().hex}
        assert c.post(path, headers=headers).json()["role"] == "viewer"
        assert c.post(path, headers=headers).status_code == 401
        cache.get.return_value = b"viewer"
        assert c.post("/api/v1/ingestions").status_code == 403
        assert (
            c.post(
                path + "/logout", headers={"Origin": "https://other.invalid"}
            ).status_code
            == 403
        )
        assert c.post(path + "/logout", headers={"X-Dashboard": ""}).status_code == 403
        cache.get.return_value = None
        assert c.get(path).status_code == 401
        cache.get.side_effect = RedisError("private")
        assert c.get(path).status_code == 503
        cache.get.side_effect = None
        cache.get.return_value = b"operator"
        assert c.post(path + "/logout").status_code == 200
        cache.delete.assert_awaited_once()
        assert c.get(path).status_code == 401
        assert (
            c.post("/api/v1/ingestions", headers={"X-API-Key": secret}).status_code
            == 422
        )
        app.state.logins.extend([monotonic()] * 10)
        assert c.post(path, headers=headers).status_code == 429
