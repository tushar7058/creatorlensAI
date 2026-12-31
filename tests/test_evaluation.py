import pytest
from creatorlens.evaluation import labels, score


def test_labels():
    assert len(labels()) == 20


def test_metrics():
    grades = {"x": 2, "y": 1, "denied": 2}
    result = score(["y", "x"], grades, {"x", "y"})
    assert result.precision5 == 0.4 and result.recall5 == 1 and result.mrr == 1
    assert result.ndcg10 == pytest.approx(0.79670758)
    missing = score(["x"], {"denied": 2}, {"x"})
    assert missing.recall5 is None and missing.ndcg10 is None and missing.false_positive
    assert score([], {}, set()).mrr == 0
    with pytest.raises(ValueError):
        score(["denied"], grades, {"x"})


def test_fail_closed(tmp_path):
    from creatorlens.evaluation import atomic, verify

    for observed in [
        ("changed", "a", True, True),
        ("a", "a", False, True),
        ("a", "a", True, False),
    ]:
        with pytest.raises(ValueError):
            verify(*observed)
    target = tmp_path / "file"
    target.write_text("previous")
    from unittest.mock import patch

    with patch("os.replace", side_effect=OSError), pytest.raises(OSError):
        atomic(target, "partial")
    assert target.read_text() == "previous"


def test_endpoint(tmp_path, monkeypatch):
    from uuid import uuid4

    from creatorlens.api import reports
    from creatorlens.api.main import app
    from fastapi.testclient import TestClient

    secret = uuid4().hex
    monkeypatch.setenv("ADMIN_API_KEY", secret)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    monkeypatch.setattr(reports, "LATEST", tmp_path / "latest")
    with TestClient(app) as c:
        url = "/api/v1/admin/evaluations/latest"
        assert c.get(url).status_code == 401
        c.headers["X-API-Key"] = secret
        assert c.get(url).status_code == 404
        reports.LATEST.write_text("{}")
        assert c.get(url).status_code == 503


def test_recorded_report():
    from pathlib import Path

    from creatorlens.evaluation import Report

    report = Report.model_validate_json(Path("docs/demo/report.json").read_bytes())
    data = report.model_dump()
    data["timings"] = (report.timings[0],) * 3
    with pytest.raises(ValueError):
        Report.model_validate(data)
