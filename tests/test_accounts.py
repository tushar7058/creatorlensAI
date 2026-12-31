import asyncio
import os
from uuid import uuid4

import pytest
from creatorlens.api import accounts as a
from creatorlens_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="isolated database")
def test_redeem():
    async def verify():
        engine = create_async_engine(str(Settings().database_url))
        sessions = async_sessionmaker(engine)
        email = uuid4().hex + "@example.com"
        token = await a.challenge(sessions, email, "verify")
        assert token and await a.challenge(sessions, email, "reset") is None

        async def use():
            try:
                await a.redeem(sessions, token, "a secure test password")
                return True
            except a.Problem:
                return False

        assert sum(await asyncio.gather(use(), use())) == 1
        assert await a.challenge(sessions, email, "verify") is None
        token = await a.challenge(sessions, email, "reset")
        async with sessions.begin() as db:
            await db.execute(
                text("UPDATE account_tokens SET expires=now() WHERE email=:email"),
                {"email": email},
            )
        assert not await use()
        token = await a.challenge(sessions, email, "reset")
        assert await use()
        async with sessions.begin() as db:
            row = (
                await db.execute(
                    text("SELECT epoch,password_hash FROM accounts WHERE email=:email"),
                    {"email": email},
                )
            ).one()
            assert row.epoch == 1 and row.password_hash.startswith("$argon2id$")
        await engine.dispose()

    asyncio.run(verify())


def test_generic(monkeypatch):
    from unittest.mock import AsyncMock

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    api = FastAPI()
    api.include_router(a.router)
    api.state.settings = None
    api.state.sessions = None
    monkeypatch.setattr(a, "send", AsyncMock())
    with TestClient(api) as c:
        assert (
            c.post(
                "/api/v1/auth/request/reset", json={"email": "old@example.com"}
            ).json()
            == c.post(
                "/api/v1/auth/request/reset", json={"email": "new@example.com"}
            ).json()
            == {"accepted": True}
        )


@pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="isolated services")
def test_production(monkeypatch):
    from unittest.mock import AsyncMock

    from creatorlens.api.main import app
    from fastapi.testclient import TestClient

    origin = "https://lens.example.com"
    for k, v in {
        "APP_ENV": "production",
        "PUBLIC_ORIGIN": origin,
        "GOOGLE_CLIENT_ID": "client",
        "GOOGLE_CLIENT_SECRET": "secret",
        "MAIL_API_KEY": "key",
        "MAIL_FROM": "mail@example.com",
        "REDIS_URL": "redis://127.0.0.1:6379/12",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    email = uuid4().hex + "@example.com"
    headers = {"Origin": origin, "X-Dashboard": "1"}
    with TestClient(
        app, base_url=origin, headers=headers, client=(uuid4().hex, 1234)
    ) as c:
        assert c.get("/api/v1/health/ready").status_code == 200
        path = "/api/v1/auth"
        assert c.post("/api/v1/session").status_code == 403
        assert (
            c.get(
                "/api/v1/admin/evaluations/latest", headers={"X-API-Key": "invalid"}
            ).status_code
            == 401
        )
        assert (
            c.post(
                path + "/password", headers={"Origin": "https://other.example.com"}
            ).status_code
            == 403
        )
        token = c.portal.call(a.challenge, app.state.sessions, email, "verify")
        body = {"password": "secure password here", "email": email}
        assert (
            c.post(
                path + "/complete", json={"token": token, "password": body["password"]}
            ).status_code
            == 200
        )
        assert c.post(path + "/password", json=body).json()["role"] == "viewer"
        assert c.post("/api/v1/ingestions").status_code == 403
        assert (
            c.post(path + "/role", json={"email": email, "role": "admin"}).status_code
            == 403
        )

        async def elevate():
            async with app.state.sessions.begin() as db:
                await db.execute(
                    text(
                        "UPDATE accounts SET role='admin',epoch=epoch+1 WHERE email=:e"
                    ),
                    {"e": email},
                )

        c.portal.call(elevate)
        assert c.get("/api/v1/session").status_code == 401
        assert c.post(path + "/password", json=body).json()["role"] == "admin"
        assert c.get("/api/v1/session").json()["role"] == "admin"
        assert c.post("/api/v1/session/logout").status_code == 200
        assert c.get("/api/v1/session").status_code == 401

        monkeypatch.setattr(app.state.cache, "eval", AsyncMock(side_effect=OSError()))
        assert c.post(path + "/password", json=body).status_code == 503
        monkeypatch.setattr(app.state.cache, "eval", AsyncMock(return_value=21))
        assert c.post(path + "/password", json=body).status_code == 429
