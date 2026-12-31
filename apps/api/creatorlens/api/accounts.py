import asyncio
from secrets import token_urlsafe
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import text

from .sessions import Problem, Session, establish

router = APIRouter(prefix="/api/v1/auth")


hash_slots = asyncio.Semaphore(2)
hasher = PasswordHasher()
dummy = hasher.hash(token_urlsafe())


class Email(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: EmailStr


class Credentials(Email):
    password: str = Field(min_length=12, max_length=256, repr=False)


@router.post("/register", status_code=201)
async def register(body: Credentials, request: Request, response: Response) -> Session:
    async with hash_slots:
        encoded = await asyncio.to_thread(hasher.hash, body.password)
    async with request.app.state.sessions.begin() as db:
        row = (
            await db.execute(
                text("""INSERT INTO accounts(email,password_hash,verified_at)
        VALUES(:email,:hash,NULL) ON CONFLICT(email) DO NOTHING RETURNING id,epoch"""),
                {"email": body.email.lower(), "hash": encoded},
            )
        ).first()
        if row is None:
            raise Problem(409, "ACCOUNT_EXISTS")
    return await establish(request, response, row.id, row.epoch)


@router.post("/password")
async def password(body: Credentials, request: Request, response: Response) -> Session:

    async with request.app.state.sessions.begin() as db:
        row = (
            await db.execute(
                text(
                    "SELECT id,password_hash,epoch FROM accounts WHERE email=:e AND NOT disabled"
                ),
                {"e": body.email.lower()},
            )
        ).first()
    try:
        async with hash_slots:
            await asyncio.to_thread(
                hasher.verify,
                row.password_hash if row and row.password_hash else dummy,
                body.password,
            )
    except VerificationError:
        raise Problem(401, "INVALID_CREDENTIALS") from None
    if not row or not row.password_hash:
        raise Problem(401, "INVALID_CREDENTIALS")
    return await establish(request, response, row.id, row.epoch)


class Change(Email):
    role: Literal["viewer", "operator", "admin"]
    disabled: bool = False


@router.post("/role")
async def role(body: Change, request: Request) -> dict[str, bool]:
    from .sessions import session

    if (await session(request)).role != "admin":
        raise Problem(403, "FORBIDDEN")
    async with request.app.state.sessions.begin() as db:
        await db.execute(text("SELECT pg_advisory_xact_lock(795523)"))
        if not await db.scalar(
            text(
                "SELECT id FROM accounts WHERE id=:actor AND epoch=:epoch AND role='admin' AND NOT disabled FOR UPDATE"
            ),
            {"actor": request.state.account, "epoch": request.state.epoch},
        ):
            raise Problem(403, "FORBIDDEN")
        if not await db.scalar(
            text("""UPDATE accounts SET role=:role,disabled=:disabled,epoch=epoch+1
        WHERE email=:email AND id<>:actor RETURNING id"""),
            {
                "actor": request.state.account,
                "email": body.email.lower(),
                "role": body.role,
                "disabled": body.disabled,
            },
        ):
            raise Problem(400, "INVALID_TARGET")
    return {"ok": True}
