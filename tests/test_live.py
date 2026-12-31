import pytest
from creatorlens_core.config import Settings


def live(**kwargs):
    opts = {
        "database_url": "postgresql+asyncpg://localhost/test",
        "redis_url": "redis://localhost",
        "model_mode": "live",
        "google_api_key": "fake",
        "gemini_model": "test",
        "embedding_model": "embed",
        "embedding_revision": "v1",
        "embedding_dimension": 3,
    }
    return Settings(**(opts | kwargs))


def test_config():
    for change in [
        {"google_api_key": None},
        {"embedding_dimension": 0},
        {"gemini_model": "../evil"},
        {"groq_fallback": True},
        {"app_env": "production"},
    ]:
        with pytest.raises(ValueError):
            live(**change)
    assert live(model_mode="fixture", google_api_key=None).model_mode == "fixture"


def test_preflight(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from creatorlens_intelligence import live as module

    fake = AsyncMock(return_value={"supportedGenerationMethods": []})
    monkeypatch.setattr(module, "call", fake)
    asyncio.run(module.preflight(live(model_mode="fixture")))
    fake.assert_not_called()
    with pytest.raises(ValueError):
        asyncio.run(module.preflight(live()))


def test_destinations(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from creatorlens_intelligence import Fixture, validate
    from creatorlens_intelligence import live as m

    text = "Python for beginners — Print"
    raw = asyncio.run(Fixture().extract(text)).replace('"fixture"', '"live"')
    fake = AsyncMock(
        side_effect=[m.Transient(), {"choices": [{"message": {"content": raw}}]}]
    )
    monkeypatch.setattr(m, "call", fake)
    guard = AsyncMock()
    client = m.Live(live(), guard, "a" * 64)
    with pytest.raises(PermissionError):
        asyncio.run(client.extract(text))
    fake.assert_not_called()
    s = live(
        google_corpus_sha256="a" * 64,
        groq_corpus_sha256="a" * 64,
        groq_fallback=True,
        groq_api_key="test",
        groq_model="test",
    )
    client = m.Live(s, guard, "a" * 64)
    assert validate(asyncio.run(client.extract(text)), text, "live").mode == "live"
    assert client.used == "groq" and fake.await_count == 2
    guard.side_effect = PermissionError
    with pytest.raises(PermissionError):
        asyncio.run(client.extract(text))
    assert fake.await_count == 2
    with pytest.raises(ValueError):
        validate(raw, text[1:], "live")


def test_query_consent(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from creatorlens_intelligence import live as module

    fake = AsyncMock(return_value={"embedding": {"values": [1, 2, 3]}})
    monkeypatch.setattr(module, "call", fake)
    with pytest.raises(PermissionError):
        asyncio.run(module.google_vector(live(), "private", True))
    fake.assert_not_called()
    assert asyncio.run(
        module.google_vector(live(allow_query_embedding=True), "allowed", True, True)
    )[1] == [1, 2, 3]


def test_cutover(monkeypatch):
    import asyncio
    import os

    if os.getenv("RUN_INGESTION") != "1":
        pytest.skip("isolated database")
    from hashlib import sha256
    from pathlib import Path

    from creatorlens_db import pipeline
    from creatorlens_db.enrichment import process_work, reserve_work, schedule
    from creatorlens_intelligence import Fixture
    from creatorlens_intelligence import live as module
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    async def check():
        engine = create_async_engine(str(Settings().database_url))
        async with engine.connect() as conn:
            tx = await conn.begin()
            sessions = async_sessionmaker(
                conn, join_transaction_mode="create_savepoint"
            )
            from uuid import uuid4

            from creatorlens_db.ingest import ingest, load_demo

            async with sessions.begin() as db:
                job = await db.scalar(
                    text(
                        "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash) VALUES(:k,'x','x') RETURNING id"
                    ),
                    {"k": uuid4().hex},
                )
                await ingest(db, load_demo(), job)
            s = live(
                google_corpus_sha256=sha256(
                    Path("fixtures/demo/manifest.json").read_bytes()
                ).hexdigest()
            )
            monkeypatch.setattr(pipeline, "settings", s)

            async def fake(settings, path, body):
                if path.endswith("embedContent"):
                    return {"embedding": {"values": [1, 2, 3]}}
                import json

                raw = await Fixture().extract(
                    json.loads(body["contents"][0]["parts"][0]["text"])["source"]
                )
                return {
                    "candidates": [
                        {
                            "content": {
                                "parts": [{"text": raw.replace('"fixture"', '"live"')}]
                            }
                        }
                    ]
                }

            monkeypatch.setattr(module, "call", fake)
            async with sessions.begin() as db:
                await schedule(db)
                await schedule(db)
                assert (
                    await db.scalar(
                        text("SELECT count(*) FROM enrichment_work WHERE pipeline=:p"),
                        {"p": pipeline.pipeline()},
                    )
                    == 60
                )
                key = await reserve_work(db)
            await process_work(sessions, key, Fixture())
            assert (
                await conn.scalar(
                    text("SELECT state FROM enrichment_work WHERE id=:id"), {"id": key}
                )
                == "succeeded"
            )
            from creatorlens_db.retrieval.queries import Filters, candidates

            async with sessions.begin() as db:
                assert await candidates(
                    db, Filters(), [], (module.space(s), [1.0, 2.0, 3.0])
                ) == [key]
                with pytest.raises(ValueError):
                    await candidates(db, Filters(), [], ("fixture-hash-v1", [1.0] * 64))
            await tx.rollback()
        await engine.dispose()

    asyncio.run(check())


def test_render_services():
    for role in ("worker", "dispatcher", "migration"):
        s = live(
            app_env="production",
            service_role=role,
            database_url="postgres://db/internal",
            model_mode="fixture",
            admin_api_key=None,
        )
        assert str(s.database_url) == "postgresql+asyncpg://db/internal"
    with pytest.raises(ValueError):
        live(app_env="production", service_role="worker", admin_api_key="z" * 32)


def test_render_cannot_default_to_local(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(ValueError):
        live(app_env="local")
