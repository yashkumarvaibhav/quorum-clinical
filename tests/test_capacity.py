"""Adversarial tests with private, invented hospital histories."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

from quorum import load
from quorum.plan import BRIEF
from quorum.store import connect, secret
from tests.test_accounts import Client, run
from tests.test_questions import generate


@pytest.fixture(scope="module")
def cluster(tmp_path_factory):
    with pytest.MonkeyPatch.context() as env:
        env.setenv("QUORUM_HOME", str(tmp_path_factory.mktemp("capacity") / "private"))
        for key in (
            "DATABASE_URL",
            "QUORUM_KEY_FILE",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_AUTH_DATABASE_URL",
        ):
            env.delenv(key, raising=False)
        yield


def test_first_key(cluster):
    with ThreadPoolExecutor(10) as pool:
        assert len(set(pool.map(lambda _: secret(), range(40)))) == 1


def visitor(port):
    user = Client(port)
    user.call("/demo", {"role": "researcher"})
    return user


@pytest.mark.parametrize("abort", [True, False])
def test_during_replacement(cluster, tmp_path, monkeypatch, abort):
    site, other = uuid4(), uuid4()
    generate(tmp_path, 30)
    load.load(tmp_path, site)
    load.load(tmp_path, other)
    generate(tmp_path, 60)
    paused, resume = Event(), Event()
    original = load.prepare_groups

    def hold(db, hospital):
        original(db, hospital)
        paused.set()
        assert resume.wait(8)
        if abort:
            raise RuntimeError("interrupted")

    monkeypatch.setattr(load, "prepare_groups", hold)
    with (
        run(site, True) as port,
        run(other, True) as port2,
        ThreadPoolExecutor(1) as pool,
    ):
        clients = [visitor(port), visitor(port2)]
        job = pool.submit(load.load, tmp_path, site)
        assert paused.wait(8)
        try:
            for user in clients:
                assert user.call("/questions", BRIEF)["count"] == 30
        finally:
            resume.set()
        if abort:
            with pytest.raises(RuntimeError, match="interrupted"):
                job.result()
        else:
            assert job.result()[1] == 60
        assert clients[0].call("/questions", BRIEF)["count"] == (30 if abort else 60)
        assert clients[1].call("/questions", BRIEF)["count"] == 30


def test_no_downgrade(cluster, tmp_path):
    generate(tmp_path, 40)
    with connect() as db:
        db.execute("UPDATE quorum_private.installation SET version=version+1")
    try:
        with pytest.raises(ValueError, match="incompatible"):
            load.load(tmp_path, uuid4())
    finally:
        with connect() as db:
            db.execute("UPDATE quorum_private.installation SET version=version-1")
