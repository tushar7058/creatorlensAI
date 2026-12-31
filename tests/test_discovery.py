from uuid import uuid4

import pytest
from creatorlens_db.retrieval import Brief, SearchResponse
from fastapi.testclient import TestClient

PATH = "/api/v1/discovery/search"


def test_contract():
    for data in [
        {"query": " "},
        {"query": "x" * 501},
        {"query": "q", "top_k": True},
        {"query": "q", "top_k": 21},
        {"query": "q", "filters": {"topics_any": []}},
        {"query": "x", "bad": 1},
    ]:
        with pytest.raises(ValueError):
            Brief.model_validate(data)
    assert Brief(
        query=" hi ", filters={"topics_any": [" PYTHON   For Beginners "]}
    ).filters.topics_any == ["python for beginners"]
    with pytest.raises(ValueError):
        SearchResponse.model_validate({"results": [{}]})


def test_guard(monkeypatch):
    from collections import deque

    from creatorlens.api.ingestions import DiscoveryRoute, install
    from fastapi import APIRouter, FastAPI
    from pydantic import SecretStr

    demo = FastAPI()
    install(demo)
    demo.state.admin = SecretStr(uuid4().hex)
    demo.state.discovery_limit = 1
    demo.state.calls = deque()
    router = APIRouter(route_class=DiscoveryRoute)

    @router.post("/test")
    async def echo(body: Brief):
        return body

    demo.include_router(router)
    with TestClient(demo) as c:
        assert c.post("/test").status_code == 401
        c.headers["X-API-Key"] = demo.state.admin.get_secret_value()
        assert c.post("/test", content=b"x" * 4097).status_code == 413
        assert c.post("/test", json={"query": "x"}).status_code == 200
        assert c.post("/test", json={"query": "x"}).status_code == 429


def test_ranking():
    import asyncio
    import json
    from datetime import UTC, datetime

    from creatorlens_db.retrieval.ranking import fuse, rank, tokens
    from creatorlens_intelligence import Fixture

    source = "शहर की यात्रा — रेल समय देखें"
    data = json.loads(asyncio.run(Fixture().extract(source)))
    a, b = sorted([uuid4(), uuid4()])

    def row(key):
        return {
            "work": key,
            "item": key,
            "version_id": key,
            "creator_id": key,
            "display_name": "Example",
            "attributes": data,
            "text_content": source,
            "observed_at": datetime.now(UTC),
            "source_uri": "https://example.invalid",
        }

    scores = fuse([a, a, b], [b, a])
    assert scores[a] == scores[b] == 1 / 61 + 1 / 62
    rows = [row(b), row(a), row(a)]
    hits = rank(rows, scores, tokens("यात्रा"), 5)
    assert [h.creator_id for h in hits] == [a, b]
    assert len(hits[0].evidence) == 1 and hits[0].evidence[0].excerpt == "शहर की यात्रा"

    async def collision():
        f = Fixture()
        target = (await f.embed(source))[1]
        for i in range(1000):
            word = f"unrelated{i}"
            if (
                sum(
                    a * b for a, b in zip(target, (await f.embed(word))[1], strict=True)
                )
                > 0
            ):
                return word
        raise AssertionError

    assert not rank(rows, scores, tokens(asyncio.run(collision())), 5)
    assert not rank([], scores, [], 5)
    data["evidence"][0]["start"] = 1
    assert not rank(rows, scores, tokens("शहर"), 5)
