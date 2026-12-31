from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from creatorlens.api.main import app
from fastapi.testclient import TestClient

PATH = "/api/v1/discovery/youtube"
BODY = {"query": "private keyword"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("MODEL_MODE", "fixture")
    monkeypatch.setenv("YOUTUBE_API_KEY", "synthetic-key")
    monkeypatch.setenv("ADMIN_API_KEY", uuid4().hex)
    with TestClient(
        app,
        base_url="http://localhost:8000",
        headers={"origin": "http://localhost:8000", "x-dashboard": "1"},
    ) as c:
        cache = AsyncMock()
        cache.get.return_value = b"viewer"
        cache.eval.return_value = 1
        monkeypatch.setattr(app.state, "cache", cache)
        c.cookies.set("lens", "test")
        yield c


def test_denied(client, monkeypatch):
    outbound = AsyncMock()
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", outbound)
    assert (
        client.post(
            PATH, json=BODY, headers={"origin": "https://other.example"}
        ).status_code
        == 403
    )
    for body in [
        {"query": " "},
        {"query": "a" * 201},
        {"query": 3},
        BODY | {"filters": {}},
    ]:
        assert client.post(PATH, json=body).status_code == 422
    assert client.post(PATH, json={"query": "x" * 5000}).status_code == 413
    app.state.settings.youtube_api_key = None
    assert client.post(PATH, json=BODY).status_code == 503
    app.state.cache.get.return_value = None
    assert client.post(PATH, json=BODY).status_code == 401
    client.cookies.clear()
    assert (
        client.post(
            PATH, json=BODY, headers={"x-api-key": app.state.admin.get_secret_value()}
        ).status_code
        == 401
    )
    app.state.cache.eval.assert_not_called()
    outbound.assert_not_called()


def test_outage(client):
    app.state.cache.eval.side_effect = OSError()
    assert client.post(PATH, json=BODY).status_code == 503


@pytest.mark.skipif(
    __import__("os").getenv("RUN_INGESTION") != "1", reason="local Redis"
)
def test_last_slot():
    import asyncio
    from datetime import datetime

    from creatorlens.api.sessions import Problem
    from creatorlens.api.youtube import reserve
    from redis.asyncio import Redis

    async def run():
        async with Redis.from_url("redis://127.0.0.1:6379/12") as cache:
            prefix = uuid4().hex

            async def claim(time):
                await reserve(cache, 1, datetime.fromisoformat(time), prefix)

            outcomes = await asyncio.gather(
                *(claim("2026-07-01T06:59:59Z") for _ in range(2)),
                return_exceptions=True,
            )
            assert outcomes.count(None) == 1
            assert any(isinstance(e, Problem) and e.status == 429 for e in outcomes)
            await claim("2026-07-01T07:00:00Z")

    asyncio.run(run())


def item(video="abcdefghijk"):
    return {
        "id": {"videoId": video},
        "snippet": {
            "title": "A &amp; B",
            "channelId": "UC" + "a" * 22,
            "channelTitle": "Creator",
            "publishedAt": "2025-01-01T00:00:00Z",
        },
    }


@pytest.mark.parametrize(
    ("status", "payload", "expected"),
    [
        (200, {"items": []}, 200),
        (200, {"items": [item("../attack")]}, 502),
        (200, {}, 502),
        (403, {"error": {"errors": [{"reason": "quotaExceeded"}]}}, 429),
        (403, {}, 502),
        (429, {}, 429),
        (500, {}, 502),
    ],
)
def test_provider(client, monkeypatch, status, payload, expected):
    send = AsyncMock(return_value=httpx.Response(status, json=payload))
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    response = client.post(PATH, json=BODY)
    assert response.status_code == expected
    if expected != 200:
        assert response.json()["error"]["request_id"]
    else:
        assert response.json()["items"] == []
    send.assert_awaited_once()


def test_timeout(client, monkeypatch):
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport,
        "handle_async_request",
        AsyncMock(side_effect=httpx.ReadTimeout("private keyword")),
    )
    response = client.post(PATH, json=BODY)
    assert response.status_code == 504
    assert "private keyword" not in response.text


def test_order(client, monkeypatch):
    ids = ["12345678901", "abcdefghijk"]
    send = AsyncMock(
        return_value=httpx.Response(200, json={"items": [item(i) for i in ids]})
    )
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    response = client.post(PATH, json=BODY)
    assert response.status_code == 200
    rows = response.json()["items"]
    assert [r["video_id"] for r in rows] == ids
    assert (
        rows[0]["channel_url"]
        == rows[1]["channel_url"]
        == "https://www.youtube.com/channel/UC" + "a" * 22
    )
    assert rows[0]["video_url"] == "https://www.youtube.com/watch?v=" + ids[0]
    assert rows[0]["title"] == "A &amp; B"


def test_isolation(client, monkeypatch, caplog):
    import logging
    from unittest.mock import Mock

    from creatorlens_intelligence import live

    caplog.set_level(logging.DEBUG)
    db = Mock(side_effect=AssertionError("Unexpected DB use"))
    monkeypatch.setattr(app.state, "sessions", db)
    ai = AsyncMock()
    monkeypatch.setattr(live, "call", ai)
    send = AsyncMock(return_value=httpx.Response(200, json={"items": [item()]}))
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    response = client.post(PATH, json=BODY)
    assert (
        response.status_code == 200 and response.headers["cache-control"] == "no-store"
    )
    req = send.await_args.args[0]
    assert req.url.params["q"] == BODY["query"]
    assert req.headers["x-goog-api-key"] == "synthetic-key"
    assert "synthetic-key" not in str(req.url)
    for value in ("synthetic-key", BODY["query"], "private+keyword"):
        assert value not in caplog.text + response.text
    db.assert_not_called()
    ai.assert_not_called()
    assert [c[0] for c in app.state.cache.mock_calls] == ["get", "eval"]
