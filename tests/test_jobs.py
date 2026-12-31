import os
from uuid import uuid4

import pytest
from creatorlens.api.main import app
from fastapi.testclient import TestClient

payload = {"source": "fixture", "dataset": "demo", "mode": "incremental"}


def test_disabled(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test@localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    with TestClient(app) as c:
        assert c.post("/api/v1/ingestions", json=payload).status_code == 401


@pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="requires test db")
def test_jobs(monkeypatch):
    secret = uuid4().hex
    monkeypatch.setenv("ADMIN_API_KEY", secret)
    headers = {"X-API-Key": secret, "Idempotency-Key": uuid4().hex}
    with TestClient(app, headers=headers) as c:
        path = "/api/v1/ingestions"
        assert c.post(path, json=dict(payload, dataset="../")).status_code == 422
        assert c.post(path, content=b"x" * 4097).status_code == 413
        response = c.post(path, json=payload)
        assert response.status_code == 202
        job = response.json()
        assert c.post(path, json=payload).json()["job_id"] == job["job_id"]
        assert c.get(job["status_url"]).status_code == 200
        from sqlalchemy import text

        async def simulate_previous_payload():
            async with app.state.sessions.begin() as db:
                await db.execute(
                    text(
                        "UPDATE ingestion_jobs SET request_hash='previous' WHERE idempotency_key=:key"
                    ),
                    {"key": headers["Idempotency-Key"]},
                )

        c.portal.call(simulate_previous_payload)
        conflict = c.post(path, json=payload)
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        assert c.get(f"{path}/{uuid4()}").status_code == 404
