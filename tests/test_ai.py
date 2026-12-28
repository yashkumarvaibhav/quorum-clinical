"""Synthetic hospitals. No real service or credential is used."""

import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import httpx
import psycopg
import pytest

from quorum import ai, load, planner
from quorum.access import reader, reader_url
from quorum.accounts import bootstrap
from quorum.language import alternative
from quorum.store import connect
from tests.test_accounts import Client, join, run
from tests.test_planner import response, start, step
from tests.test_questions import generate


@pytest.fixture(scope="module")
def team(tmp_path_factory):
    folder = tmp_path_factory.mktemp("policy")
    with pytest.MonkeyPatch.context() as e:
        for name in (
            "DATABASE_URL",
            "QUORUM_KEY_FILE",
            "QUORUM_AUTH_DATABASE_URL",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_INTERNAL_KEY",
        ):
            e.delenv(name, raising=False)
        e.setenv("QUORUM_HOME", str(folder / "private"))
        generate(folder, 40)
        site = uuid4()
        other = uuid4()
        load.load(folder, site)
        load.load(folder, other)
        password = secrets.token_urlsafe(24)
        bootstrap(site, "admin@example.test", password)
        with run(site) as port, run(site, True) as sample:
            admin = Client(port)
            admin.call("/login", {"email": "admin@example.test", "password": password})
            officer = join(admin, "officer@example.test", "officer")
            user = join(admin, "research@example.test", "researcher")
            second = join(admin, "second@example.test", "researcher")
            yield site, admin, officer, user, second, other, sample


def change(admin, service, **kw):
    return admin.call(
        "/admin/ai", {"version": admin.call("/ai")["version"], "service": service, **kw}
    )


def choose(officer, service, draft=24, sent=168):
    return officer.call(
        "/officer/ai",
        {
            "version": officer.call("/ai")["version"],
            "service": service,
            "draft_hours": draft,
            "sent_hours": sent,
        },
    )


@pytest.fixture
def wire(team, monkeypatch):
    for s in planner.SERVICES:
        monkeypatch.setenv(s.key, "simulation")
    sent = []

    async def capture(req):
        with connect() as db:
            # A different transaction must see the receipt by now.
            assert db.execute(
                "SELECT count(*) FROM quorum_private.ai_activity WHERE body=%s",
                (req.content.decode(),),
            ).fetchone()[0]
        sent.append(req)
        return httpx.Response(200, json=response("ask", topic="timing"))

    base = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: base(transport=httpx.MockTransport(capture), **kw),
    )
    return sent


def test_policy_and_pinning(team, wire, monkeypatch):
    site, admin, officer, user, _, other, _ = team
    choose(officer, None)
    assert start(user)["reason"] == "offline"
    change(admin, "openai")
    assert start(user)["reason"] == "offline"
    for client in (admin, user):
        client.call(
            "/officer/ai",
            {"version": 0, "service": "openai", "draft_hours": 24, "sent_hours": 168},
            403,
        )
    officer.call("/admin/ai", {"version": 0, "service": "openai"}, 403)
    for h, actor in ((site, admin), (other, officer)):
        with (
            pytest.raises(psycopg.errors.InsufficientPrivilege),
            reader(reader_url(), h) as db,
        ):
            db.execute(
                "select quorum_api.ai_change(%s,0,'policy','openai',NULL,NULL,1,1)",
                (actor.token(),),
            )
    user.call("/drafts", {"question": "Count patients", "service": "inside"}, 422)
    state = choose(officer, "openai")
    wrong = state["version"] - 1
    assert (
        user.call("/drafts", {"question": "Count patients", "version": wrong})["reason"]
        == "changed"
    )
    d = start(user, "Count people with gout")
    choose(officer, None)
    choose(officer, "openai")
    assert step(user, d)["state"] == "gave_up"
    d = start(user, "Count people with gout")
    assert change(admin, "openai")["chosen"] is None
    assert step(user, d)["state"] == "gave_up"
    choose(officer, "openai")
    monkeypatch.delenv("OPENAI_API_KEY")
    assert start(user)["reason"] == "offline"
    assert not wire


def test_audit_access_and_deletion(team, wire):
    _site, admin, officer, user, second, _, _ = team
    change(admin, "openai")
    choose(officer, "openai")
    question = "Count folks with gout"
    suggestion = start(user, question)
    assert (
        suggestion["correction"] == "Count people with gout" and "id" not in suggestion
    )
    with connect() as db:
        assert not db.execute(
            "select 1 from quorum_private.drafts where data->>'question'=%s",
            (question,),
        ).fetchone()
    d = start(user, suggestion["correction"])
    waiting = step(user, d)
    assert waiting["state"] == "needs_answer"
    correction = step(user, waiting, "Latest only zentivo")
    assert not correction["choices"] and len(wire) == 1
    correction = step(user, waiting, "Latest only pleasee")
    assert correction["choices"] == ["Latest only"] and len(wire) == 1
    step(user, waiting, correction["choices"][0])
    assert len(wire) == 2 and all(
        b"folks" not in r.content and b"zentivo" not in r.content for r in wire
    )
    item = officer.call("/ai/activity")[0]
    assert item["who"] == "research@example.test" and item["outcome"] == "responded"
    path = "/ai/activity/" + str(item["id"])
    for viewer in (user, officer):
        assert viewer.call(path, {})["body"].encode() == wire[-1].content
    assert [a["event"] for a in officer.call("/ai/activity")[:2]] == [
        "opened",
        "opened",
    ]
    for other in (second, admin):
        other.call(path, {}, 404)
    admin.call("/ai/activity", status=403)
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.drafts SET created=now()-interval '3 hours' WHERE id=%s",
            (d["id"],),
        )
        db.execute(
            "UPDATE quorum_private.ai_activity SET happened=now()-interval '3 hours' WHERE draft=%s",
            (d["id"],),
        )
    assert choose(officer, "openai", 1, 2)["cleaned"]
    officer.call(path, {}, 404)
    with connect() as db:
        assert db.execute(
            "SELECT data FROM quorum_private.drafts WHERE id=%s", (d["id"],)
        ).fetchone() == ({},)
        assert db.execute(
            "SELECT count(body) FROM quorum_private.ai_activity WHERE draft=%s",
            (d["id"],),
        ).fetchone() == (0,)
        assert db.execute(
            "SELECT count(*) FROM quorum_private.ai_spend WHERE draft=%s", (d["id"],)
        ).fetchone() == (2,)


def test_internal_and_demo(team, wire, monkeypatch):
    _, admin, officer, user, _, _, port = team
    monkeypatch.setenv("QUORUM_INTERNAL_URL", "http://127.0.0.1:9921/custom/v1")
    change(admin, "inside", model="local/clinical")
    choose(officer, "inside")
    q = "Count people with gout and wordingx नमस्ते"
    d = step(user, start(user, q))
    assert d["state"] == "needs_answer"
    step(user, d, "unfamiliar wordingx")
    assert len(wire) == 2 and all(
        r.url.host == "127.0.0.1" and "authorization" not in r.headers for r in wire
    )
    assert (
        json.loads(json.loads(wire[0].content)["messages"][1]["content"])["question"]
        == q
    )
    monkeypatch.setenv("QUORUM_INTERNAL_URL", "http://localhost:9922/v1")
    assert start(user, q)["reason"] == "offline"
    visitor = Client(port)
    visitor.call("/demo", {"role": "researcher"})
    assert visitor.call("/ai")["chosen"] == "openai"
    for text in (
        q,
        "Mark has gout",
        "mark has gout",
        "Count patients with gout, mark",
        "Unknownword and asthma",
    ):
        assert "id" not in start(visitor, text)
    waiting = step(visitor, start(visitor, "Count patients with gout"))
    step(visitor, waiting, "Mark has gout")
    assert len(wire) == 3 and wire[-1].url.host == "api.openai.com"
    item = visitor.call("/ai/activity")[0]
    other = Client(port)
    other.call("/demo", {"role": "researcher"})
    assert not other.call("/ai/activity")
    other.call("/ai/activity/" + str(item["id"]), {}, 404)
    visitor.call("/officer/ai", {}, 404)
    officer.call("/ai/activity/" + str(item["id"]), {}, 404)


def test_stop_while_connecting(team, monkeypatch):
    _, admin, officer, user, *_ = team
    monkeypatch.setenv("OPENAI_API_KEY", "simulation")
    change(admin, "openai")
    choose(officer, "openai")
    d = start(user, "Count women with diabetes")
    connected = Event()
    release = Event()
    written = []

    class Delay(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            connected.set()
            import asyncio

            assert await asyncio.to_thread(release.wait, 8)
            async for chunk in request.stream:
                written.append(chunk)
            return httpx.Response(200, json=response("ask", topic="timing"))

    base = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: base(transport=Delay(), **kw)
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(step, user, d)
        assert connected.wait(8)
        try:
            assert officer.call("/ai/activity")[0]["outcome"] == "unconfirmed"
            officer.call("/officer/ai/stop", {})
        finally:
            release.set()
        assert task.result()["state"] == "gave_up"
    assert not written
    assert officer.call("/ai/activity")[1]["outcome"] == "cancelled"


def test_screened_alternatives():
    for q in (
        "Count folks with diabetes",
        "Count three bouts of asthma",
        "How many had a pulse faster than 110 beats per minute?",
        "For a grant application how many people had gout?",
    ):
        assert not planner.screen(q)
        rewrite, omitted = alternative(q)
        assert not omitted and planner.screen(rewrite)
    assert alternative("How many patients had a zerflated glucose above 100?") is None
    assert "latest" in planner.render("beim neuesten HbA1c").text
    assert "female" in planner.render("Combien de patientes").text
    for text in (
        "Mark has gout",
        "MaRk",
        "bill has asthma",
        "Count people with gout, rose",
        "Will has gout",
        "GRANT has diabetes",
        "Count individuals including grace",
    ):
        for line in (text, "Count patients\n" + text):
            with pytest.raises(ValueError):
                planner.payload(planner.SERVICES[0], {"question": line})


@pytest.mark.parametrize(
    "address",
    [
        "https://api.openai.com/v1",
        "file://example.test/p",
        "https://host.test/path?x=1",
        "http://user@host.test/v1",
        "http://host.test#frag",
    ],
)
def test_invalid_inside(monkeypatch, address):
    monkeypatch.setenv("QUORUM_INTERNAL_URL", address)
    assert not ai.inside_url()


def test_reject_stale_approval_and_unregistered_service(team, wire):
    _, admin, officer, user, _, _, _ = team
    old = choose(officer, None)
    change(admin, "inside", remove=True)
    for version in (old["version"], admin.call("/ai")["version"]):
        officer.call(
            "/officer/ai",
            {
                "version": version,
                "service": "inside",
                "draft_hours": 1,
                "sent_hours": 1,
            },
            409,
        )
    admin.call(
        "/admin/ai",
        {"version": 0, "service": "inside", "endpoint": "https://other.example.test"},
        422,
    )
    officer.call(
        "/officer/ai",
        {"version": 1, "service": None, "draft_hours": 25, "sent_hours": 169},
        422,
    )
    assert start(user)["reason"] == "offline" and not wire


def test_receipt_failure_prevents_transport(team, wire, monkeypatch):
    _, admin, officer, user, *_ = team
    change(admin, "openai")
    choose(officer, "openai")
    original = ai.call

    def failure(request, action, *args):
        if action == "ai_record":
            raise psycopg.OperationalError()
        return original(request, action, *args)

    d = start(user, "Count patients with hypertension")
    monkeypatch.setattr(ai, "call", failure)
    user.call("/drafts/" + d["id"] + "/step", {"revision": 0}, 503)
    assert not wire


def test_expiry_before_sweep_and_after_restart(team, wire):
    site, admin, officer, user, *_ = team
    change(admin, "openai")
    choose(officer, "openai")
    d = start(user, "Count people with anemia")
    step(user, d)
    record = user.call("/ai/activity")[0]
    with connect() as db:
        assert db.execute(
            "select expires-created=interval '24 hours' from quorum_private.drafts where id=%s",
            (d["id"],),
        ).fetchone() == (True,)
        assert db.execute(
            "select abs(extract(epoch from (expires-happened))-604800)<1 from quorum_private.ai_activity where seq=%s",
            (record["id"],),
        ).fetchone() == (True,)
        for table, key, value in [
            ("drafts", "id", d["id"]),
            ("ai_activity", "seq", record["id"]),
        ]:
            db.execute(
                f"update quorum_private.{table} set expires=now()-interval '1 second' where {key}=%s",
                (value,),
            )
    user.call("/ai/activity/" + str(record["id"]), {}, 404)
    assert user.call("/drafts/" + d["id"])["state"] == "gave_up"
    with run(site), connect() as db:
        assert db.execute(
            "select body from quorum_private.ai_activity where seq=%s",
            (record["id"],),
        ).fetchone() == (None,)
        assert db.execute(
            "select data from quorum_private.drafts where id=%s", (d["id"],)
        ).fetchone() == ({},)


def test_blocked_reply_and_provider_redirect(team, monkeypatch):
    _, admin, officer, user, *_ = team
    change(admin, "openai")
    choose(officer, "openai")
    seen = []

    async def reply(req):
        seen.append(str(req.url))
        if len(seen) == 1:
            return httpx.Response(200, json=response("ask", topic="timing"))
        return httpx.Response(
            307, headers={"location": "https://unapproved.example.test/"}
        )

    for item in planner.SERVICES:
        monkeypatch.setenv(item.key, "simulation")
    base = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: base(transport=httpx.MockTransport(reply), **kw),
    )
    d = step(user, start(user, "Count people with glucose on file"))
    assert step(user, d, "Latest only for mark")["state"] == "needs_answer"
    assert len(seen) == 1
    result = step(user, d, "Latest only")
    assert (
        result["state"] == "gave_up"
        and seen == [planner.SERVICES[0].url + "/chat/completions"] * 2
    )
    assert user.call("/ai/activity")[0]["outcome"] == "service error"


def test_independent_fixture():
    from scripts.planner_eval import canonical, independent

    cases = independent()
    assert len(cases) == len({q.question.casefold() for q in cases}) == 97
    assert all(canonical(q.expected) == q.expected for q in cases)


def test_stop_on_stale_tab_never_restores_old_limits(team, wire):
    _, admin, officer, user, *_ = team
    change(admin, "openai")
    previous = choose(officer, "openai")
    choose(officer, "openai", 1, 1)
    admin.call("/officer/ai/stop", {}, 403)
    state = officer.call("/officer/ai/stop", {"version": previous["version"]})
    assert state["chosen"] is None and state["sent_hours"] == state["draft_hours"] == 1
    assert start(user)["reason"] == "offline" and not wire


def test_slow_dispatch_releases_worker_and_connection(team, monkeypatch):
    import asyncio

    import anyio

    _, admin, officer, user, *_ = team
    monkeypatch.setenv("OPENAI_API_KEY", "simulation")
    change(admin, "openai")
    choose(officer, "openai")
    d = start(user, "Count people with diabetes")
    waiting, finish = Event(), Event()
    workers = []

    async def stall(request):
        workers.append(anyio.to_thread.current_default_thread_limiter().borrowed_tokens)
        waiting.set()
        while not finish.is_set():
            await asyncio.sleep(0.01)
        return httpx.Response(503)

    base = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: base(transport=httpx.MockTransport(stall), **kw),
    )
    with ThreadPoolExecutor(1) as pool:
        task = pool.submit(step, user, d)
        assert waiting.wait(6)
        try:
            assert workers == [0]
            with connect() as db:
                assert not db.execute(
                    "SELECT FROM pg_stat_activity WHERE datname=current_database() AND state='idle in transaction' AND usename LIKE 'quorum_reader_%'"
                ).fetchall()
            assert user.call("/questions", {"all": [{"diagnosis": "44054006"}]})[
                "status"
            ] in {"released", "refused"}
            officer.call("/officer/ai/stop", {})
        finally:
            finish.set()
        assert task.result()["state"] == "gave_up"
