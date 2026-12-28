"""The server is Linux-only. Exercise publication failures without filling the host."""

import errno
import secrets
import sqlite3
import sys
import tarfile
from contextlib import closing

import pytest

from server import recovery

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux server only")


def test_rotation_full_disk_and_incomplete_pair(tmp_path, monkeypatch):
    root = tmp_path / "backups"
    source = tmp_path / "source"
    source.mkdir()
    (source / "pg").mkdir()
    (source / recovery.KEY).write_bytes(secrets.token_bytes(32))
    (source / "public.version").write_text("loaded-v1")
    domain = tmp_path / "domain"
    domain.write_text("tour.test")
    usage = tmp_path / "usage.sqlite"
    with closing(sqlite3.connect(usage)) as db:
        db.execute("CREATE TABLE hits(tag,seq,at)")
    # The Docker drill exercises the real manifest verifier.
    monkeypatch.setattr(recovery, "verify_pg", lambda _: None)

    def save():
        recovery.pack(source, usage, domain, root)

    save()
    oldest = next(root.iterdir())
    for _ in range(7):
        save()
    complete = sorted(root.iterdir())
    assert len(complete) == 7 and not oldest.exists()

    def full(*_):
        raise OSError(errno.ENOSPC, "out of space")

    with monkeypatch.context() as patch:
        patch.setattr(recovery, "sync", full)
        with pytest.raises(OSError, match="out of space"):
            save()
    assert sorted(root.iterdir()) == complete
    pair = complete[-1]
    recovery.read_pair(pair)
    with tarfile.open(pair / recovery.DATA) as archive:
        assert set(archive.getnames()) == {
            "domain",
            "public.version",
            "pg",
            "usage.sqlite",
        }
    key = pair / recovery.KEY
    key.chmod(0o644)
    with pytest.raises(ValueError):
        recovery.read_pair(pair)
    key.chmod(0o600)
    key.write_bytes(secrets.token_bytes(64))
    with pytest.raises(ValueError):
        recovery.read_pair(pair)
    key.unlink()
    with pytest.raises(FileNotFoundError):
        recovery.read_pair(pair)
