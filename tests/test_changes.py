"""Use the real service and restricted database logins. No provider traffic."""

import secrets
from uuid import uuid4

import psycopg
import pytest

from quorum import load
from quorum.access import reader, reader_url
from quorum.accounts import bootstrap
from quorum.store import connect
from tests.test_accounts import Client, join, run
from tests.test_ai import change, choose
from tests.test_questions import generate


def test_changes(tmp_path, monkeypatch):
    for name in (
        "DATABASE_URL",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
        "QUORUM_KEY_FILE",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    generate(tmp_path, 40)
    site = uuid4()
    load.load(tmp_path, site)
    owner = "admin@example.test"
    password = secrets.token_urlsafe(24)
    bootstrap(site, owner, password)
    with connect() as db:
        db.execute("UPDATE quorum_private.installation SET version=14")
    with run(site) as port:
        admin = Client(port)
        admin.call("/changes", status=401)
        admin.call("/login", {"email": owner, "password": password})
        officer = join(admin, "observer@example.test", "officer")
        staff = join(admin, "staff@example.test", "manager")
        staff.call("/changes", status=403)
        with (
            reader(reader_url(), site) as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute("SELECT quorum_api.changes(%s,NULL)", (staff.token(),))
        # Force the audit append to fail. The corresponding invite must roll back.
        with connect() as db:
            db.execute(
                "ALTER TABLE quorum_private.changes ADD CONSTRAINT outage CHECK (false) NOT VALID"
            )
        admin.call(
            "/admin/invite", {"email": "absent@example.test", "role": "officer"}, 503
        )
        with connect() as db:
            db.execute("ALTER TABLE quorum_private.changes DROP CONSTRAINT outage")
            assert not db.execute(
                "SELECT FROM quorum_private.accounts WHERE email='absent@example.test'"
            ).fetchone()
        target = "other@example.test"
        invitation = admin.call("/admin/invite", {"email": target, "role": "officer"})
        latest = officer.call("/changes")["items"][0]
        assert (
            latest["actor"],
            latest["target"],
            latest["detail"],
            latest["action"],
        ) == (owner, target, "officer", "invite")
        assert latest["happened"]
        admin.call("/admin/role", {"email": "staff@example.test", "role": "officer"})
        staff.call("/changes", status=401)
        for blocked in (True, False):
            admin.call("/admin/block", {"email": target, "blocked": blocked})
        change(admin, "openai")
        choose(officer, "openai", 2, 3)
        officer.call("/officer/ai/stop", {})
        change(admin, "openai", remove=True)
        page = admin.call("/changes")
        assert page == officer.call("/changes") and page["intact"]
        assert [r["action"] for r in page["items"][:8]] == [
            "remove",
            "stop",
            "policy",
            "register",
            "unblock",
            "block",
            "role",
            "invite",
        ]
        assert (
            page["items"][2]["draft_hours"] == 2 and page["items"][2]["sent_hours"] == 3
        )
        assert page["items"][-1]["action"] == "load"
        assert not any(
            v in str(page)
            for v in (
                password,
                invitation["invitation"],
                "endpoint",
                "model",
                "seal",
                "verifier",
            )
        )
        with run(site, True) as demo_port:
            demo = Client(demo_port)
            demo.call("/demo", {"role": "officer"})
            sample = demo.call("/changes")
            assert [r["action"] for r in sample["items"]] == ["load"]
            assert "@example" not in str(sample)
        for stmt in (
            "DELETE FROM quorum_private.changes",
            "UPDATE quorum_private.changes SET action='load'",
            "TRUNCATE quorum_private.change_heads",
            "SELECT quorum_private.record_change(NULL,'backup')",
        ):
            with (
                reader(reader_url(), site) as db,
                pytest.raises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(stmt)
        with connect() as db:
            db.execute(
                "SELECT quorum_private.record_change(%s,'backup') FROM generate_series(1,55)",
                (site,),
            )
        first = officer.call("/changes")
        assert first["intact"] and len(first["items"]) == 50
        older = officer.call("/changes?before=" + str(first["next"]))
        assert older["items"][5:] == page["items"] and older["next"] is None
        with connect() as db:
            # Direct owner edits, invisible on the newest page, must still alert.
            for cmd in (
                "UPDATE quorum_private.changes SET action='block' WHERE position=1",
                "DELETE FROM quorum_private.changes WHERE position=2",
                "DELETE FROM quorum_private.changes WHERE position=(SELECT max(position) FROM quorum_private.changes)",
                "DELETE FROM quorum_private.changes",
            ):
                db.execute(cmd)
                assert not db.execute(
                    "SELECT quorum_private.changes_intact(%s)", (site,)
                ).fetchone()[0]
                db.rollback()
            db.execute("DELETE FROM quorum_private.changes WHERE position=2")
        assert admin.call("/changes") == {"intact": False, "items": [], "next": None}
        assert not officer.call("/changes")["intact"]
