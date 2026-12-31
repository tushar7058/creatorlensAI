from unittest.mock import AsyncMock, MagicMock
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
        cache.get.return_value = f"{uuid4()}:0".encode()
        sessions = MagicMock()
        sessions.begin.return_value.__aenter__.return_value.scalar.return_value = (
            "viewer"
        )
        monkeypatch.setattr(app.state, "sessions", sessions)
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
    assert all(
        "lens:discovery:" in call.args[2]
        for call in app.state.cache.eval.await_args_list
    )
    outbound.assert_not_called()


def test_outage(client):
    app.state.cache.eval.side_effect = OSError()
    assert client.post(PATH, json=BODY).status_code == 503


@pytest.mark.skipif(
    __import__("os").getenv("RUN_INGESTION") != "1", reason="local Redis"
)
@pytest.mark.parametrize("cost", [1, 2])
def test_last_slot(cost):
    import asyncio
    from datetime import datetime

    from creatorlens.api.sessions import Problem
    from creatorlens.api.youtube import reserve
    from redis.asyncio import Redis

    async def run():
        async with Redis.from_url("redis://127.0.0.1:6379/12") as cache:
            prefix = uuid4().hex

            async def claim(time):
                await reserve(cache, cost, datetime.fromisoformat(time), prefix, cost)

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

    from creatorlens_intelligence import live

    caplog.set_level(logging.DEBUG)
    db = app.state.sessions.begin.return_value.__aenter__.return_value
    ai = AsyncMock()
    monkeypatch.setattr(live, "call", ai)
    send = AsyncMock(return_value=httpx.Response(200, json={"items": [item()]}))
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    response = client.post(PATH, json=BODY)
    assert (
        response.status_code == 200 and response.headers["cache-control"] == "no-store"
    )
    req = send.await_args_list[0].args[0]
    assert req.url.params["q"] == BODY["query"]
    assert req.headers["x-goog-api-key"] == "synthetic-key"
    assert "synthetic-key" not in str(req.url)
    for value in ("synthetic-key", BODY["query"], "private+keyword"):
        assert value not in caplog.text + response.text
    db.scalar.assert_awaited_once()
    db.execute.assert_not_called()
    ai.assert_not_called()
    assert [c[0] for c in app.state.cache.mock_calls] == ["get", "eval", "eval", "eval"]


def test_card_contract():
    from creatorlens.api.youtube import Match

    raw = item()
    raw["snippet"]["thumbnails"] = {
        "high": {"url": "https://i.ytimg.com.bad.test/x"},
        "medium": {"url": "https://i.ytimg.com/x"},
    }
    m = Match.model_validate(raw)
    v = m.video()
    assert v.thumbnail_url == "https://i.ytimg.com/x"
    assert v.embeddable is None and v.like_count is None
    channel = {
        "statistics": {"hiddenSubscriberCount": True, "subscriberCount": "12"},
        "snippet": {"thumbnails": {"default": {"url": "https://yt3.ggpht.com/y"}}},
    }
    video = {
        "statistics": {"viewCount": "9007199254740993", "likeCount": "0"},
        "contentDetails": {"duration": "PT1H2M3S"},
        "status": {"embeddable": False},
    }
    v = m.video(video, channel)
    assert (v.view_count, v.like_count, v.duration_seconds) == (
        "9007199254740993",
        "0",
        3723,
    )
    assert v.embeddable is False and v.subscriber_count is None
    assert v.channel_avatar_url == "https://yt3.ggpht.com/y"
    channel["statistics"]["hiddenSubscriberCount"] = False
    v = Match.model_validate(item("12345678901")).video(
        {"statistics": {"viewCount": "-1"}, "contentDetails": {"duration": "PT0S"}},
        channel,
    )
    assert (
        v.subscriber_count == "12"
        and v.duration_seconds is None
        and v.view_count is None
    )


def test_detail_budget():
    import asyncio

    from creatorlens.api.youtube import detail_budget

    cache = AsyncMock()
    assert not asyncio.run(detail_budget(cache, 0))
    cache.eval.assert_not_called()
    cache.eval.side_effect = OSError()
    assert not asyncio.run(detail_budget(cache, 160))
    assert cache.eval.await_args.args[-1] == 2


def test_batches(client, monkeypatch):
    import asyncio

    paths = []
    cancelled = []

    async def send(self, request):
        paths.append(request.url.path)
        if request.url.path.endswith("search"):
            return httpx.Response(200, json={"items": [item(), item("12345678901")]})
        assert "q" not in request.url.params
        if request.url.path.endswith("channels"):
            assert "," not in request.url.params["id"]
            try:
                await asyncio.sleep(10)
            finally:
                cancelled.append(True)
        return httpx.Response(
            200,
            json={
                "items": [
                    {"id": "12345678901", "statistics": {"viewCount": "7"}},
                    {"id": "bogus", "statistics": {"viewCount": "3"}},
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    rows = client.post(PATH, json=BODY).json()["items"]
    assert [v["view_count"] for v in rows] == [None, "7"]
    assert len(paths) == 3 and cancelled
    app.state.settings.youtube_daily_detail_limit = 0
    assert len(client.post(PATH, json=BODY).json()["items"]) == 2
    assert len(paths) == 4
