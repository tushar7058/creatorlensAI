import asyncio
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
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError


class Problem(Exception):
    def __init__(self, status: int, code: str) -> None:
        self.status = status
        self.code = code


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

    for cls in [Problem, RequestValidationError, SQLAlchemyError, OSError]:
        api.add_exception_handler(cls, error)
    api.include_router(router)


async def authenticate(request: Request) -> None:
    secret = request.app.state.admin
    if not secret or not compare_digest(
        secret.get_secret_value().encode(),
        request.headers.get("x-api-key", "").encode(),
    ):
        raise Problem(401, "UNAUTHORIZED")


class IngestionRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            await authenticate(request)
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
            return await handler(request)

        return guarded


router = APIRouter(prefix="/api/v1/ingestions", route_class=IngestionRoute)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["fixture"]
    dataset: Literal["demo"]
    mode: Literal["incremental"]


class Status(BaseModel):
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
                        "SELECT status,counters,error_code FROM ingestion_jobs WHERE id=:id"
                    ),
                    {"id": job_id},
                )
            )
            .mappings()
            .first()
        )
    if not row:
        raise Problem(404, "JOB_NOT_FOUND")
    return Status(job_id=job_id, status_url=f"/api/v1/ingestions/{job_id}", **row)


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
