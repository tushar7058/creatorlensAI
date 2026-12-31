import os
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from creatorlens.api.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text

AUTH = "/api/v1/auth/"
REGISTER = AUTH + "register"
LOGIN = AUTH + "password"
SESSION = "/api/v1/session"


@pytest.fixture(params=["local", "production"])
def browser(monkeypatch, request):
    if os.getenv("RUN_INGESTION") != "1":
        pytest.skip("isolated services")
    prod = request.param == "production"
    origin = "https://lens.example.com" if prod else "http://localhost:5173"
    for k, v in {
        "APP_ENV": request.param,
        "PUBLIC_ORIGIN": origin if prod else "",
        "REDIS_URL": "redis://127.0.0.1:6379/12",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    return TestClient(
        app,
        base_url=origin,
        headers={"Origin": origin, "X-Dashboard": "1"},
        client=(uuid4().hex, 1234),
    )


def credentials():
    return {"email": uuid4().hex + "@example.com", "password": uuid4().hex}


async def update(email, role="viewer", disabled=False):
    async with app.state.sessions.begin() as db:
        await db.execute(
            text(
                "UPDATE accounts SET role=:r,disabled=:d,epoch=epoch+1 WHERE email=:e"
            ),
            {"e": email, "r": role, "d": disabled},
        )


def test_signup(browser):
    body = credentials()
    with browser as c:
        assert c.post(LOGIN, json=body).status_code == 401
        assert c.post(REGISTER, json=body | {"role": "admin"}).status_code == 422
        assert c.post(REGISTER, json=body).json()["role"] == "viewer"
        assert c.get(SESSION).json()["role"] == "viewer"
        assert (
            c.post(
                REGISTER,
                json=body | {"email": body["email"].upper(), "password": uuid4().hex},
            ).status_code
            == 409
        )
        assert c.post(LOGIN, json=body | {"password": uuid4().hex}).status_code == 401
        assert c.post(LOGIN, json=body).status_code == 200
        c.portal.call(update, body["email"], "viewer", True)
        assert c.get(SESSION).status_code == 401
        assert c.post(LOGIN, json=body).status_code == 401


def test_duplicate(browser):
    body = credentials()
    with browser as c, ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(lambda _: c.post(REGISTER, json=body).status_code, range(2))
        ) == [201, 409]


def test_sessions(browser, monkeypatch):
    body = credentials()
    with browser as c:
        assert c.get("/api/v1/health/ready").status_code == 200
        assert (
            c.post(
                REGISTER, json=body, headers={"Origin": "https://other.example"}
            ).status_code
            == 403
        )
        assert (
            c.post(REGISTER, json=body, headers={"X-Dashboard": ""}).status_code == 403
        )
        result = c.post(REGISTER, json=body)
        assert ("Secure" in result.headers["set-cookie"]) == (
            c.base_url.scheme == "https"
        )
        old = c.cookies["lens"]
        assert c.post("/api/v1/ingestions").status_code == 403
        assert (
            c.post(
                AUTH + "role", json={"email": body["email"], "role": "admin"}
            ).status_code
            == 403
        )
        assert c.post(LOGIN, json=body).status_code == 200
        assert old != c.cookies["lens"]
        assert c.get(SESSION, headers={"Cookie": "lens=" + old}).status_code == 401
        c.portal.call(update, body["email"], "admin")
        assert c.get(SESSION).status_code == 401
    with browser as c:
        assert c.post(LOGIN, json=body).json()["role"] == "admin"
        old = c.cookies["lens"]
        assert c.post(SESSION + "/logout", json={}).status_code == 200
        assert c.get(SESSION, headers={"Cookie": "lens=" + old}).status_code == 401
        monkeypatch.setattr(app.state.cache, "eval", AsyncMock(side_effect=OSError()))
        assert c.post(LOGIN, json=body).status_code == 503
        monkeypatch.setattr(app.state.cache, "eval", AsyncMock(return_value=21))
        assert c.post(LOGIN, json=body).status_code == 429


def test_retired(browser):
    with browser as c:
        assert c.post(SESSION, headers={"X-Login-Code": uuid4().hex}).status_code == 405
        for path in (
            "request/verify",
            "request/reset",
            "complete",
            "google/start",
            "google/confirm",
        ):
            assert c.post(AUTH + path, json={}).status_code == 404
        assert c.get(AUTH + "google/callback").status_code == 404
        assert c.get(SESSION).status_code == 401
