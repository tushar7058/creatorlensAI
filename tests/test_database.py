import asyncio
import os
from uuid import uuid4

import pytest
from creatorlens_core.config import Settings
from creatorlens_db.ingest import ingest, load_demo
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_INGESTION") != "1", reason="requires migrated test DB"
)


def test_batch():
    asyncio.run(batch_test())


async def batch_test():
    engine = create_async_engine(str(Settings().database_url))
    async with AsyncSession(engine) as db:
        data = load_demo()
        job = await db.scalar(
            text(
                "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash) VALUES(:k,'test','test') RETURNING id"
            ),
            {"k": str(uuid4())},
        )
        first = await ingest(db, data, job)
        assert first.inserted + first.unchanged == 60
        data.content.reverse()
        assert (await ingest(db, data, job)).unchanged == 60
        data.content[0]["text"] = "Modified"
        data.content.extend(
            [{}, dict(data.content[1], external_creator_id="unknown"), data.content[2]]
        )
        counts = await ingest(db, data, job)
        assert (counts.updated, counts.unchanged, counts.rejected) == (1, 58, 4)
        assert (
            await db.scalar(
                text("SELECT count(*) FROM ingestion_rejects WHERE job_id=:j"),
                {"j": job},
            )
            == 4
        )
        job = await db.scalar(
            text(
                "INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash) VALUES(:k,'test','test') RETURNING id"
            ),
            {"k": str(uuid4())},
        )
        await db.execute(
            text(
                "UPDATE policy_records SET revoked_at=now() WHERE purpose='store_content'"
            )
        )
        assert (await ingest(db, load_demo(), job)).rejected == 60
        await db.rollback()
    await engine.dispose()


def test_recovery_and_duplicates():
    asyncio.run(recovery())


async def recovery():
    from unittest.mock import AsyncMock, patch

    from creatorlens_db.ingest import digest
    from creatorlens_db.jobs import claim, enqueue, process, reserve
    from sqlalchemy.ext.asyncio import async_sessionmaker

    engine = create_async_engine(str(Settings().database_url))
    sessions = async_sessionmaker(engine)
    batch = load_demo()
    key = uuid4().hex

    async def submit():
        async with sessions.begin() as db:
            return await enqueue(db, key, "same", digest(batch))

    job, other = await asyncio.gather(submit(), submit())
    assert job == other
    args = {"job": job}

    async def expire():
        async with sessions.begin() as db:
            await db.execute(
                text(
                    "UPDATE outbox_events SET next_attempt_at='2000-01-01' WHERE job_id=:job"
                ),
                args,
            )
            assert await reserve(db) == job

    await expire()
    await expire()
    async with sessions.begin() as db:
        assert await claim(db, job) == 1
        assert await claim(db, job) is None
        await db.execute(
            text(
                "UPDATE ingestion_jobs SET lease_until=now()-interval '1 second' WHERE id=:job"
            ),
            args,
        )
    with (
        patch("creatorlens_db.jobs.ingest", AsyncMock(side_effect=TimeoutError)),
        pytest.raises(TimeoutError),
    ):
        await process(sessions, job, batch)
    async with sessions.begin() as db:
        assert (
            await db.scalar(
                text("SELECT status FROM ingestion_jobs WHERE id=:job"), args
            )
            == "retry_wait"
        )
    await expire()
    await asyncio.gather(process(sessions, job, batch), process(sessions, job, batch))
    await process(sessions, job, batch)
    async with sessions.begin() as db:
        row = (
            await db.execute(
                text(
                    """SELECT j.status,j.attempt,j.counters,o.state FROM ingestion_jobs j JOIN outbox_events o ON o.job_id=j.id WHERE j.id=:job"""
                ),
                args,
            )
        ).one()
        assert (row.status, row.attempt, row.counters["seen"], row.state) == (
            "succeeded",
            3,
            60,
            "done",
        )
        assert await db.scalar(text("SELECT count(*) FROM content_versions")) == 60
    await engine.dispose()
