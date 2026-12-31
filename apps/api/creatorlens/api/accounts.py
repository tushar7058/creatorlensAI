import asyncio
from hashlib import sha256
from secrets import token_urlsafe
from typing import Literal

import httpx
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from creatorlens_core.config import Settings
from fastapi import APIRouter, BackgroundTasks, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .sessions import Problem, Session

router = APIRouter(prefix="/api/v1/auth")
Sessions = async_sessionmaker[AsyncSession]
Purpose = Literal["verify", "reset"]
hash_slots = asyncio.Semaphore(2)
hasher = PasswordHasher()
dummy = hasher.hash(token_urlsafe())


class Email(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: EmailStr


class Credentials(Email):
    password: str = Field(min_length=12, max_length=256, repr=False)


class Complete(BaseModel):
    token: str = Field(min_length=40, max_length=64, repr=False)
    password: str = Field(min_length=12, max_length=256, repr=False)


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


async def challenge(sessions: Sessions, email: str, purpose: Purpose) -> str | None:
    async with sessions.begin() as db:
        existing = await db.scalar(
            text("SELECT id FROM accounts WHERE email=:email"), {"email": email}
        )
        if (existing is None) != (purpose == "verify"):
            return None
        token = token_urlsafe(32)
        await db.execute(
            text("""INSERT INTO account_tokens VALUES(:email,:purpose,:digest,now()+interval '15 minutes')
        ON CONFLICT(email) DO UPDATE SET purpose=excluded.purpose,digest=excluded.digest,expires=excluded.expires"""),
            {"email": email, "purpose": purpose, "digest": digest(token)},
        )
        return token


async def redeem(sessions: Sessions, token: str, password: str) -> None:
    async with hash_slots:
        encoded = await asyncio.to_thread(hasher.hash, password)
    async with sessions.begin() as db:
        row = (
            await db.execute(
                text(
                    "DELETE FROM account_tokens WHERE digest=:d AND expires>now() RETURNING email,purpose"
                ),
                {"d": digest(token)},
            )
        ).first()
        if not row:
            raise Problem(400, "INVALID_TOKEN")
        sql = (
            "INSERT INTO accounts(email,password_hash) VALUES(:email,:pw) ON CONFLICT DO NOTHING RETURNING id"
            if row.purpose == "verify"
            else "UPDATE accounts SET password_hash=:pw,epoch=epoch+1 WHERE email=:email AND NOT disabled RETURNING id"
        )
        if not await db.scalar(text(sql), {"email": row.email, "pw": encoded}):
            raise Problem(400, "INVALID_TOKEN")


async def deliver(s: Settings, email: str, token: str) -> None:
    if not s.mail_api_key:
        raise Problem(503, "MAIL_UNAVAILABLE")
    try:
        async with httpx.AsyncClient(timeout=8, trust_env=False) as client:
            result = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": "Bearer " + s.mail_api_key.get_secret_value()
                },
                json={
                    "from": s.mail_from,
                    "to": [email],
                    "subject": "Set your CreatorLens password",
                    "text": f"Open this link in the next 15 minutes to confirm your address and set your password. Ignore this if you did not request it.\n{s.public_origin}/#token={token}",
                },
            )
            if not result.is_success:
                raise Problem(503, "MAIL_UNAVAILABLE")
    except httpx.HTTPError:
        raise Problem(503, "MAIL_UNAVAILABLE") from None


async def send(sessions: Sessions, s: Settings, email: str, purpose: Purpose) -> None:
    token = await challenge(sessions, email, purpose)
    if token:
        try:
            await deliver(s, email, token)
        except Problem:
            import logging

            logging.getLogger(__name__).warning("account mail unavailable")


@router.post("/request/{purpose}", status_code=202)
async def request_email(
    purpose: Purpose, body: Email, request: Request, tasks: BackgroundTasks
) -> dict[str, bool]:
    tasks.add_task(
        send,
        request.app.state.sessions,
        request.app.state.settings,
        body.email.lower(),
        purpose,
    )
    return {"accepted": True}


@router.post("/complete")
async def complete(body: Complete, request: Request) -> dict[str, bool]:
    await redeem(request.app.state.sessions, body.token, body.password)
    return {"ok": True}


@router.post("/password")
async def password(body: Credentials, request: Request, response: Response) -> Session:
    from .sessions import establish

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
