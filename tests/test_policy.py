from creatorlens_db.repository import Grant, permitted


def test_policy():
    yes = Grant(allowed=True, basis="synthetic_demo")
    no = Grant(allowed=False, basis="synthetic_demo")
    assert permitted(yes, None)
    for bad in [
        no,
        yes.model_copy(update={"revoked": True}),
        Grant(allowed=True, basis="unknown"),
    ]:
        assert not permitted(bad, yes)
        assert not permitted(yes, bad)
    assert not permitted(None, yes)
