import secrets
from uuid import uuid4

import pytest

from quorum.store import connect, initialize, link, secret


def test_linkage(tmp_path, monkeypatch):
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "private"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QUORUM_KEY_FILE", raising=False)
    a, b = uuid4(), uuid4()
    key = secret()

    def run(site, k):
        with connect() as db:
            initialize(db, site, k)
            return link(db, site, k, ["synthetic-person"])

    one = run(a, key)
    assert one == run(a, secret())
    assert one != run(b, key)
    with pytest.raises(ValueError, match="wrong identity"):
        run(a, secrets.token_bytes(32))
