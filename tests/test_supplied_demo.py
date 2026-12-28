"""The public reader must use the imported projection and one release ledger."""

import asyncio
import json

from quorum.access import reader_url
from quorum.api import application
from quorum.exhibit import SITE, prepare
from quorum.landing import examples
from quorum.plan import BRIEF
from tests.test_exhibit import client, role
from tests.test_questions import generate, save


def test_imported_demo_cross_browser_and_reset(tmp_path, monkeypatch):
    for var in (
        "DATABASE_URL",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
        "QUORUM_KEY_FILE",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "private"))
    source = tmp_path / "source"
    rows = generate(source, 40)
    for code, size in (("195967001", 11), ("230690007", 12)):
        for row in rows["conditions"][:size]:
            rows["conditions"].append(dict(row, CODE=code))
    save(source, rows)
    assert prepare(source) is False
    first = examples(SITE, True)
    assert first["published"][0]["count"] == 40 and len(first["slider"]) == 41
    assert prepare() is False and examples(SITE, True) == first
    assert all(
        set(ans)
        == (
            {"kind", "comparison"}
            if ans["kind"] == "withheld"
            else {"kind", "count", "recount"}
        )
        for ans in first["slider"].values()
    )
    a, b = ({"all": [{"diagnosis": code}]} for code in ("195967001", "230690007"))

    def application_for_import():
        return application(
            SITE,
            reader_url(),
            0,
            True,
            public_host="tour.test",
            invented=False,
            landing=examples(SITE, True),
        )

    async def run():
        app = application_for_import()
        async with client(app) as one, client(app, "192.0.2.24") as two:
            assert (await one.get("/config")).json() == {
                "public": True,
                "demo": True,
                "invented": False,
            }
            html = (await one.get("/")).text
            assert "data-invented" not in html and "FictionCanary" not in html
            assert (
                json.loads(
                    html.split('id="examples" type="application/json">')[1].split(
                        "</script>"
                    )[0]
                )
                == first
            )
            for path in (
                "/patients.csv",
                "/assets/patients.csv",
                "/source",
                "/reset-history",
            ):
                assert (await one.get(path)).status_code == 404
            await role(one, "manager")
            report = (await one.get("/manager/loads/1")).json()
            assert all(r["id"] is None for f in report["files"] for r in f["rules"])
            assert (await one.get("/manager/loads/1/rules/1")).status_code == 404
            await role(one)
            assert (await one.post("/questions", json=a)).json()["count"] == 11
            await role(two)
            assert (await two.get("/history")).json()["items"] == []
            denied = (await two.post("/questions", json=b)).json()
            assert denied == {
                "status": "refused",
                "reason": "Too close to another group.",
            }
            two.cookies.clear()
            await role(two, "officer")
            audit = (await two.get("/decisions")).json()["items"]
            assert audit[0]["status"] == "small_difference" and audit[0]["plan"] == b
            assert audit[0]["previous"]["plan"] == a
            assert {r["who"] for r in audit} <= {
                "Visitor",
                "Page example",
                "Data import",
            }
            assert all("count" not in r and "question" not in r for r in audit)
            await role(two)
            assert (await two.post("/questions", json=b)).json() == denied
            assert (await two.post("/questions", json=BRIEF)).json()["count"] == 40
            assert (await two.post("/reset-history", json={})).status_code == 404
        assert prepare(reset=True) is False
        assert examples(SITE, True) == first
        async with client(application_for_import()) as visitor:
            await role(visitor)
            assert (await visitor.post("/questions", json=b)).json()["count"] == 12
            assert (await visitor.post("/questions", json=a)).json() == denied

    asyncio.run(run())


def test_reconcile_activity_during_replacement(tmp_path, monkeypatch):
    from quorum.exhibit import backup, reconcile
    from quorum.store import connect

    for var in (
        "DATABASE_URL",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
        "QUORUM_KEY_FILE",
    ):
        monkeypatch.delenv(var, raising=False)
    active = tmp_path / "active"
    monkeypatch.setenv("QUORUM_HOME", str(active))
    source = tmp_path / "folder"
    rows = generate(source, 40)
    for code, size in (("195967001", 11), ("230690007", 12)):
        for row in rows["conditions"][:size]:
            rows["conditions"].append(dict(row, CODE=code))
    save(source, rows)
    assert not prepare(source)
    first = examples(SITE, True)
    backup()
    assert not list((tmp_path / "next/pg").glob(".s.PGSQL.*.lock"))
    (tmp_path / "next").rename(tmp_path / "staged")
    a, b = ({"all": [{"diagnosis": code}]} for code in ("195967001", "230690007"))

    def app():
        return application(
            SITE,
            reader_url(),
            0,
            True,
            public_host="tour.test",
            invented=False,
            landing=first,
        )

    async def race():
        async with client(app()) as one:
            await role(one)
            assert (await one.post("/questions", json=a)).json()["count"] == 11
            cookies = one.cookies
        backup()
        (tmp_path / "next").rename(tmp_path / "latest")
        monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "staged"))
        assert not prepare(source)
        # Provisional history has no knowledge of the concurrent release.
        async with client(app()) as probe:
            await role(probe)
            assert (await probe.post("/questions", json=b)).json()["count"] == 12
        reconcile()
        assert examples(SITE, True) == first
        async with client(app()) as visitor:
            visitor.cookies.update(cookies)
            assert (await visitor.get("/history")).json()["items"][0]["count"] == 11
            assert (await visitor.post("/questions", json=b)).json()[
                "status"
            ] == "refused"
        async with client(app()) as manager:
            await role(manager, "manager")
            check = (await manager.get("/manager/loads/2")).json()["dateCheck"]
            assert check["original"] == check["shifted"] == 40
        with connect() as db:
            assert db.execute(
                "SELECT count(*) FROM quorum_private.loads"
            ).fetchone() == (2,)
            assert db.execute(
                "SELECT count(*) FROM quorum_private.decisions WHERE source='api'"
            ).fetchone() == (2,)

    asyncio.run(race())
