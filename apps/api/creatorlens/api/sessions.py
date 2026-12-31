import time
from secrets import token_urlsafe
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from redis.asyncio import Redis


class Problem(Exception):
    def __init__(self, status: int, code: str) -> None:
        self.status = status
        self.code = code


Role = Literal["viewer", "operator"]


class Session(BaseModel):
    role: Role


router = APIRouter(prefix="/api/v1/session")


def check(request: Request) -> None:
    host = request.headers.get("host", "")
    if host not in request.app.state.hosts:
        raise Problem(403, "INVALID_HOST")
    if request.method == "POST" and (
        request.headers.get("origin") != f"{request.url.scheme}://{host}"
        or request.headers.get("x-dashboard") != "1"
    ):
        raise Problem(403, "INVALID_ORIGIN")


async def issue(cache: Redis, role: Role) -> str:
    code = token_urlsafe(24)
    await cache.set("lens:code:" + code, role, ex=120)
    return code


@router.post("")
async def login(request: Request, response: Response) -> Session:
    check(request)
    calls = request.app.state.logins
    now = time.monotonic()
    while calls and calls[0] <= now - 60:
        calls.popleft()
    if len(calls) >= 10:
        raise Problem(429, "RATE_LIMITED")
    calls.append(now)
    code = request.headers.get("x-login-code", "")
    if len(code) != 32:
        raise Problem(401, "INVALID_CODE")
    cache = request.app.state.cache
    role = await cache.getdel("lens:code:" + code)
    if role not in (b"viewer", b"operator"):
        raise Problem(401, "INVALID_CODE")
    sid = token_urlsafe(32)
    await cache.set("lens:session:" + sid, role, ex=1800)
    response.set_cookie(
        "lens",
        sid,
        max_age=1800,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return Session(role=role.decode())


async def session(request: Request) -> Session:
    sid = request.cookies.get("lens")
    if not sid:
        raise Problem(401, "UNAUTHORIZED")
    check(request)
    role = await request.app.state.cache.get("lens:session:" + sid)
    if role not in (b"viewer", b"operator"):
        raise Problem(401, "UNAUTHORIZED")
    return Session(role=role.decode())


@router.get("")
async def current(request: Request, response: Response) -> Session:
    response.headers["Cache-Control"] = "no-store"
    return await session(request)


@router.post("/logout")
async def logout(request: Request, response: Response) -> dict[str, bool]:
    check(request)
    await request.app.state.cache.delete(
        "lens:session:" + request.cookies.get("lens", "")
    )
    response.delete_cookie("lens")
    return {"ok": True}
