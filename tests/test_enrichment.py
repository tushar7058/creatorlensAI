import asyncio
import os

import pytest
from creatorlens_core.config import Settings
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

pytestmark = pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="isolated db")


def test_ownership():
    async def check():
        engine = create_async_engine(str(Settings().database_url))
        async with async_sessionmaker(engine)() as db:
            await db.execute(text("SELECT * FROM enrichment_inputs LIMIT 1"))
            with pytest.raises(IntegrityError):
                await db.execute(
                    text(
                        "INSERT INTO enrichment_work(version_id,policy_key,pipeline,state) VALUES(gen_random_uuid(),'x','x','pending')"
                    )
                )
        await engine.dispose()

    asyncio.run(check())


def test_schedule():
    from uuid import uuid4

    from creatorlens_db.enrichment import schedule
    from creatorlens_db.ingest import ingest, load_demo

    async def check():
        engine = create_async_engine(str(Settings().database_url))
        async with async_sessionmaker(engine)() as db:
            data = load_demo()
            job = await db.scalar(
                text(
                    "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash) VALUES(:k,'x','x') RETURNING id"
                ),
                {"k": uuid4().hex},
            )
            await ingest(db, data, job)
            count = text("SELECT count(*) FROM enrichment_work")
            initial = await db.scalar(count)
            assert (
                await db.scalar(
                    text("SELECT count(*) FROM enrichment_links WHERE job_id=:job"),
                    {"job": job},
                )
                == 60
            )
            await schedule(db)
            assert await db.scalar(count) == initial
            from unittest.mock import AsyncMock

            from creatorlens_db.enrichment import process_work

            spy = AsyncMock()
            denied = (
                await db.scalars(
                    text("""SELECT w.id FROM enrichment_work w JOIN enrichment_links l ON l.work_id=w.id
            WHERE l.job_id=:job AND state='skipped'"""),
                    {"job": job},
                )
            ).all()
            assert len(denied) == 5
            sessions = async_sessionmaker(
                await db.connection(), join_transaction_mode="create_savepoint"
            )
            for key in denied:
                await process_work(sessions, key, spy)
            spy.extract.assert_not_called()
            data.content[0]["text"] = uuid4().hex
            await ingest(db, data, job)
            assert await db.scalar(count) == initial + 1
            assert (
                await db.scalar(
                    text("SELECT count(*) FROM enrichment_inputs i WHERE i.analyze")
                )
                == 55
            )
        await engine.dispose()

    asyncio.run(check())


def test_worker():
    from unittest.mock import AsyncMock

    from creatorlens_db.enrichment import process_work, reserve_work
    from creatorlens_intelligence import Fixture

    async def check():
        engine = create_async_engine(str(Settings().database_url))
        async with engine.connect() as conn:
            tx = await conn.begin()
            sessions = async_sessionmaker(
                conn, join_transaction_mode="create_savepoint"
            )
            async with sessions.begin() as db:
                from uuid import uuid4

                from creatorlens_db.ingest import ingest, load_demo

                job = await db.scalar(
                    text(
                        "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash) VALUES(:k,'x','x') RETURNING id"
                    ),
                    {"k": uuid4().hex},
                )
                await ingest(db, load_demo(), job)
                await db.execute(
                    text(
                        "UPDATE enrichment_work SET state='pending',due=now(),attempts=0,publications=0 WHERE state!='skipped'"
                    )
                )
                key = await reserve_work(db)
                args = {"id": key}
                await db.execute(
                    text("UPDATE enrichment_work SET due='2000-01-01' WHERE id=:id"),
                    args,
                )
                assert await reserve_work(db) == key
                await db.execute(
                    text(
                        "UPDATE enrichment_work SET state='running',due='2000-01-01' WHERE id=:id"
                    ),
                    args,
                )
                assert await reserve_work(db) == key
            bad = AsyncMock()
            bad.extract.return_value = "bad"
            for _ in range(3):
                await process_work(sessions, key, bad)
                async with sessions.begin() as db:
                    await db.execute(
                        text(
                            "UPDATE enrichment_work SET due='2000-01-01' WHERE id=:id"
                        ),
                        args,
                    )
                    await reserve_work(db)
            assert bad.extract.await_count == 4
            assert (
                await conn.scalar(
                    text("SELECT state FROM enrichment_work WHERE id=:id"), args
                )
                == "failed"
            )
            async with sessions.begin() as db:
                target = await reserve_work(db)

            class Revoke(Fixture):
                async def extract(self, source, repair=False):
                    await conn.execute(
                        text(
                            "UPDATE policy_records SET revoked_at=now() WHERE purpose='model_analysis'"
                        )
                    )
                    return await super().extract(source)

            spy = Revoke()
            spy.embed = AsyncMock()
            await process_work(sessions, target, spy)
            await process_work(sessions, target, spy)
            spy.embed.assert_not_called()
            assert (
                await conn.scalar(
                    text("SELECT state FROM enrichment_work WHERE id=:id"),
                    {"id": target},
                )
                == "skipped"
            )
            await tx.rollback()
        await engine.dispose()

    asyncio.run(check())


@pytest.mark.parametrize("replace_during_call", [False, True])
def test_profile(replace_during_call):
    from uuid import uuid4

    from creatorlens_db.enrichment import process_work, reserve_work
    from creatorlens_db.ingest import ingest, load_demo
    from creatorlens_db.profiles import current_profile, refresh
    from creatorlens_intelligence import Fixture

    async def check():
        engine = create_async_engine(str(Settings().database_url))
        async with engine.connect() as conn:
            tx = await conn.begin()
            sessions = async_sessionmaker(
                conn, join_transaction_mode="create_savepoint"
            )
            async with sessions.begin() as db:
                job = await db.scalar(
                    text(
                        "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash) VALUES(:k,'x','x') RETURNING id"
                    ),
                    {"k": uuid4().hex},
                )
                data = load_demo()
                data.content = data.content[:1]
                data.content[0]["text"] += " " + uuid4().hex
                await ingest(db, data, job)
                await db.execute(
                    text(
                        "UPDATE enrichment_work SET due='2000-01-01' WHERE id IN (SELECT work_id FROM enrichment_links WHERE job_id=:j)"
                    ),
                    {"j": job},
                )
                key = await reserve_work(db)
                creator = await db.scalar(
                    text(
                        "SELECT creator_id FROM creator_sources WHERE external_creator_id='creator_001'"
                    )
                )

            class Replace(Fixture):
                async def embed(self, source):
                    async with sessions.begin() as db:
                        data.content[0]["text"] += " updated"
                        await ingest(db, data, job)
                    return await super().embed(source)

            if replace_during_call:
                await process_work(sessions, key, Replace())
                assert (
                    await conn.scalar(
                        text("SELECT state FROM enrichment_work WHERE id=:id"),
                        {"id": key},
                    )
                    == "skipped"
                )
                assert not await conn.scalar(
                    text("SELECT count(*) FROM content_insights WHERE work_id=:id"),
                    {"id": key},
                )
                await tx.rollback()
                await conn.close()
                await engine.dispose()
                return
            await process_work(sessions, key, Fixture())
            async with sessions.begin() as db:
                profile = await current_profile(db, creator)
                assert profile["topics"] == ["Python for beginners"]
                assert "formats" in profile["unknowns"]
                await db.execute(
                    text(
                        "UPDATE policy_records SET revoked_at=now() WHERE creator_id=:c AND purpose='discovery'"
                    ),
                    {"c": creator},
                )
                assert await current_profile(db, creator) is None
                await refresh(db, creator)
                assert await current_profile(db, creator) is None
            await tx.rollback()
        await engine.dispose()

    asyncio.run(check())
