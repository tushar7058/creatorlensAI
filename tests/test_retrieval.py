import asyncio
import os
from uuid import uuid4

import pytest
from creatorlens_core.config import Settings
from creatorlens_db.retrieval import Filters
from creatorlens_db.retrieval.queries import candidates
from creatorlens_intelligence import Fixture
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

pytestmark = pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="isolated DB")


async def populate(sessions):
    from creatorlens_db.enrichment import process_work, reserve_work
    from creatorlens_db.ingest import ingest, load_demo

    async with sessions.begin() as db:
        job = await db.scalar(
            text(
                "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash,status) VALUES(:k,'x','x','succeeded') RETURNING id"
            ),
            {"k": uuid4().hex},
        )
        await ingest(db, load_demo(), job)
    for _ in range(60):
        async with sessions.begin() as db:
            key = await reserve_work(db)
        if not key:
            break
        await process_work(sessions, key, Fixture())


def test_queries():
    async def check():
        engine = create_async_engine(str(Settings().database_url))
        async with engine.connect() as conn:
            tx = await conn.begin()
            sessions = async_sessionmaker(
                conn, join_transaction_mode="create_savepoint"
            )
            await populate(sessions)
            async with sessions.begin() as db:
                filters = Filters(
                    topics_any=["Python for beginners"],
                    languages_any=["en"],
                    content_types=["article"],
                )
                vector = await Fixture().embed("python")

                async def query(v=None):
                    return await candidates(db, filters, ["python"], v)

                rows = await query()
                assert len(rows) == len(await query(vector)) == 5
                with pytest.raises(ValueError):
                    await query((vector[0], [1.0]))
                assert not await candidates(
                    db, Filters(topics_any=["Python"]), ["python"], vector
                )
                for change in ["embedding_model='wrong'", "input_hash='wrong'"]:
                    sp = await db.begin_nested()
                    await db.execute(text("UPDATE content_embeddings SET " + change))
                    assert not await query(vector)
                    assert len(await query()) == 5
                    await sp.rollback()
                await db.execute(
                    text("""INSERT INTO policy_records(creator_id,content_id,purpose,allowed,basis)
                SELECT creator_id,id,'discovery',false,'synthetic_demo' FROM content_items WHERE current_version_id=(SELECT version_id FROM enrichment_work WHERE id=:id)"""),
                    {"id": rows[0]},
                )
                assert len(await query()) == len(await query(vector)) == 4
                await db.execute(
                    text(
                        "UPDATE content_items SET current_version_id=NULL WHERE current_version_id=(SELECT version_id FROM enrichment_work WHERE id=:id)"
                    ),
                    {"id": rows[1]},
                )
                assert len(await query()) == len(await query(vector)) == 3
                await db.execute(
                    text("DELETE FROM policy_records WHERE purpose='discovery'")
                )
                assert not await query() and not await query(vector)
            await tx.rollback()
        await engine.dispose()

    asyncio.run(check())


def test_routes(monkeypatch, caplog):
    from creatorlens.api import discovery
    from creatorlens.api.main import app
    from fastapi.testclient import TestClient

    secret = uuid4().hex
    monkeypatch.setenv("ADMIN_API_KEY", secret)
    path = "/api/v1/discovery/search"
    with TestClient(app, headers={"X-API-Key": secret}) as client:

        async def setup():
            conn = await app.state.sessions.kw["bind"].connect()
            await conn.begin()
            app.state.sessions = async_sessionmaker(
                conn, join_transaction_mode="create_savepoint"
            )
            await populate(app.state.sessions)
            return conn

        conn = client.portal.call(setup)
        try:
            response = client.post(path, json={"query": "Python"})
            assert response.status_code == 200, response.text
            data = response.json()
            assert (
                data["provider_mode"] == "fixture"
                and data["retrieval_mode"] == "hybrid"
            )
            assert len(data["results"]) == 1
            result = data["results"][0]
            assert result["evidence"][0]["evidence_id"] in result["explanation"]
            url = "/api/v1/creators/" + result["creator_id"]
            assert "formats" in client.get(url).json()["unknowns"]
            assert (
                client.post(
                    path,
                    json={"query": "Python", "filters": {"topics_any": ["python"]}},
                ).json()["results"]
                == []
            )
            from unittest.mock import AsyncMock

            from sqlalchemy.exc import SQLAlchemyError

            caplog.set_level("INFO", logger=discovery.__name__)
            payload = {
                "query": "privatebrief Python",
                "filters": {"topics_any": ["Python for beginners"]},
            }
            with monkeypatch.context() as patch:
                fake = AsyncMock()
                patch.setattr(discovery, "provider", lambda mode: fake)
                for value in [TimeoutError(), ("invalid", [1.0])]:
                    fake.embed.side_effect = [value]
                    degraded = client.post(path, json=payload).json()
                    assert degraded["retrieval_mode"] == "lexical"
                    assert "Lexical-only" in degraded["notices"][-1]
                    assert degraded["applied_filters"]["topics_any"] == [
                        "python for beginners"
                    ]
                    assert len(degraded["results"]) == 1
                fake.embed.side_effect = TimeoutError()
                assert not client.post(
                    path, json={"query": "Python", "filters": {"languages_any": ["hi"]}}
                ).json()["results"]
                app.state.require_vectors = True
                assert client.post(path, json=payload).status_code == 503
                app.state.require_vectors = False
            with monkeypatch.context() as patch:
                patch.setattr(
                    discovery,
                    "candidates",
                    AsyncMock(side_effect=SQLAlchemyError("privatebrief")),
                )
                failed = client.post(path, json=payload)
                assert (
                    failed.status_code == 503 and failed.json()["error"]["request_id"]
                )
                assert "privatebrief" not in failed.text + caplog.text

            async def remove_vectors():
                await conn.execute(text("DELETE FROM content_embeddings"))

            client.portal.call(remove_vectors)
            assert client.post(path, json=payload).json()["retrieval_mode"] == "lexical"
            original = discovery.evidence

            async def revoke(*args, **kwargs):
                await conn.execute(
                    text(
                        "UPDATE policy_records SET revoked_at=now() WHERE purpose='discovery'"
                    )
                )
                return await original(*args, **kwargs)

            monkeypatch.setattr(discovery, "evidence", revoke)
            assert client.post(path, json={"query": "Python"}).json()["results"] == []
            for target in (url, f"/api/v1/creators/{uuid4()}"):
                denied = client.get(target)
                assert (
                    denied.status_code == 404
                    and denied.json()["error"]["code"] == "CREATOR_NOT_FOUND"
                )
        finally:
            client.portal.call(conn.close)
