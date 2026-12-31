"""Google OIDC with a browser-bound single-use authorization transaction."""

import base64
import hashlib
import json
from secrets import compare_digest, token_urlsafe
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import httpx
import jwt
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .sessions import Problem, establish, session

router = APIRouter(prefix="/api/v1/auth/google")
ISSUER = "https://accounts.google.com"
CALLBACK = "/api/v1/auth/google/callback"


class Flow(BaseModel):
    nonce: str
    verifier: str
    account: UUID | None


class Identity(BaseModel):
    email: EmailStr
    sub: str = Field(min_length=1, max_length=255)


def identity(claims: dict[str, Any], nonce: str) -> Identity:
    if claims.get("email_verified") is not True or claims.get("nonce") != nonce:
        raise Problem(401, "INVALID_IDENTITY")
    try:
        return Identity.model_validate(claims)
    except ValueError:
        raise Problem(401, "INVALID_IDENTITY") from None


async def consume(cache: Redis, state: str, binding: str) -> Flow:
    if not state or not compare_digest(state.encode(), binding.encode()):
        raise Problem(401, "INVALID_STATE")
    data = await cache.getdel("lens:flow:" + state)
    if not data:
        raise Problem(401, "INVALID_STATE")
    return Flow.model_validate_json(data)


@router.post("/start")
async def start(
    request: Request, response: Response, link: bool = False
) -> dict[str, str]:
    s = request.app.state.settings
    account = None
    if link:
        await session(request)
        account = request.state.account
    flow = Flow(nonce=token_urlsafe(), verifier=token_urlsafe(48), account=account)
    state = token_urlsafe()
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(flow.verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    await request.app.state.cache.set(
        "lens:flow:" + state, flow.model_dump_json(), ex=300
    )
    response.set_cookie(
        "lens_flow", state, httponly=True, secure=True, samesite="lax", max_age=300
    )
    params = urlencode(
        {
            "client_id": s.google_client_id,
            "redirect_uri": s.public_origin + CALLBACK,
            "response_type": "code",
            "scope": "openid email",
            "nonce": flow.nonce,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    return {"url": ISSUER + "/o/oauth2/v2/auth?" + params}


async def exchange(request: Request, code: str, flow: Flow) -> Identity:
    s = request.app.state.settings
    try:
        async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
            res = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": s.google_client_id,
                    "client_secret": s.google_client_secret.get_secret_value(),
                    "redirect_uri": s.public_origin + CALLBACK,
                    "grant_type": "authorization_code",
                    "code_verifier": flow.verifier,
                },
            )
            res.raise_for_status()
            token = res.json()["id_token"]
            kid = jwt.get_unverified_header(token)["kid"]
            keys = await client.get("https://www.googleapis.com/oauth2/v3/certs")
            keys.raise_for_status()
            key = next(
                k for k in keys.json()["keys"] if k["kid"] == kid and k["kty"] == "RSA"
            )
            claims = jwt.decode(
                token,
                jwt.PyJWK.from_dict(key).key,
                algorithms=["RS256"],
                issuer=[ISSUER, "accounts.google.com"],
                audience=s.google_client_id,
                options={"require": ["exp", "iat", "sub", "aud", "iss"]},
            )
            if claims.get("azp", s.google_client_id) != s.google_client_id:
                raise Problem(401, "INVALID_IDENTITY")
            return identity(claims, flow.nonce)
    except (
        StopIteration,
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        jwt.PyJWTError,
    ):
        raise Problem(401, "INVALID_IDENTITY") from None


async def resolve(db: AsyncSession, user: Identity) -> UUID:
    args = {"issuer": ISSUER, "sub": user.sub, "email": user.email.lower()}
    existing = await db.scalar(
        text(
            "SELECT account_id FROM account_identities WHERE issuer=:issuer AND subject=:sub"
        ),
        args,
    )
    if existing:
        return UUID(str(existing))
    account = await db.scalar(
        text(
            "INSERT INTO accounts(email) VALUES(:email) ON CONFLICT DO NOTHING RETURNING id"
        ),
        args,
    )
    if not account:
        raise Problem(409, "LINK_REQUIRED")
    await db.execute(
        text("INSERT INTO account_identities VALUES(:issuer,:sub,:account)"),
        {**args, "account": account},
    )
    return UUID(str(account))


@router.get("/callback")
async def callback(request: Request, state: str, code: str) -> RedirectResponse:
    cache = request.app.state.cache
    flow = await consume(cache, state, request.cookies.get("lens_flow", ""))
    user = await exchange(request, code, flow)
    response = RedirectResponse(
        "/",
        303,
        headers={"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"},
    )
    response.delete_cookie("lens_flow")
    if flow.account:
        token = token_urlsafe()
        await cache.set(
            "lens:link:" + token,
            json.dumps({"account": str(flow.account), "sub": user.sub}),
            ex=180,
        )
        response.set_cookie(
            "lens_link", token, max_age=180, httponly=True, secure=True, samesite="lax"
        )
        response.headers["location"] = "/#confirm-link"
    else:
        async with request.app.state.sessions.begin() as db:
            account = await resolve(db, user)
            epoch = await db.scalar(
                text("SELECT epoch FROM accounts WHERE id=:id"), {"id": account}
            )
        await establish(request, response, account, epoch)
    return response


@router.post("/confirm")
async def confirm(request: Request, response: Response) -> dict[str, bool]:
    await session(request)
    data = json.loads(
        await request.app.state.cache.getdel(
            "lens:link:" + request.cookies.get("lens_link", "")
        )
        or "{}"
    )
    if data.get("account") != str(request.state.account):
        raise Problem(403, "INVALID_LINK")
    async with request.app.state.sessions.begin() as db:
        if not await db.scalar(
            text(
                "SELECT id FROM accounts WHERE id=:id AND epoch=:epoch AND NOT disabled FOR UPDATE"
            ),
            {"id": request.state.account, "epoch": request.state.epoch},
        ):
            raise Problem(403, "INVALID_LINK")
        linked = await db.scalar(
            text(
                "INSERT INTO account_identities VALUES(:issuer,:sub,:account) ON CONFLICT DO NOTHING RETURNING account_id"
            ),
            {"issuer": ISSUER, "sub": data["sub"], "account": request.state.account},
        )
        if not linked:
            raise Problem(409, "IDENTITY_IN_USE")
        epoch = await db.scalar(
            text("UPDATE accounts SET epoch=epoch+1 WHERE id=:id RETURNING epoch"),
            {"id": linked},
        )
    await establish(request, response, linked, epoch)
    response.delete_cookie("lens_link")
    return {"ok": True}
