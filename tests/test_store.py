import os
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


def _share(path):
    if os.name == "nt":
        import subprocess

        subprocess.run(
            ["icacls", str(path), "/grant", "*S-1-1-0:R"],
            check=True,
            capture_output=True,
        )
    else:
        path.chmod(path.stat().st_mode | 0o044)


def test_private_storage(tmp_path, monkeypatch):
    from quorum.store import home

    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "private"))
    monkeypatch.delenv("QUORUM_KEY_FILE", raising=False)
    root = home()
    assert secret() == secret() and len(secret()) == 32
    key = root / "identity.key"
    _share(key)
    with pytest.raises(PermissionError):
        secret()
    monkeypatch.setenv("QUORUM_KEY_FILE", str(key))
    with pytest.raises(PermissionError):
        secret()
    _share(root)
    with pytest.raises(PermissionError):
        home()


def test_local_transport(tmp_path, monkeypatch):
    from quorum.store import home

    monkeypatch.delenv("DATABASE_URL", raising=False)
    other = secrets.token_urlsafe()
    monkeypatch.setenv("PGPASSWORD", other)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / ("a" * 48) / "private storage"))
    with connect() as db:
        assert os.environ["PGPASSWORD"] == other
        if os.name == "nt":
            import psycopg

            from quorum.windows import PASSFILE, private

            assert db.info.host == "127.0.0.1"
            private(home() / PASSFILE)
            assert db.info.get_parameters()["require_auth"] == "scram-sha-256"
            with pytest.raises(psycopg.OperationalError):
                psycopg.connect(
                    db.info.dsn, password=secrets.token_urlsafe(), connect_timeout=3
                )
        else:
            from pathlib import Path

            directory = Path(db.info.host)
            assert directory.is_dir()
            assert not (directory.stat().st_mode & 0o077) or not (
                directory.parent.stat().st_mode & 0o077
            )
            assert db.execute("SHOW listen_addresses").fetchone() == ("",)
