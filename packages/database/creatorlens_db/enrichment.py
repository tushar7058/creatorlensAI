import asyncio
import json
import random
import time
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import UUID

from creatorlens_core.config import Settings
from creatorlens_intelligence import (
    MODEL,
    Output,
    Provider,
    extract_checked,
    validate_vector,
)
from creatorlens_intelligence.live import Live
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from . import pipeline as config
from .profiles import refresh


async def schedule(
    db: AsyncSession, job: UUID | None = None, items: list[UUID] | None = None
) -> None:
    args = {"pipeline": config.pipeline(), "items": items, "job": job}
    await db.execute(
        text("""INSERT INTO enrichment_work(version_id,policy_key,pipeline,state)
    SELECT version_id,policy_key,:pipeline,CASE WHEN i.analyze THEN 'pending' ELSE 'skipped' END
    FROM enrichment_inputs i WHERE CAST(:items AS uuid[]) IS NULL OR item=ANY(CAST(:items AS uuid[]))
    ORDER BY version_id ON CONFLICT DO NOTHING"""),
        args,
    )
    if job:
        await db.execute(
            text("""INSERT INTO enrichment_links(job_id,work_id)
        SELECT :job,w.id FROM enrichment_work w JOIN enrichment_inputs i USING(version_id,policy_key)
        WHERE pipeline=:pipeline AND item=ANY(CAST(:items AS uuid[])) ON CONFLICT DO NOTHING"""),
            args,
        )


async def backfill() -> None:
    config.configure(Settings())
    engine = create_async_engine(str(Settings().database_url))
    try:
        async with async_sessionmaker(engine).begin() as db:
            await schedule(db)
            for creator in (
                await db.scalars(
                    text(
                        "SELECT DISTINCT creator_id FROM enrichment_inputs ORDER BY creator_id"
                    )
                )
            ).all():
                await refresh(db, creator)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(backfill())

Sessions = async_sessionmaker[AsyncSession]


async def reserve_work(db: AsyncSession) -> UUID | None:
    row = (
        await db.execute(
            text("""WITH candidate AS (
    SELECT id FROM enrichment_work WHERE pipeline=:pipeline AND state IN ('pending','reserved','running')
    AND due<=clock_timestamp() ORDER BY due,id LIMIT 1 FOR UPDATE SKIP LOCKED)
    UPDATE enrichment_work w SET
      state=CASE WHEN attempts>=3 OR publications>=8 THEN 'failed' ELSE 'reserved' END,
      error_code=CASE WHEN attempts>=3 OR publications>=8 THEN 'EXHAUSTED' END,
      due=clock_timestamp()+interval '60 seconds',publications=publications+1
    FROM candidate c WHERE w.id=c.id RETURNING w.id,w.state"""),
            {"pipeline": config.pipeline()},
        )
    ).first()
    return UUID(str(row.id)) if row and row.state == "reserved" else None


class Obsolete(Exception):
    pass


async def process_work(sessions: Sessions, key: UUID, client: Provider) -> None:
    async with sessions.begin() as db:
        attempt = await db.scalar(
            text("""UPDATE enrichment_work SET state='running',attempts=attempts+1,
        due=clock_timestamp()+interval '90 seconds' WHERE id=:id AND pipeline=:pipeline AND state='reserved'
        AND due>clock_timestamp() AND attempts<3 RETURNING attempts"""),
            {"id": key, "pipeline": config.pipeline()},
        )
    if not attempt:
        return
    start = time.monotonic()
    args = {"id": key, "attempt": attempt}
    fence = "id=:id AND attempts=:attempt AND state='running' AND due>clock_timestamp()"

    async def current(db: AsyncSession) -> dict[str, Any]:
        row = (
            (
                await db.execute(
                    text("""SELECT i.*,v.text_content FROM enrichment_work w
        JOIN enrichment_inputs i USING(version_id,policy_key) JOIN content_versions v ON v.id=i.version_id
        WHERE w.id=:id AND w.attempts=:attempt AND w.state='running' AND w.due>clock_timestamp() AND i.analyze"""),
                    args,
                )
            )
            .mappings()
            .first()
        )
        if not row:
            raise Obsolete
        return dict(row)

    async def guard() -> None:
        async with sessions.begin() as db:
            await current(db)

    async def repair() -> bool:
        async with sessions.begin() as db:
            return bool(
                await db.scalar(
                    text(
                        "UPDATE enrichment_work SET repaired=true WHERE NOT repaired AND "
                        + fence
                        + " RETURNING true"
                    ),
                    args,
                )
            )

    try:
        async with sessions.begin() as db:
            source = await current(db)
        if config.settings:
            from .ingest import Article, digest

            def approved() -> str:
                raw = Path("fixtures/demo/manifest.json").read_bytes()
                from .ingest import Manifest

                manifest = Manifest.model_validate_json(raw)
                if not any(
                    digest(Article.model_validate(a)) == source["content_hash"]
                    and a["text"].strip() == source["text_content"]
                    for a in manifest.content
                ):
                    raise PermissionError
                return sha256(raw).hexdigest()

            client = Live(config.settings, guard, await asyncio.to_thread(approved))
        output = await extract_checked(client, source["text_content"], guard, repair)
        vector = None
        if source["publish"]:
            await guard()
            async with asyncio.timeout(10):
                vector = await client.embed(source["text_content"])
        async with sessions.begin() as db:
            await db.execute(
                text("SELECT id FROM creators WHERE id=:creator_id FOR UPDATE"), source
            )
            await db.execute(
                text("SELECT id FROM content_items WHERE id=:item FOR UPDATE"), source
            )
            source = await current(db)
            if not await db.scalar(
                text(
                    "UPDATE enrichment_work SET state='succeeded',error_code=NULL,latency_ms=:latency WHERE "
                    + fence
                    + " RETURNING true"
                ),
                {**args, "latency": int((time.monotonic() - start) * 1000)},
            ):
                raise Obsolete
            if isinstance(client, Live):
                source["provider"] = client.used
                source["model"] = (
                    client.s.groq_model
                    if client.used == "groq"
                    else client.s.gemini_model
                )
                source["fallback"] = client.used != client.s.extractor
            await persist(db, key, source, output, vector)
        return
    except (Obsolete, PermissionError):
        state, code = "skipped", "STALE_OR_DENIED"
    except (ValueError, TypeError, TimeoutError, OSError, SQLAlchemyError):
        state, code = ("pending" if attempt < 3 else "failed"), "ENRICHMENT_FAILED"
    async with sessions.begin() as db:
        await db.execute(
            text(
                "UPDATE enrichment_work SET state=:state,error_code=:code,due=clock_timestamp()+make_interval(secs=>:delay) WHERE "
                + fence
            ),
            {
                **args,
                "state": state,
                "code": code,
                "delay": 2**attempt + random.random(),
            },
        )


async def persist(
    db: AsyncSession,
    key: UUID,
    source: dict[str, Any],
    output: Output,
    vector: tuple[str, list[float]] | None,
) -> None:
    args = {
        **source,
        "work": key,
        "model": source.get("model", MODEL),
        "provider": source.get("provider", "fixture"),
        "fallback": source.get("fallback", False),
        "data": output.model_dump_json(),
    }
    await db.execute(
        text("""INSERT INTO content_insights(work_id,content_version_id,extractor_model,schema_version,attributes,source_uri,provider,fallback)
    VALUES(:work,:version_id,:model,'1',CAST(:data AS jsonb),:source_uri,:provider,:fallback)"""),
        args,
    )
    if vector is not None:
        space, values = vector
        validate_vector(space, values, *config.embedding())
        await db.execute(
            text("""INSERT INTO content_embeddings(work_id,content_version_id,embedding_model,input_hash,embedding)
        VALUES(:work,:version_id,:space,:content_hash,CAST(:vector AS vector))"""),
            {**args, "space": space, "vector": json.dumps(values)},
        )
        await refresh(db, source["creator_id"])
