from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .ingest import Manifest, digest, ingest


class Conflict(Exception):
    pass


async def enqueue(db: AsyncSession, key: str, request_hash: str, corpus: str) -> UUID:
    args = {"key": key, "request": request_hash, "corpus": corpus}
    job = await db.scalar(
        text("""INSERT INTO ingestion_jobs(idempotency_key,request_hash,corpus_hash)
    VALUES(:key,:request,:corpus) ON CONFLICT DO NOTHING RETURNING id"""),
        args,
    )
    if job is None:
        row = (
            await db.execute(
                text(
                    "SELECT id,request_hash FROM ingestion_jobs WHERE idempotency_key=:key"
                ),
                args,
            )
        ).one()
        if row.request_hash != request_hash:
            raise Conflict
        return UUID(str(row.id))
    await db.execute(
        text("INSERT INTO outbox_events(job_id,dedupe_key) VALUES(:job,:key)"),
        {"job": job, "key": str(job)},
    )
    return UUID(str(job))


async def reserve(db: AsyncSession) -> UUID | None:
    # Expiring reservation also recovers a crash before publish or a lost message.
    row = (
        await db.execute(
            text("""SELECT o.job_id,o.attempts FROM outbox_events o JOIN ingestion_jobs j ON j.id=o.job_id
    WHERE o.state!='done' AND o.next_attempt_at<=now()
    AND (j.status IN ('queued','retry_wait') OR (j.status='running' AND j.lease_until<=now()))
    ORDER BY o.next_attempt_at LIMIT 1 FOR UPDATE OF j,o SKIP LOCKED""")
        )
    ).first()
    if not row:
        return None
    if row.attempts >= 8:
        await finish(db, row.job_id, "failed", "DELIVERY_EXHAUSTED")
        return None
    await db.execute(
        text("""UPDATE outbox_events SET state='reserved',attempts=attempts+1,
    next_attempt_at=now()+interval '60 seconds' WHERE job_id=:job"""),
        {"job": row.job_id},
    )
    return UUID(str(row.job_id))


async def finish(
    db: AsyncSession,
    job: UUID,
    status: str,
    error: str | None = None,
    counts: str = "{}",
) -> None:
    await db.execute(
        text("""UPDATE ingestion_jobs SET status=:status,lease_until=NULL,error_code=:error,
    counters=CAST(:counts AS jsonb),finished_at=CASE WHEN :status='retry_wait' THEN NULL ELSE now() END WHERE id=:job"""),
        {"job": job, "status": status, "error": error, "counts": counts},
    )
    await db.execute(
        text("""UPDATE outbox_events SET state=:state,next_attempt_at=now()+interval '5 seconds'
    WHERE job_id=:job"""),
        {"job": job, "state": "pending" if status == "retry_wait" else "done"},
    )


async def claim(db: AsyncSession, job: UUID) -> int | None:
    row = (
        await db.execute(
            text("""SELECT attempt FROM ingestion_jobs WHERE id=:job AND
    (status='queued' OR (status='retry_wait' AND EXISTS(SELECT 1 FROM outbox_events WHERE job_id=:job AND state='reserved'))
    OR (status='running' AND lease_until<=now())) FOR UPDATE"""),
            {"job": job},
        )
    ).first()
    if not row:
        return None
    if row.attempt >= 3:
        await finish(db, job, "failed", "ATTEMPTS_EXHAUSTED")
        return None
    await db.execute(
        text("""UPDATE ingestion_jobs SET status='running',attempt=attempt+1,
    started_at=coalesce(started_at,now()),lease_until=now()+interval '90 seconds' WHERE id=:job"""),
        {"job": job},
    )
    return int(row.attempt) + 1


async def process(
    sessions: async_sessionmaker[AsyncSession], job: UUID, batch: Manifest
) -> None:
    async with sessions.begin() as db:
        attempt = await claim(db, job)
    if attempt is None:
        return
    guard = text("""SELECT corpus_hash FROM ingestion_jobs WHERE id=:job AND status='running'
    AND attempt=:attempt AND lease_until>clock_timestamp() FOR UPDATE""")
    args = {"job": job, "attempt": attempt}
    try:
        async with sessions.begin() as db:
            corpus = await db.scalar(guard, args)
            if corpus is None:
                return
            if digest(batch) != corpus:
                await finish(db, job, "failed", "CORPUS_CHANGED")
                return
            result = await ingest(db, batch, job)
            if not await db.scalar(guard, args):
                raise TimeoutError
            await finish(
                db,
                job,
                "partial_success" if result.rejected else "succeeded",
                counts=result.model_dump_json(),
            )
    except Exception:
        async with sessions.begin() as db:
            if await db.scalar(guard, args):
                await finish(
                    db, job, "retry_wait" if attempt < 3 else "failed", "INGEST_FAILED"
                )
        raise
