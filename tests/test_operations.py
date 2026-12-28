"""End-to-end checks with invented panels, signed sessions and real PostgreSQL."""

import secrets
from uuid import uuid4

import psycopg
import pytest

from quorum import load
from quorum.access import reader, reader_url
from quorum.accounts import bootstrap
from quorum.store import connect
from tests.test_accounts import Client, join, run
from tests.test_questions import generate, save


@pytest.fixture
def hospital(tmp_path, monkeypatch):
    for key in (
        "DATABASE_URL",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
        "QUORUM_KEY_FILE",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    site = uuid4()
    data = generate(tmp_path, 40)
    rows = data["observations"]
    # The generator already has one complete panel for person zero.
    for i in range(1, 24):
        row = dict(rows[i], UNITS="g/dL", CODE="2885-2")
        if i <= 11:
            rows.extend(
                [
                    dict(row, VALUE="65"),
                    dict(row, CODE="10834-0", VALUE="2.5", UNITS="g/L"),
                    dict(row, CODE="1751-7", VALUE="4"),
                ]
            )
        elif i <= 21:
            rows.append(dict(row, VALUE="7.5"))
        else:
            rows.append(dict(row, VALUE="72"))
            if i == 22:
                rows.extend(
                    [
                        dict(row, CODE="1751-7", VALUE="4"),
                        dict(row, CODE="1751-7", VALUE="4.1"),
                        dict(row, CODE="10834-0", VALUE="3", UNITS="g/L"),
                    ]
                )
    save(tmp_path, data)
    load.load(tmp_path, site)
    password = secrets.token_urlsafe(20)
    email = "admin@example.test"
    bootstrap(site, email, password)
    with run(site) as port:
        admin = Client(port)
        admin.call("/login", {"email": email, "password": password})
        manager = join(admin, "quality@example.test", "manager")
        yield site, admin, manager, data, tmp_path


def test_reports_and_replacement(hospital):
    site, admin, manager, data, folder = hospital
    path = "/manager/loads"
    admin.call(path, status=403)
    assert len(manager.call(path)) == 1
    report = manager.call(path + "/1")
    with connect() as db:
        ages = db.execute(
            """
            SELECT count(age) FROM quorum_private.records
            WHERE hospital=%s AND source<>'patients'
        """,
            (site,),
        ).fetchone()[0]
    assert report["dateCheck"] == {
        "enabled": True,
        "files": 4,
        "patients": 54,
        "agesChecked": ages,
        "agesChanged": 0,
        "original": 40,
        "shifted": 40,
    }
    assert report["dateCheck"]["agesChecked"] > 54
    assert report["panels"] == 12 and report["originalGap"] > report["proposedGap"]
    assert "FictionCanary" not in str(report) and "InventedPerson" not in str(report)
    assert [(x["rule"], x["outcome"]) for x in report["checks"]] == [
        ("start", "Kept"),
        ("parent", "Set aside"),
        ("unit", "Set aside"),
        ("duplicate", "Removed"),
        ("date", "Set aside"),
        ("Header", "Load stopped"),
        ("Minimum group size", "Refused"),
    ]
    with connect() as db:
        assert db.execute("SELECT count(*) FROM quorum_private.sites").fetchone() == (
            1,
        )
        for file in report["files"]:
            name = file["file"].split(".")[0]
            assert file["total"] == sum(file["counts"].values()) == len(data[name])
            for group in file["rules"]:
                url = f"{path}/1/rules/{group['id']}"
                actual = []
                for start in range(0, group["count"], 10):
                    page = manager.call(f"{url}?start={start}")
                    assert len(page) <= 10
                    actual.extend(page)
                assert actual == [
                    r[0]
                    for r in db.execute(
                        "SELECT position FROM quorum_private.records WHERE hospital=%s AND source=%s AND rule=%s AND reason=%s ORDER BY position",
                        (site, name, group["rule"], group["reason"]),
                    )
                ]
                manager.call(url + "?start=-1", status=404)
    data["observations"].clear()
    save(folder, data)
    load.load(folder, site)
    assert manager.call(path + "/1") == dict(report, current=False)
    second = manager.call(path + "/2")
    assert second["panels"] == 0
    assert second["dateCheck"]["files"] == 3
    assert second["dateCheck"]["original"] is second["dateCheck"]["shifted"] is None
    for num in [1, 2]:
        manager.call(
            "/manager/review", {"report": num, "revision": 0, "approved": True}, 409
        )
    other = uuid4()
    load.load(folder, other)
    with run(other, True) as port:
        visitor = Client(port)
        visitor.call("/demo", {"role": "manager"})
        assert visitor.call(path + "/1")["panels"] == 0
        visitor.call(path + "/2", status=404)
        with (
            reader(reader_url(), other, "demo") as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute("SELECT quorum_api.report(%s,1)", (manager.token(),))


def lab(code, value):
    return {"all": [{"lab": code, "op": ">", "unit": "g/dL", "value": value}]}


@pytest.mark.parametrize("approve_first", [True, False])
def test_correction_preserves_releases_in_both_directions(hospital, approve_first):
    site, admin, manager, _data, folder = hospital
    researcher = join(admin, "research@example.test", "researcher")
    path = "/manager/review"
    body = {"report": 1, "revision": 0, "approved": True}
    for actor in [researcher, admin]:
        actor.call(path, body, 403)
        with (
            reader(reader_url(), site) as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute("SELECT quorum_api.review(%s,1,0,true)", (actor.token(),))
    with run(site, True) as port:
        demo = Client(port)
        demo.call("/demo", {"role": "manager"})
        demo.call(path, body, 404)
        with (
            reader(reader_url(), site, "demo") as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute("SELECT quorum_api.review(%s,1,0,true)", (demo.token(),))

    def ask(plan):
        return researcher.call("/questions", plan)

    near = lab("2885-2", "7")
    globulin = lab("10834-0", "2")
    if not approve_first:
        assert ask(near)["count"] == 10
    assert ask(globulin)["status"] == "refused"
    manager.call(path, body)
    manager.call(path, body, 409)
    if approve_first:
        assert ask(near)["count"] == 11
    else:
        assert set(ask(near)) == {"status", "reason"}
    result = ask(globulin)
    assert result["count"] == result["recount"] == 12
    assert "10834-0" in result["held_tests"]  # ambiguous panel
    broad = ask(lab("2885-2", "6"))
    if approve_first:
        # 11 + 12 - 22 would reveal a one-person intersection.
        assert set(broad) == {"status", "reason"}
    else:
        assert broad["count"] == 22
    load.load(folder, site)
    assert manager.call("/manager/loads/2")["report"] == 1
    assert ask(globulin)["count"] == 12
    manager.call(path, dict(body, approved=False, revision=1))
    assert ask(globulin)["status"] == "refused"
    if approve_first:
        assert set(ask(near)) == {"status", "reason"}
    else:
        assert ask(near)["count"] == 10
    reviews = manager.call("/manager/loads/2")["reviews"]
    assert [r["approved"] for r in reviews] == [False, True]
    assert [r["action"] for r in admin.call("/changes")["items"][:3]] == [
        "undo",
        "load",
        "correct",
    ]
    assert all(r["who"] == "quality@example.test" and r["time"] for r in reviews)
    with connect() as db:
        assert db.execute(
            "SELECT count(*) FROM quorum_private.records WHERE rule='protein' AND disposition='aside' AND measurement>=60"
        ).fetchone() == (14,)
        assert db.execute(
            "SELECT count(*) FROM quorum_private.events WHERE term='10834-0' AND measurement IS NOT NULL"
        ).fetchone() == (0,)


def test_approval_rollback_and_snapshot_scope(hospital):
    site, admin, manager, data, folder = hospital
    with connect() as db:
        # Force a partial overlay. The entire review transaction must fail.
        db.execute(
            """DELETE FROM quorum_private.events WHERE hospital=%s AND term='2885-2'
            AND position=(SELECT min(protein_row) FROM quorum_private.panel_originals WHERE hospital=%s)""",
            (site, site),
        )
    body = {"report": 1, "revision": 0, "approved": True}
    manager.call("/manager/review", body, 503)
    assert manager.call("/manager/loads/1")["reviews"] == []
    load.load(folder, site)
    manager.call("/manager/review", body)
    data["patients"][0]["DEATHDATE"] = "2024-02-29"
    save(folder, data)
    load.load(folder, site)
    changed = manager.call("/manager/loads/3")
    assert changed["matched"] == 12 and changed["outsideLifespan"] == 1
    assert changed["panels"] == 11 and changed["reviews"] == []
    assert manager.call("/manager/loads/1")["reviews"][0]["approved"]
    manager.call("/manager/review", dict(body, revision=1, approved=False), 409)
    admin.call("/admin/block", {"email": "quality@example.test", "blocked": True})
    manager.call("/manager/review", dict(body, report=3), 401)


def test_date_receipt_replay_and_withheld_answer(hospital):
    from tests.generate import generate as near_population

    site, _, manager, _, folder = hospital
    path = "/manager/loads/"
    first = manager.call(path + "1")["dateCheck"]
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.loads SET date_check=NULL WHERE hospital=%s", (site,)
        )
    load.load(folder, site)
    assert manager.call(path + "1")["dateCheck"] is None
    assert manager.call(path + "2")["dateCheck"] == first
    load.load(folder, site, False)
    off = manager.call(path + "3")["dateCheck"]
    assert not off["enabled"] and off["patients"] == 0
    near_population(folder, 12)
    load.load(folder, site)
    held = manager.call(path + "4")["dateCheck"]
    assert held["patients"] == 16 and held["original"] is held["shifted"] is None
