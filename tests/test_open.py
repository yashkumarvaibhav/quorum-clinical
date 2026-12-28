"""One-command reviewer startup. Real local PostgreSQL, no external service."""

import os
import socket
import sys
from uuid import uuid4

import pytest

from quorum import cli, load
from quorum.store import connect
from tests.test_questions import generate


@pytest.fixture
def local(tmp_path, monkeypatch):
    for name in (
        "DATABASE_URL",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
        "QUORUM_KEY_FILE",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    folder = tmp_path / "input"
    generate(folder, 12)
    site = uuid4()
    monkeypatch.setattr(
        sys, "argv", ["quorum", "--data", str(folder), "--hospital", str(site)]
    )
    return folder, site


def test_open_reuses_only_the_current_verified_files(local, monkeypatch, capsys):
    folder, site = local
    opened = []

    def serve(hospital, listener):
        assert listener.getsockname()[0] == "127.0.0.1"
        opened.append(hospital)
        return 0

    monkeypatch.setattr(cli, "serve", serve)
    assert cli.main() == 0 and not opened
    out = capsys.readouterr().out
    assert out.index("Research question:") < out.index("Research answer: 12")
    sys.argv += ["--open", "--port", "0"]
    with monkeypatch.context() as patch:
        patch.setattr(cli, "load", lambda *_: pytest.fail("unexpected reload"))
        assert cli.main() == 0 and opened == [site]
        out = capsys.readouterr().out
        assert "Reusing" in out and "Research answer: 12" in out
    assert load.previous_answer(folder, site, False) is None
    assert load.previous_answer(folder, uuid4(), True) is None
    # Changed bytes, even with the same length and modification time.
    path = folder / "patients.csv"
    old = path.stat()
    path.write_bytes(path.read_bytes().replace(b"FictionCanary", b"AnotherCanary"))
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
    assert load.previous_answer(folder, site, True) is None
    assert cli.main() == 0
    assert "Reusing" not in capsys.readouterr().out
    generate(folder, 9)
    for _ in range(2):
        assert cli.main() == 0
        out = capsys.readouterr().out
        assert "Research answer: suppressed" in out and "answer: 9" not in out
    with connect() as db:
        assert db.execute(
            "SELECT count(*) FROM quorum_private.loads WHERE hospital=%s", (site,)
        ).fetchone() == (3,)
    path.write_text("PrivateCanary")
    assert cli.main() == 1 and opened == [site] * 4
    err = capsys.readouterr().err
    assert "patients.csv" in err and "PrivateCanary" not in err


def test_port_and_external_settings_fail_before_loading(local, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load", lambda *_: pytest.fail("unexpected load"))
    with socket.create_server(("127.0.0.1", 0)) as busy:
        sys.argv += ["--open", "--port", str(busy.getsockname()[1])]
        assert cli.main() == 1 and "--port 0" in capsys.readouterr().err
    monkeypatch.setenv("QUORUM_API_DATABASE_URL", "PrivateCanary")
    assert cli.main() == 1
    err = capsys.readouterr().err
    assert "Unset" in err and "PrivateCanary" not in err


def test_browser_failure_leaves_an_address(monkeypatch, capsys):
    monkeypatch.setattr(cli.webbrowser, "open", lambda address: False)
    cli.open_browser("http://127.0.0.1:8080/")
    assert "http://127.0.0.1:8080/" in capsys.readouterr().err
