import pytest
from creatorlens_db.ingest import Article, digest, load_demo
from pydantic import ValidationError


def test_normalize():
    data = load_demo().content[0]
    original = Article.model_validate(data)
    assert digest(original) == digest(
        Article.model_validate(dict(data, text=data["text"] + " "))
    )
    assert digest(original) != digest(original.model_copy(update={"text": "changed"}))
    for change in [
        {"text": " "},
        {"published_at": "yesterday"},
        {"text": "x" * 50001},
        {"source_uri": "file:///tmp"},
    ]:
        with pytest.raises(ValidationError):
            Article.model_validate(dict(data, **change))
