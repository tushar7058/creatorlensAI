from secrets import token_urlsafe
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel


class Problem(Exception):
    def __init__(self, status: int, code: str) -> None:
        self.status = status
        self.code = code


Role = Literal["viewer", "operator", "admin"]


class Session(BaseModel):
    mode: Literal["fixture", "live"] = "fixture"
    role: Role


router = APIRouter(prefix="/api/v1/session")


def check(request: Request) -> None:
    host = request.headers.get("host", "")
    if host not in request.app.state.hosts:
        raise Problem(403, "INVALID_HOST")
    origin = (
        getattr(getattr(request.app.state, "settings", None), "public_origin", "")
        or f"{request.url.scheme}://{host}"
    )
    if request.method == "POST" and (
        request.headers.get("origin") != origin
        or request.headers.get("x-dashboard") != "1"
    ):
        raise Problem(403, "INVALID_ORIGIN")


def prefix(request: Request) -> str:
    return f"lens:password:{request.app.state.settings.app_env}:"


async def session(request: Request) -> Session:
    sid = request.cookies.get("lens")
    if not sid:
        raise Problem(401, "UNAUTHORIZED")
    check(request)
    from sqlalchemy import text

    saved = await request.app.state.cache.get(prefix(request) + sid)
    if not saved:
        raise Problem(401, "UNAUTHORIZED")
    try:
        account, epoch = saved.decode().split(":")
        request.state.account = UUID(account)
        request.state.epoch = int(epoch)
    except ValueError:
        raise Problem(401, "UNAUTHORIZED") from None
    async with request.app.state.sessions.begin() as db:
        current_role = await db.scalar(
            text(
                "SELECT role FROM accounts WHERE id=:id AND epoch=:epoch AND NOT disabled"
            ),
            {"id": request.state.account, "epoch": request.state.epoch},
        )
    if current_role not in ("admin", "viewer", "operator"):
        raise Problem(401, "UNAUTHORIZED")
    return Session(role=current_role, mode=request.app.state.settings.model_mode)


@router.get("")
async def current(request: Request, response: Response) -> Session:
    response.headers["Cache-Control"] = "no-store"
    return await session(request)


@router.post("/logout")
async def logout(request: Request, response: Response) -> dict[str, bool]:
    check(request)
    await request.app.state.cache.delete(
        prefix(request) + request.cookies.get("lens", "")
    )
    response.delete_cookie("lens")
    return {"ok": True}


async def establish(
    request: Request, response: Response, account: UUID, epoch: int
) -> Session:
    from sqlalchemy import text

    async with request.app.state.sessions.begin() as db:
        role = await db.scalar(
            text(
                "SELECT role FROM accounts WHERE id=:id AND epoch=:epoch AND NOT disabled"
            ),
            {"id": account, "epoch": epoch},
        )
    if not role:
        raise Problem(401, "UNAUTHORIZED")
    sid = token_urlsafe(32)
    cache = request.app.state.cache
    await cache.delete(prefix(request) + request.cookies.get("lens", ""))
    await cache.set(prefix(request) + sid, f"{account}:{epoch}", ex=1800)
    response.set_cookie(
        "lens",
        sid,
        max_age=1800,
        secure=request.app.state.settings.app_env == "production"
        or request.url.scheme == "https",
        httponly=True,
        samesite="strict",
    )
    return Session(role=role, mode=request.app.state.settings.model_mode)


@router.get("/options")
async def options(request: Request) -> dict[str, bool]:
    return {
        "production": request.app.state.settings.app_env == "production",
        "youtube": bool(request.app.state.settings.youtube_api_key),
    }
