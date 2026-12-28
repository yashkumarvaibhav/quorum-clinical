"""The public visitor database is separate from every operator-loaded site."""

import csv
import secrets

import psycopg
import pytest

from quorum.access import reader, reader_url
from quorum.check import reference
from quorum.exhibit import QUESTIONS, SITE, prepare
from quorum.invented import SIZE, generate
from quorum.store import connect


@pytest.fixture(scope="module")
def exhibition(tmp_path_factory):
    with pytest.MonkeyPatch.context() as env:
        for key in (
            "DATABASE_URL",
            "QUORUM_KEY_FILE",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_AUTH_DATABASE_URL",
        ):
            env.delenv(key, raising=False)
        env.setenv("QUORUM_HOME", str(tmp_path_factory.mktemp("exhibition") / "home"))
        prepare()
        yield reader_url()


def test_generated_alone(tmp_path):
    a, b = tmp_path / "one", tmp_path / "two"
    for folder in a, b:
        generate(folder)
    for path in a.glob("*.csv"):
        assert path.read_bytes() == (b / path.name).read_bytes()
    with (a / "patients.csv").open() as f:
        rows = list(csv.DictReader(f))
        assert len({row["Id"] for row in rows}) == len(rows) == SIZE
        assert all(not row["SSN"] and not row["FIRST"] for row in rows)
    assert reference(a) == 201
    with pytest.raises(FileExistsError):
        generate(a)


def test_foreign_home_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", "invalid")
    with pytest.raises(ValueError, match="dedicated"):
        prepare()
    monkeypatch.delenv("DATABASE_URL")
    (tmp_path / "unrelated").touch()
    with pytest.raises(ValueError, match="not a public"):
        prepare()


def test_grants_and_frozen_history(exhibition):
    ticket = secrets.token_bytes(32)
    with connect() as db:
        before = db.execute("SELECT count(*) FROM quorum_private.decisions").fetchone()
        assert db.execute(
            "SELECT count(*) FROM quorum_private.ai_policy WHERE chosen IS NOT NULL"
        ).fetchone() == (0,)
    with reader(exhibition, SITE, "public") as db:
        db.execute("SELECT quorum_api.visit('researcher',%s)", (ticket,))
        for key, (_, plan) in reversed(QUESTIONS.items()):
            if not plan:
                continue
            result = db.execute(
                "SELECT quorum_api.exhibit_count(%s,%s)", (ticket, key)
            ).fetchone()[0]
            if key in ("near", "rare"):
                assert (
                    set(result) == {"reason", "status"}
                    and result["status"] == "refused"
                )
            else:
                assert result["count"] == result["recount"] >= 10
        for signature in (
            "ask_batch(bytea[],jsonb)",
            "new_draft(bytea,text,bigint)",
            "review(bytea,bigint,integer,boolean)",
            "block(bytea,text,boolean)",
            "logbook(bytea,boolean,bigint)",
        ):
            assert db.execute(
                "SELECT has_function_privilege(%s,'EXECUTE')",
                ("quorum_api." + signature,),
            ).fetchone() == (False,)
    for statement in (
        "SELECT quorum_api.exhibit_review(%s)",
        "SELECT * FROM quorum_private.records WHERE %s IS NOT NULL",
    ):
        with (
            reader(exhibition, SITE, "public") as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute(statement, (ticket,))
    with connect() as db:
        assert (
            db.execute("SELECT count(*) FROM quorum_private.decisions").fetchone()
            == before
        )
        assert db.execute(
            "SELECT count(*) FROM quorum_private.ai_spend"
        ).fetchone() == (0,)
