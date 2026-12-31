import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from creatorlens.api import google as g
from creatorlens.api.sessions import Problem


def test_claims_and_binding():
    claims = {
        "email": "someone@example.com",
        "email_verified": True,
        "sub": "1",
        "nonce": "valid",
    }
    for change in [{"email_verified": False}, {"nonce": "changed"}, {"sub": ""}]:
        with pytest.raises(Problem):
            g.identity(claims | change, "valid")
    cache = AsyncMock()
    cache.getdel.side_effect = ['{"nonce":"n","verifier":"v","account":null}', None]
    with pytest.raises(Problem):
        asyncio.run(g.consume(cache, "state", "other"))
    assert asyncio.run(g.consume(cache, "state", "state")).nonce == "n"
    with pytest.raises(Problem):
        asyncio.run(g.consume(cache, "state", "state"))


def test_collision():
    from unittest.mock import MagicMock

    db = MagicMock()
    db.scalar = AsyncMock(side_effect=[None, None])
    with pytest.raises(Problem):
        asyncio.run(
            g.resolve(db, g.Identity(email="user@example.com", sub=uuid4().hex))
        )
