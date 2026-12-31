from pathlib import Path

import pytest
from creatorlens.api.main import app
from fastapi.testclient import TestClient


@pytest.mark.skipif(
    not Path("apps/web/dist/index.html").exists(), reason="build web first"
)
def test_direct_routes(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    with TestClient(app) as c:
        for path in ["/", "/jobs", "/evaluation", "/creator/abc"]:
            assert "CreatorLens" in c.get(path).text
        assert c.get("/api/v1/missing").status_code == 404
    for file in Path("apps/web/dist/assets").glob("*.js"):
        assert "ADMIN_API_KEY" not in file.read_text()
