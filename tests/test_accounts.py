"""Exercise the real server, including negative checks below the HTTP boundary."""

import json
import secrets
from contextlib import closing, contextmanager
from datetime import datetime
from http.client import HTTPConnection
from threading import Thread
from uuid import uuid4

import psycopg
import pytest

from quorum import load
from quorum.access import reader, reader_url
from quorum.accounts import bootstrap, digest
from quorum.api import Server
from quorum.plan import BRIEF
from quorum.store import connect
from tests.test_questions import generate


@pytest.fixture(scope="module")
def hospitals(tmp_path_factory):
    folder = tmp_path_factory.mktemp("accounts")
    with pytest.MonkeyPatch.context() as env:
        env.setenv("QUORUM_HOME", str(folder / "home"))
        for key in (
            "DATABASE_URL",
            "QUORUM_KEY_FILE",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_AUTH_DATABASE_URL",
        ):
            env.delenv(key, raising=False)
        generate(folder, 40)
        sites = [uuid4(), uuid4()]
        for site in sites:
            load.load(folder, site)
        yield sites


@contextmanager
def run(site, demo=False):
    with Server(site, 0, demo=demo) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


class Client:
    cookie = ""

    def __init__(self, port):
        self.port = port

    def call(self, path, body=None, status=200):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=10)) as c:
            c.request(
                "POST" if body is not None else "GET",
                path,
                json.dumps(body) if body is not None else None,
                {"Content-Type": "application/json", "Cookie": self.cookie},
            )
            r = c.getresponse()
            assert r.status == status
            assert r.getheader("Cache-Control") == "no-store"
            if header := r.getheader("Set-Cookie"):
                if path != "/logout":
                    assert "HttpOnly" in header and "SameSite=strict" in header
                self.cookie = header.split(";")[0]
            return json.loads(r.read())

    def token(self):
        return digest(self.cookie.split("=")[1])


def join(admin, email, role):
    invitation = admin.call("/admin/invite", {"email": email, "role": role})
    user = Client(admin.port)
    password = secrets.token_urlsafe(24)
    user.call("/accept", dict(invitation, password=password))
    user.call("/accept", dict(invitation, password=password), 400)
    user.call("/login", {"email": email.upper(), "password": password})
    return user


def test_accounts(hospitals):
    site, other = hospitals
    email = "owner@example.test"
    password = secrets.token_urlsafe(24)
    bootstrap(site, email, password)
    with pytest.raises(ValueError):
        bootstrap(site, "extra@example.test", password)
    with run(site) as port:
        admin = Client(port)
        assert admin.call("/config") == {"demo": False}
        admin.call("/demo", {"role": "admin"}, 404)
        admin.call("/questions", BRIEF, 401)
        admin.call("/search?q=lab", status=401)
        admin.call("/login", {"email": email, "password": password})
        admin.call("/questions", BRIEF, 403)
        admin.call("/admin/block", {"email": email, "blocked": True}, 409)
        researcher = join(admin, "alice@example.test", "researcher")
        second = join(admin, "bob@example.test", "researcher")
        officer = join(admin, "review@example.test", "officer")
        for path in (
            "/decisions",
            "/workspace/officer",
            "/workspace/manager",
            "/workspace/admin",
        ):
            researcher.call(path, status=403)
        researcher.call("/admin/invite", {"email": email, "role": "admin"}, 403)
        researcher.call("/admin/block", {"email": email, "blocked": True}, 403)
        officer.call("/questions", BRIEF, 403)
        officer.call("/history", status=403)
        with run(other) as other_port:
            stranger = Client(other_port)
            stranger.cookie = researcher.cookie
            stranger.call("/history", status=401)
        assert researcher.call("/questions", BRIEF)["count"] == 40
        assert (
            researcher.call("/questions", {"all": [{"diagnosis": "12345678"}]})[
                "status"
            ]
            == "refused"
        )
        own = researcher.call("/history")["items"]
        assert len(own) == 2 and own[1]["count"] == 40 and "count" not in own[0]
        assert "below_minimum" not in str(own)
        assert second.call("/history")["items"] == []
        log = officer.call("/decisions")["items"]
        assert (
            log[0]["status"] == "below_minimum"
            and log[0]["who"] == "alice@example.test"
        )
        assert "12345678" not in str(log)
        assert set(log[0]) == {"time", "plan", "status", "who"}
        for stmt, args in [
            ("SELECT * FROM quorum_api.logbook(%s,true,NULL)", (researcher.token(),)),
            ("SELECT quorum_api.ask(%s,'{}'::jsonb)", (officer.token(),)),
            ("SELECT quorum_api.block(%s,'x',true)", (researcher.token(),)),
            ("SELECT quorum_api.demo('admin',%s)", (researcher.token(),)),
            ("SELECT * FROM quorum_private.sessions", ()),
            ("SELECT * FROM quorum_private.accounts", ()),
            ("SELECT * FROM quorum_api.attempt('x')", ()),
        ]:
            with (
                reader(reader_url(), site) as db,
                pytest.raises(psycopg.errors.InsufficientPrivilege),
            ):
                db.execute(stmt, args)
        with connect() as db:
            assert db.execute(
                "SELECT to_regprocedure('quorum_api.ask(jsonb)') IS NULL"
            ).fetchone()[0]
            assert (
                db.execute(
                    "SELECT verifier FROM quorum_private.accounts WHERE email=%s",
                    (email,),
                ).fetchone()[0]
                != password.encode()
            )
        for blocked in [True, False]:
            admin.call(
                "/admin/block", {"email": "alice@example.test", "blocked": blocked}
            )
            researcher.call("/questions", BRIEF, 401)
        cookie = second.cookie
        second.call("/logout", {})
        second.cookie = cookie
        second.call("/session", status=401)
        for attempt in range(6):
            Client(port).call(
                "/login",
                {"email": email, "password": secrets.token_urlsafe(20)},
                401 if attempt < 5 else 429,
            )
    with run(site) as port:
        Client(port).call(
            "/login", {"email": email, "password": secrets.token_urlsafe(20)}, 429
        )
        owner = Client(port)
        owner.call("/login", {"email": email, "password": password})
        assert owner.call("/session")["role"] == "admin"
        Client(port).call(
            "/login", {"email": email, "password": secrets.token_urlsafe(20)}, 401
        )


def test_demo_boundaries(hospitals):
    site = hospitals[0]
    with run(site, True) as port, run(site) as normal:
        for role in ("admin", "researcher", "officer", "manager"):
            user = Client(port)
            user.call("/demo", {"role": role})
            assert user.call("/workspace/" + role)["role"] == role
            user.call("/admin/invite", {}, 404)
            user.call("/search?q=insulin", status=200 if role == "researcher" else 403)
            user.call("/decisions", status=200 if role == "officer" else 403)
            user.port = normal
            user.call("/session", status=401)


def test_expired_invitations_and_sessions(hospitals):
    site = hospitals[1]
    password = secrets.token_urlsafe(24)
    bootstrap(site, "root@example.test", password)
    email = "expiry@example.test"
    with run(site) as port:
        admin = Client(port)
        admin.call("/login", {"email": "root@example.test", "password": password})
        invite = admin.call("/admin/invite", {"email": email, "role": "manager"})
        with connect() as db:
            db.execute(
                "UPDATE quorum_private.accounts SET deadline=now() WHERE hospital=%s AND email=%s",
                (site, email),
            )
        Client(port).call("/accept", dict(invite, password=password), 400)
        manager = join(admin, email, "manager")
        manager.call("/workspace/manager")
        manager.call("/questions", BRIEF, 403)
        with connect() as db:
            db.execute(
                "UPDATE quorum_private.sessions SET expires=now() WHERE digest=%s",
                (manager.token(),),
            )
        manager.call("/session", status=401)


def test_officer_comparison_is_earlier_visible_and_redacted(tmp_path, monkeypatch):
    from tests.test_questions import save

    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    for key in (
        "DATABASE_URL",
        "QUORUM_KEY_FILE",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
    ):
        monkeypatch.delenv(key, raising=False)
    data = generate(tmp_path, 40)
    for i in range(21):
        for code, n in [("9999901", 20), ("9999902", 21), ("9999903", 1)]:
            if i < n:
                data["conditions"].append(dict(data["conditions"][i], CODE=code))
    save(tmp_path, data)
    site = uuid4()
    load.load(tmp_path, site)
    password = secrets.token_urlsafe(24)
    bootstrap(site, "owner@example.test", password)
    with run(site) as port, run(site, True) as demo:
        admin = Client(port)
        admin.call("/login", {"email": "owner@example.test", "password": password})
        researcher = join(admin, "one@example.test", "researcher")
        officer = join(admin, "two@example.test", "officer")
        earlier = {"all": [{"diagnosis": "9999901"}]}
        later = {"all": [{"diagnosis": "9999902"}]}
        answer = researcher.call("/questions", earlier)
        assert answer["recount"] == answer["count"] == 20
        visitor = Client(demo)
        visitor.call("/demo", {"role": "researcher"})
        assert visitor.call("/questions", later)["status"] == "refused"
        assert set(visitor.call("/history")["items"][0]) == {"time", "plan", "status"}
        second = Client(demo)
        second.call("/demo", {"role": "researcher"})
        assert second.call("/history")["items"] == []
        audit = Client(demo)
        audit.call("/demo", {"role": "officer"})
        assert "previous" not in audit.call("/decisions")["items"][0]
        visitor.call("/questions", earlier)
        entries = officer.call("/decisions")["items"]
        comparison = entries[1]["previous"]
        assert datetime.fromisoformat(comparison["time"]) == datetime.fromisoformat(
            entries[2]["time"]
        )
        assert comparison["plan"] == {"all": [{"diagnosis": "unlisted"}]}
        assert set(comparison) == {"plan", "time"}
        assert set(entries[1]) == {"plan", "time", "status", "who", "previous"}
        assert "999990" not in str(entries)
        assert "previous" not in audit.call("/decisions")["items"][1]
        visitor.call("/questions", {"all": [{"diagnosis": "9999903", "exclude": True}]})
        known = audit.call("/decisions")["items"][0]
        assert known["group"] == "All patients"
        assert set(known) == {"plan", "time", "status", "who", "group"}


def test_directory_and_competing_admins(hospitals, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    site = uuid4()
    generate(tmp_path, 40)
    load.load(tmp_path, site)
    first, second = "first@example.test", "second@example.test"
    password = secrets.token_urlsafe(20)
    bootstrap(site, first, password)
    with run(site) as port, run(site, True) as demo:
        owner = Client(port)
        owner.call("/login", {"email": first, "password": password})
        owner.call("/admin/role", {"email": first, "role": "manager"}, 409)
        another = join(owner, second, "admin")
        person = join(owner, "member@example.test", "researcher")
        person.call("/admin/members", status=403)
        person.call("/admin/role", {"email": first, "role": "manager"}, 403)
        with (
            reader(reader_url(), site) as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute(
                "SELECT quorum_api.change_role(%s,%s,'manager')",
                (person.token(), first),
            )
        owner.call("/admin/role", {"email": "member@example.test", "role": "manager"})
        person.call("/session", status=401)
        members = owner.call("/admin/members")
        assert all(set(item) == {"email", "role", "status", "self"} for item in members)
        assert members[1]["role"] == "manager"
        visitor = Client(demo)
        visitor.call("/demo", {"role": "admin"})
        assert all(
            item["email"].startswith("Demo ") for item in visitor.call("/admin/members")
        )

        def demote(pair):
            client, email = pair
            with reader(reader_url(), site) as db:
                try:
                    return db.execute(
                        "SELECT quorum_api.change_role(%s,%s,'officer')",
                        (client.token(), email),
                    ).fetchone()[0]
                except psycopg.errors.InsufficientPrivilege:
                    return False

        with ThreadPoolExecutor(2) as pool:
            assert sum(pool.map(demote, [(owner, second), (another, first)])) == 1
        with connect() as db:
            assert db.execute(
                "SELECT count(*) FROM quorum_private.accounts WHERE hospital=%s AND NOT demo AND NOT blocked AND role='admin' AND verifier IS NOT NULL",
                (site,),
            ).fetchone() == (1,)
