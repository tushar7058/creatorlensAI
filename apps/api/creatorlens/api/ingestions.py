import asyncio
import time
from collections.abc import Callable, Coroutine
from secrets import compare_digest
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from creatorlens_db.ingest import Counts, digest, load_demo
from creatorlens_db.jobs import Conflict, enqueue
from fastapi import APIRouter, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .sessions import Problem, session


def install(api: FastAPI) -> None:
    async def error(request: Request, exc: Exception) -> JSONResponse:
        problem = (
            exc if isinstance(exc, Problem) else Problem(503, "DEPENDENCY_UNAVAILABLE")
        )
        if isinstance(exc, RequestValidationError):
            problem = Problem(422, "INVALID_REQUEST")
        return JSONResponse(
            {
                "error": {
                    "code": problem.code,
                    "message": problem.code.replace("_", " ").lower(),
                    "request_id": str(uuid4()),
                }
            },
            status_code=problem.status,
        )

    for cls in [Problem, RequestValidationError, SQLAlchemyError, RedisError, OSError]:
        api.add_exception_handler(cls, error)
    api.include_router(router)


async def authenticate(request: Request, viewer: bool = False) -> None:
    if "x-api-key" not in request.headers:
        access = await session(request)
        if not viewer and access.role not in ("operator", "admin"):
            raise Problem(403, "FORBIDDEN")
        return
    secret = request.app.state.admin
    if not secret or not compare_digest(
        secret.get_secret_value().encode(),
        request.headers.get("x-api-key", "").encode(),
    ):
        raise Problem(401, "UNAUTHORIZED")


class ProtectedRoute(APIRoute):
    session_only = False

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            if self.session_only:
                await session(request)
            else:
                await authenticate(request, isinstance(self, DiscoveryRoute))
            if request.method == "POST":
                size = 0
                chunks: list[bytes] = []
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > 4096:
                        raise Problem(413, "REQUEST_TOO_LARGE")
                    chunks.append(chunk)

                async def receive() -> dict[str, Any]:
                    return {
                        "type": "http.request",
                        "body": b"".join(chunks),
                        "more_body": False,
                    }

                request = Request(request.scope, receive)
            if isinstance(self, DiscoveryRoute):
                if hasattr(request.state, "account"):
                    count = await request.app.state.cache.eval(
                        "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n",
                        1,
                        "lens:discovery:" + str(request.state.account),
                    )
                    if count > request.app.state.discovery_limit:
                        raise Problem(429, "RATE_LIMITED")
                else:
                    now = time.monotonic()
                    calls = request.app.state.calls
                    while calls and calls[0] <= now - 60:
                        calls.popleft()
                    if len(calls) >= request.app.state.discovery_limit:
                        raise Problem(429, "RATE_LIMITED")
                    calls.append(now)
                async with asyncio.timeout(5):
                    result = await handler(request)
                result.headers["Cache-Control"] = "no-store"
                return result
            result = await handler(request)
            result.headers["Cache-Control"] = "no-store"
            return result

        return guarded


class DiscoveryRoute(ProtectedRoute):
    """Rate-limited authenticated reads."""


router = APIRouter(prefix="/api/v1/ingestions", route_class=ProtectedRoute)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["fixture"]
    dataset: Literal["demo"]
    mode: Literal["incremental"]


class Enrichment(BaseModel):
    mode: Literal["fixture", "live"] = "fixture"
    pending: int
    failed: int
    skipped: int
    succeeded: int


class Status(BaseModel):
    providers: list[str] = []
    fallback_count: int = 0
    enrichment: Enrichment | None = None
    job_id: UUID
    status: Literal[
        "queued", "running", "retry_wait", "partial_success", "failed", "succeeded"
    ]
    status_url: str
    counters: Counts
    error_code: str | None
    source: Literal["fixture"] = "fixture"


async def lookup(request: Request, job_id: UUID) -> Status:
    async with request.app.state.sessions.begin() as db:
        row = (
            (
                await db.execute(
                    text(
                        """SELECT j.status,j.counters,j.error_code,
                        ARRAY(SELECT DISTINCT s.provider||'/'||s.extractor_model FROM enrichment_links l JOIN content_insights s ON s.work_id=l.work_id WHERE l.job_id=j.id) providers,
                        (SELECT count(*) FROM enrichment_links l JOIN content_insights s ON s.work_id=l.work_id WHERE l.job_id=j.id AND s.fallback) fallback_count,
                        (SELECT jsonb_build_object(
                         'mode',split_part(min(w.pipeline),'/',1),'pending',count(*) FILTER(WHERE w.state IN ('pending','reserved','running')),
                         'failed',count(*) FILTER(WHERE w.state='failed'),
                         'skipped',count(*) FILTER(WHERE w.state='skipped'),
                         'succeeded',count(*) FILTER(WHERE w.state='succeeded'))
                         FROM enrichment_links l JOIN enrichment_work w ON w.id=l.work_id
                         WHERE l.job_id=j.id HAVING count(*)>0) enrichment
                        FROM ingestion_jobs j WHERE j.id=:id"""
                    ),
                    {"id": job_id},
                )
            )
            .mappings()
            .first()
        )
    if not row:
        raise Problem(404, "JOB_NOT_FOUND")
    result = Status(job_id=job_id, status_url=f"/api/v1/ingestions/{job_id}", **row)
    if result.enrichment:
        result.counters.enrichment_failed = result.enrichment.failed
    return result


@router.post("", status_code=202)
async def create(
    request: Request,
    body: Submission,
    idempotency_key: Annotated[str, Header(pattern=r"^[!-~]{1,128}$")],
) -> Status:
    try:
        corpus = await asyncio.to_thread(lambda: digest(load_demo()))
        async with request.app.state.sessions.begin() as db:
            job = await enqueue(db, idempotency_key, digest(body), corpus)
    except Conflict as exc:
        raise Problem(409, "IDEMPOTENCY_CONFLICT") from exc
    except ValidationError as exc:
        raise Problem(503, "INVALID_FIXTURE") from exc
    return await lookup(request, job)


@router.get("/{job_id}")
async def read(request: Request, job_id: UUID) -> Status:
    return await lookup(request, job_id)
