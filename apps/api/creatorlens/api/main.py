import asyncio
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from creatorlens_core.config import Settings
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from . import accounts, google, youtube
from .discovery import router as discovery_router
from .ingestions import install
from .reports import router as reports_router
from .sessions import Problem, check
from .sessions import router as sessions_router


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
    from creatorlens_db.pipeline import configure

    settings = Settings()
    if settings.service_role != "web":
        raise ValueError("Expected web service")
    configure(settings)
    app.state.settings = settings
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
            app.state.cache = redis
            app.state.logins = deque()
            app.state.hosts = {
                "127.0.0.1:8000",
                "127.0.0.1:8014",
                "localhost:8000",
                "127.0.0.1:5173",
                "localhost:5173",
            }

            if settings.app_env == "production":
                app.state.hosts = {settings.public_origin.removeprefix("https://")}

            async def probe() -> None:
                async with engine.connect() as conn:
                    if settings.app_env == "production":
                        if not await conn.scalar(
                            text(
                                "SELECT EXISTS(SELECT FROM pg_extension WHERE extname='vector') AND (SELECT version_num FROM alembic_version)='005'"
                            )
                        ):
                            raise ConnectionError
                    else:
                        await conn.execute(text("SELECT 1"))
                if not await redis.ping():
                    raise ConnectionError

            app.state.probe = probe
            yield
    finally:
        await engine.dispose()


app = FastAPI(title="CreatorLens AI", lifespan=lifespan)
install(app)
app.include_router(accounts.router)
app.include_router(google.router)
app.include_router(youtube.router)


@app.middleware("http")
async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
    path = request.url.path
    auth = path.startswith("/api/v1/auth/")
    try:
        if request.app.state.settings.app_env == "production":
            if not path.startswith("/api/v1/health/"):
                check(request)
            if auth and request.method == "POST":
                if (
                    not request.headers.get("content-length", "").isdigit()
                    or int(request.headers["content-length"]) > 4096
                    or "transfer-encoding" in request.headers
                ):
                    raise Problem(413, "REQUEST_TOO_LARGE")
                cache = request.app.state.cache
                bucket = "lens:attempts:" + str(
                    request.client.host if request.client else "unknown"
                )
                count = await cache.eval(
                    "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n",
                    1,
                    bucket,
                )
                if count > 20:
                    raise Problem(429, "RATE_LIMITED")
        elif auth:
            raise Problem(404, "UNAVAILABLE")
    except (OSError, RedisError, Problem) as exc:
        issue = (
            exc if isinstance(exc, Problem) else Problem(503, "DEPENDENCY_UNAVAILABLE")
        )
        return JSONResponse(
            {
                "error": {
                    "code": issue.code,
                    "request_id": str(uuid4()),
                    "message": "Request refused",
                }
            },
            status_code=issue.status,
        )
    response = await call_next(request)
    if auth:
        response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


app.include_router(sessions_router)
app.include_router(reports_router)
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


# Keep the API usable for CLI-only installs without a frontend build.
WEB = Path(__file__).resolve().parents[3] / "web" / "dist"
if (WEB / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get("/jobs", include_in_schema=False)
    @app.get("/evaluation", include_in_schema=False)
    @app.get("/creator/{creator_id}", include_in_schema=False)
    async def dashboard() -> FileResponse:
        return FileResponse(
            WEB / "index.html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' https://i.ytimg.com https://yt3.ggpht.com https://yt3.googleusercontent.com; frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'; base-uri 'none'",
            },
        )
