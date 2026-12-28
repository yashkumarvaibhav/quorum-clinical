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


def test_signed_support_oracle(cluster, tmp_path):
    from itertools import combinations
    from random import Random
    from uuid import UUID

    site = uuid4()
    generate(tmp_path, 40)
    load.load(tmp_path, site)
    rng = Random(583)
    people = [UUID(int=i) for i in range(90)]

    def unsafe(candidate, history):
        for a, b in combinations(set(history) - {candidate}, 2):
            for left, right, minus in (
                (a, b, candidate),
                (a, candidate, b),
                (candidate, b, a),
            ):
                # Both positives always survive. Else exactly one positive
                # must be cancelled by the negative membership.
                if 0 < len((left & right) | ((left ^ right) ^ minus)) < 10:
                    return True
        return False

    with connect() as db, db.transaction(force_rollback=True):
        db.execute("DELETE FROM quorum_private.decisions WHERE hospital=%s", (site,))
        db.execute("DELETE FROM quorum_private.releases WHERE hospital=%s", (site,))
        results = set()
        for i in range(56):
            db.execute(
                "DELETE FROM quorum_private.background WHERE hospital=%s", (site,)
            )
            a, b = [
                frozenset(rng.sample(people, rng.randint(10, 33))) for _ in range(2)
            ]
            c = (a | b) ^ frozenset(rng.sample(people, i % 12))
            candidate, *history = (a, b, c) if i % 3 == 0 else (c, a, b)
            history.extend(
                [
                    candidate,
                    history[0],
                    frozenset(rng.sample(people, 10)),
                    frozenset(rng.sample(people, 3)),
                ]
            )
            with db.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO quorum_private.background(hospital,members) VALUES(%s,%s)",
                    [(site, sorted(g)) for g in history],
                )
            expected = unsafe(candidate, history)
            results.add(expected)
            assert db.execute(
                "SELECT quorum_private.small_combination(%s,%s)",
                (site, sorted(candidate)),
            ).fetchone() == (expected,)
        assert results == {False, True}


def test_burst_keeps_every_actor_and_denies_bad_sessions(cluster, tmp_path):
    from threading import Barrier

    generate(tmp_path, 40)
    site, other = uuid4(), uuid4()
    for hospital in (site, other):
        load.load(tmp_path, hospital)
    with run(site, True) as port, run(other, True) as second:
        users = [visitor(port) for _ in range(60)]
        users[0].call("/demo", {"role": "officer"})
        users[1].cookie = visitor(second).cookie
        previous = users[2].cookie
        users[2].call("/logout", {})
        users[2].cookie = previous
        gate = Barrier(len(users))

        def submit(i):
            gate.wait(timeout=10)
            result = users[i].call(
                "/questions", BRIEF, 403 if i == 0 else 401 if i <= 2 else 200
            )
            assert result.get("count") == (None if i <= 2 else 40)

        with ThreadPoolExecutor(60) as pool:
            list(pool.map(submit, range(len(users))))
        with connect() as db:
            assert db.execute(
                "SELECT count(*) FROM quorum_private.decisions WHERE hospital=%s AND source='api' AND actor IS NOT NULL",
                (site,),
            ).fetchone() == (57,)


def test_throttled_address_holds_no_database_lock(cluster, tmp_path):
    import secrets

    from quorum.access import reader, reader_url
    from quorum.accounts import bootstrap

    site = uuid4()
    generate(tmp_path, 40)
    load.load(tmp_path, site)
    password = secrets.token_urlsafe(20)
    bootstrap(site, "owner@example.test", password)

    def attempt():
        with reader(reader_url(), site, "auth") as db:
            return db.execute(
                "select * from quorum_api.attempt('absent@example.test')"
            ).fetchone()

    for _ in range(5):
        assert attempt() == (True, b"")
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: attempt(), range(8)))
        assert replies.count((False, b"")) == 1
        assert replies.count((False, None)) == 7
    with run(site) as port:
        assert (
            Client(port).call(
                "/login", {"email": "owner@example.test", "password": password}
            )["status"]
            == "signed in"
        )


def test_health_version_and_redacted_failures(cluster, tmp_path, monkeypatch, capsys):
    from quorum import api
    from quorum.store import SCHEMA_VERSION

    site = uuid4()
    generate(tmp_path, 40)
    load.load(tmp_path, site)
    with run(site, True) as port:
        user = visitor(port)
        ready = user.call("/health")
        assert (
            ready["status"] == "ready"
            and ready["schema"] == SCHEMA_VERSION
            and ready["cleanup"]
        )
        with connect() as db:
            db.execute("UPDATE quorum_private.installation SET version=version+1")
        try:
            assert user.call("/health", status=503)["schema"] == SCHEMA_VERSION + 1
            assert "count" not in user.call("/questions", BRIEF, 503)
        finally:
            with connect() as db:
                db.execute("UPDATE quorum_private.installation SET version=version-1")

        def fail(*args):
            raise RuntimeError("private-canary")

        with monkeypatch.context() as patch:
            patch.setattr(api, "manual", fail)
            assert "private-canary" not in str(
                user.call("/questions?extra=path-canary", BRIEF, 500)
            )
        assert user.call("/questions", BRIEF)["count"] == 40
        assert user.call("/health/live") == {"status": "alive"}
        log = capsys.readouterr().err
        assert "unexpected" in log and "database" in log
        for marker in (
            "private-canary",
            "path-canary",
            "metformin",
            user.cookie.split("=")[-1],
            "researcher",
            str(site),
        ):
            assert marker not in log


def test_database_unreachable_at_start(monkeypatch, tmp_path):
    from quorum import api

    monkeypatch.setattr(
        api, "reader_url", lambda: f"host={tmp_path}/absent dbname=unreachable"
    )
    with run(uuid4(), True) as port:
        browser = Client(port)
        assert browser.call("/health/live") == {"status": "alive"}
        assert browser.call("/health", status=503)["database"] == "unavailable"
        assert "count" not in browser.call("/questions", BRIEF, 503)
