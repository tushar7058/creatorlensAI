import asyncio
import logging
from uuid import UUID

from celery import Celery  # type: ignore[import-untyped]
from creatorlens_core.config import Settings
from creatorlens_db.enrichment import process_work, reserve_work
from creatorlens_db.ingest import load_demo
from creatorlens_db.jobs import process, reserve
from creatorlens_db.pipeline import configure
from creatorlens_intelligence import provider
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

settings = Settings()
configure(settings)
app = Celery("creatorlens", broker=str(settings.redis_url))
app.conf.update(
    task_default_queue="creatorlens",
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    accept_content=["json"],
    broker_transport_options={"socket_timeout": 5, "socket_connect_timeout": 5},
)
log = logging.getLogger(__name__)


async def run(job: UUID) -> None:
    engine = create_async_engine(str(settings.database_url), hide_parameters=True)
    try:
        await process(
            async_sessionmaker(engine), job, await asyncio.to_thread(load_demo)
        )
    finally:
        await engine.dispose()


def execute(job_id: str) -> None:
    try:
        asyncio.run(run(UUID(job_id)))
    except Exception:  # noqa: BLE001 - keep broker and database diagnostics private
        log.error("ingestion failed job_id=%s", job_id)


app.task(name="creatorlens.ingest")(execute)


async def enrich(key: UUID) -> None:
    engine = create_async_engine(str(settings.database_url), hide_parameters=True)
    try:
        await process_work(async_sessionmaker(engine), key, provider("fixture"))
    finally:
        await engine.dispose()


def execute_enrichment(key: str) -> None:
    try:
        asyncio.run(enrich(UUID(key)))
    except Exception:  # noqa: BLE001 - redact provider errors
        log.error("enrichment interrupted work_id=%s", key)


app.task(name="creatorlens.enrich")(execute_enrichment)


async def dispatch() -> None:
    engine = create_async_engine(str(settings.database_url), hide_parameters=True)
    sessions = async_sessionmaker(engine)
    try:
        while True:
            try:
                async with sessions.begin() as db:
                    job = await reserve(db)
                    task = "creatorlens.ingest"
                    if not job:
                        job = await reserve_work(db)
                        task = "creatorlens.enrich"
                if job:
                    await asyncio.to_thread(
                        app.send_task,
                        task,
                        args=[str(job)],
                        retry=False,
                    )
                    continue
            except Exception:  # noqa: BLE001 - keep broker and database diagnostics private
                log.error("dispatch unavailable, reservation will expire")
            await asyncio.sleep(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(dispatch())
