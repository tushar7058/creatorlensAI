"""Local operator entrypoint. Only accepts the registered synthetic dataset."""

import argparse
import asyncio
from uuid import UUID, uuid4

from creatorlens_core.config import Settings
from creatorlens_db.ingest import digest, load_demo
from creatorlens_db.jobs import enqueue
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from .api.ingestions import Submission


async def seed() -> UUID:
    engine = create_async_engine(str(Settings().database_url), hide_parameters=True)
    try:
        body = Submission(source="fixture", dataset="demo", mode="incremental")
        corpus = digest(await asyncio.to_thread(load_demo))
        async with async_sessionmaker(engine).begin() as db:
            return await enqueue(db, str(uuid4()), digest(body), corpus)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["seed"])
    parser.add_argument("--dataset", required=True, choices=["fixtures/demo"])
    parser.parse_args()
    print(asyncio.run(seed()))
