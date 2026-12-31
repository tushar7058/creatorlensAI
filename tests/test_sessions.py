from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from creatorlens.api.main import app
from fastapi.testclient import TestClient
from redis.exceptions import RedisError


def test_session_guards(monkeypatch):
    origin = "http://127.0.0.1:8000"
    path = "/api/v1/session"
    monkeypatch.setenv("APP_ENV", "test")
    with TestClient(
        app, base_url=origin, headers={"Origin": origin, "X-Dashboard": "1"}
    ) as c:
        cache = AsyncMock()
        app.state.cache = cache
        c.cookies.set("lens", "test")
        for invalid in [None, b"viewer", b"bad:0"]:
            cache.get.return_value = invalid
            assert c.get(path).status_code == 401
        cache.get.side_effect = RedisError("private")
        response = c.get(path)
        assert response.status_code == 503 and "private" not in response.text
        cache.get.side_effect = None
        cache.get.return_value = f"{uuid4()}:0".encode()
        sessions = MagicMock()
        app.state.sessions = sessions
        db = sessions.begin.return_value.__aenter__.return_value
        db.scalar.return_value = "viewer"
        assert c.get(path).json()["role"] == "viewer"
        assert c.post("/api/v1/ingestions").status_code == 403
        assert (
            c.post(
                path + "/logout", headers={"Origin": "https://other.invalid"}
            ).status_code
            == 403
        )
        assert c.post(path + "/logout", headers={"X-Dashboard": ""}).status_code == 403
        cache.delete.assert_not_called()
        assert c.post(path + "/logout").status_code == 200
        cache.delete.assert_awaited_once()
