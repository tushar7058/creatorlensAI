import os
import subprocess
import sys
import time
from uuid import uuid4

import pytest
from creatorlens.api.main import app
from creatorlens_core.config import Settings
from fastapi.testclient import TestClient


@pytest.mark.skipif(
    os.getenv("RUN_DELIVERY") != "1", reason="requires isolated database and Redis"
)
def test_delivery(monkeypatch):
    assert str(Settings().database_url).endswith("/lens_phase1_test")
    secret = uuid4().hex
    monkeypatch.setenv("ADMIN_API_KEY", secret)
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6379/14")
    with TestClient(
        app, headers={"X-API-Key": secret, "Idempotency-Key": uuid4().hex}
    ) as client:
        job = client.post(
            "/api/v1/ingestions",
            json={"source": "fixture", "dataset": "demo", "mode": "incremental"},
        ).json()
        children = []
        try:
            for args in [
                [
                    "celery",
                    "-A",
                    "creatorlens_worker.app",
                    "worker",
                    "-P",
                    "solo",
                    "--without-gossip",
                    "--without-mingle",
                ],
                ["creatorlens_worker.app"],
            ]:
                children.append(
                    subprocess.Popen(
                        [sys.executable, "-m", *args], stdout=subprocess.DEVNULL
                    )
                )
            for _ in range(80):
                status = client.get(job["status_url"]).json()
                if status["status"] in ("succeeded", "failed"):
                    break
                time.sleep(0.25)
            assert status["status"] == "succeeded", status
            assert status["counters"]["seen"] == 60
            for _ in range(120):
                status = client.get(job["status_url"]).json()
                if status["enrichment"]["pending"] == 0:
                    break
                time.sleep(0.25)
            assert status["enrichment"] == {
                "mode": "fixture",
                "succeeded": 55,
                "skipped": 5,
                "failed": 0,
                "pending": 0,
            }
            assert status["counters"]["enrichment_failed"] == 0
            path = "/api/v1/discovery/search"
            filters = {
                "topics_any": ["Python for beginners"],
                "languages_any": ["en"],
                "content_types": ["article"],
            }
            body = {"query": "Python", "filters": filters, "top_k": 5}
            hits = client.post(path, json=body).json()["results"]
            assert len(hits) == 1 and hits[0]["display_name"] == "Loop Finch"
            info = client.get("/api/v1/creators/" + hits[0]["creator_id"]).json()
            assert info["topics"] == ["Python for beginners"]
            filters["topics_any"] = ["Python"]
            assert client.post(path, json=body).json()["results"] == []
            assert client.post(path, json={"query": "यात्रा"}).json()["results"]
        finally:
            for child in children:
                child.terminate()
                child.wait(timeout=10)
