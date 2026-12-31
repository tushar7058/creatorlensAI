import json
from pathlib import Path


def test_demo():
    data = json.loads(Path("fixtures/demo/manifest.json").read_text())
    ids = {c["external_creator_id"] for c in data["creators"]}
    assert len(ids) == len(data["creators"]) == 12
    assert (
        len({c["external_content_id"] for c in data["content"]})
        == len(data["content"])
        == 60
    )
    for key in ids:
        assert sum(c["external_creator_id"] == key for c in data["content"]) == 5
        assert (
            len(
                {
                    p["purpose"]
                    for p in data["policies"]
                    if p["external_creator_id"] == key
                }
            )
            == 4
        )
    assert any(not p["allowed"] for p in data["policies"])
