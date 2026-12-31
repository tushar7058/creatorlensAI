import asyncio
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID, uuid4

from creatorlens_core.config import Settings
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from .discovery import router as discovery_router
from .ingestions import install


class Health(BaseModel):
    status: Literal["live", "ready"]


class DependencyError(BaseModel):
    code: Literal["DEPENDENCY_UNAVAILABLE"] = "DEPENDENCY_UNAVAILABLE"
    message: str = "Required service unavailable"
    request_id: UUID


class Failure(BaseModel):
    error: DependencyError


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    engine = create_async_engine(
        str(settings.database_url), pool_pre_ping=True, hide_parameters=True
    )
    app.state.sessions = async_sessionmaker(engine)
    app.state.admin = settings.admin_api_key
    app.state.calls = deque()
    app.state.discovery_limit = settings.discovery_limit
    app.state.require_vectors = settings.require_vectors
    try:
        async with Redis.from_url(str(settings.redis_url)) as redis:

            async def probe() -> None:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                if not await redis.ping():
                    raise ConnectionError

            app.state.probe = probe
            yield
    finally:
        await engine.dispose()


app = FastAPI(title="CreatorLens AI", lifespan=lifespan)
install(app)
app.include_router(discovery_router)


@app.get("/api/v1/health/live")
async def live() -> Health:
    return Health(status="live")


@app.get(
    "/api/v1/health/ready", response_model=Health, responses={503: {"model": Failure}}
)
async def ready(request: Request) -> Health | JSONResponse:
    try:
        async with asyncio.timeout(3):
            await request.app.state.probe()
    except (OSError, RedisError, SQLAlchemyError):
        failure = Failure(error=DependencyError(request_id=uuid4()))
        return JSONResponse(status_code=503, content=failure.model_dump(mode="json"))
    return Health(status="ready")
