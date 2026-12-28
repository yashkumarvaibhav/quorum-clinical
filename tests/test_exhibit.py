"""The public visitor database is separate from every operator-loaded site."""

import asyncio
import csv
import secrets
from concurrent.futures import ThreadPoolExecutor

import httpx
import psycopg
import pytest

from quorum.access import reader, reader_url
from quorum.api import application
from quorum.check import reference
from quorum.exhibit import SITE, prepare
from quorum.invented import SIZE, generate
from quorum.plan import BRIEF
from quorum.store import connect
from tests.test_planner import ASK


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
    assert reference(a) == 112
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


def test_visitor_grants(exhibition):
    ticket = secrets.token_bytes(32)
    with reader(exhibition, SITE, "public") as db:
        db.execute(
            "SELECT quorum_api.visit('researcher',%s,%s,%s)", (ticket, ticket, ticket)
        )
        for signature in (
            "review(bytea,bigint,integer,boolean)",
            "block(bytea,text,boolean)",
            "demo(text,bytea)",
            "invite(bytea,text,text,bytea)",
        ):
            assert db.execute(
                "SELECT has_function_privilege(%s,'EXECUTE')",
                ("quorum_api." + signature,),
            ).fetchone() == (False,)
    for statement in (
        "SELECT quorum_api.members(%s)",
        "SELECT * FROM quorum_private.records WHERE %s IS NOT NULL",
    ):
        with (
            reader(exhibition, SITE, "public") as db,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute(statement, (ticket,))


def test_initialize_twice_preserves_ledger(exhibition):
    def saved():
        with connect() as db:
            return db.execute(
                "SELECT id, members FROM quorum_private.releases ORDER BY id"
            ).fetchall()

    before = saved()
    prepare()
    assert before and saved() == before


def client(app, peer="127.0.0.1"):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="https://tour.test",
        headers={
            "origin": "https://tour.test",
            "x-forwarded-proto": "https",
            "x-quorum-peer": peer,
        },
    )


async def role(c, name="researcher"):
    r = await c.post("/demo", json={"role": name})
    assert r.status_code == 200
    assert all(
        "Secure" in value and "HttpOnly" in value and "SameSite=strict" in value
        for value in r.headers.get_list("set-cookie")
    )
    return r


def test_sessions_real_plans_and_history(exhibition):
    app = application(SITE, exhibition, 0, True, public_host="tour.test")

    async def race():
        async with client(app) as a, client(app) as b:
            await role(a)
            await role(b)
            plans = [
                BRIEF,
                {"sex": "F"},
                {"all": [{"drug": "albuterol"}]},
                {
                    "anchor": {"drug": "lisinopril"},
                    "all": [
                        {
                            "lab": "8480-6",
                            "unit": "mm[Hg]",
                            "op": "<",
                            "value": "140",
                            "when": "after",
                            "first": True,
                        }
                    ],
                },
                {
                    "all": [
                        {"diagnosis": "195967001", "exclude": True},
                        {"drug": "lisinopril"},
                    ]
                },
            ]
            first = [(await a.post("/questions", json=p)).json() for p in plans]
            assert first[0]["count"] == 112 and all(
                x["status"] == "released" for x in first
            )
            assert (await b.get("/history")).json()["items"] == []
            near = dict(
                BRIEF, all=[BRIEF["all"][0], dict(BRIEF["all"][1], value="5.8")]
            )
            assert (await b.post("/questions", json=near)).json()["status"] == "refused"
            second = [
                (await b.post("/questions", json=p)).json() for p in reversed(plans)
            ]
            assert first == list(reversed(second))
            assert len((await a.get("/history")).json()["items"]) == len(plans)
            await role(b, "officer")
            assert (await b.post("/questions", json=BRIEF)).status_code == 403
            decisions = (await b.get("/decisions")).json()["items"]
            assert {x["status"] for x in decisions} == {
                "released",
                "below_minimum",
                "small_difference",
            }
            assert all(x["who"] == "Data import" for x in decisions)
            await role(a, "admin")
            assert len((await a.get("/admin/members")).json()) == 4
            assert (await a.post("/admin/invite", json={})).status_code == 404
            assert (await a.get("/health")).status_code == 403
            assert (await a.get("/docs")).status_code == 403
            for h in (
                {"Origin": "https://other.test"},
                {"Host": "other.test"},
                {"x-forwarded-proto": "http"},
                {"Sec-Fetch-Site": "cross-site"},
            ):
                assert (
                    await a.post("/demo", json={"role": "manager"}, headers=h)
                ).status_code == 403
            assert (
                await a.post(
                    "/questions",
                    content=b'{"sex":"M","sex":"F"}',
                    headers={"content-type": "application/json"},
                )
            ).status_code == 422

    asyncio.run(race())


def test_visitor_quota_is_transactional(exhibition):
    browser = secrets.token_bytes(32)
    sessions = [secrets.token_bytes(32) for _ in range(3)]
    with reader(exhibition, SITE, "public") as db:
        for token in sessions:
            db.execute(
                "SELECT quorum_api.visit('researcher',%s,%s,%s)",
                (token, browser, token),
            )
        version = db.execute(
            "SELECT quorum_api.ai_status(%s)->>'version'", (sessions[0],)
        ).fetchone()[0]

    def draft(i):
        with reader(exhibition, SITE, "public") as db:
            return db.execute(
                "SELECT quorum_api.new_draft(%s,'Count people with asthma',%s)",
                (sessions[i % 3], int(version)),
            ).fetchone()[0]

    with ThreadPoolExecutor(8) as pool:
        assert sum(x is not None for x in pool.map(draft, range(40))) == 30
    with reader(exhibition, SITE, "public") as db:
        assert db.execute(
            "SELECT quorum_api.allowance(%s)", (sessions[2],)
        ).fetchone() == ("visitor_limit",)


def test_public_dispatch_and_daily_ceiling(exhibition, monkeypatch):
    app = application(SITE, exhibition, 0, True, public_host="tour.test")
    monkeypatch.setenv("OPENAI_API_KEY", "simulation")
    sent = []

    async def respond(req):
        sent.append(req.url.host)
        if len(sent) > 1:
            raise httpx.ReadTimeout("simulated timeout")
        return httpx.Response(200, json=ASK)

    real = httpx.AsyncClient

    async def run():
        async with client(app) as a, client(app) as b:
            await role(a)
            await role(b)
            async with client(app, "192.0.2.47") as other:
                await role(other)
                prior = (
                    await other.post(
                        "/drafts", json={"question": "Count patients with asthma"}
                    )
                ).json()
            monkeypatch.setattr(
                httpx,
                "AsyncClient",
                lambda **kw: real(transport=httpx.MockTransport(respond), **kw),
            )

            async def begin(user):
                return (
                    await user.post(
                        "/drafts",
                        json={"question": "Count patients with hypertension"},
                    )
                ).json()

            d = await begin(a)
            url = "/drafts/" + d["id"] + "/step"
            assert (await b.post(url, json={"revision": 0})).json()[
                "state"
            ] == "gave_up"
            step = (await a.post(url, json={"revision": 0})).json()
            assert step["state"] == "needs_answer" and sent == ["api.openai.com"]
            assert (await b.get("/ai/activity")).json() == []
            await role(b, "officer")
            assert (await b.get("/ai/activity")).json() == []
            await role(b)
            pending = [await begin(c) for c in (a, b)]
            # Simulate a near-exhausted day. Leave capacity for one reservation.
            with connect() as db:
                db.execute(
                    "INSERT INTO quorum_private.ai_spend(draft,revision,micros) SELECT %s,i,6000 FROM generate_series(1001,1165) i",
                    (prior["id"],),
                )
            try:
                await asyncio.gather(
                    *(
                        user.post(
                            "/drafts/" + item["id"] + "/step", json={"revision": 0}
                        )
                        for user, item in zip((a, b), pending, strict=True)
                    )
                )
                assert len(sent) == 2
                assert (await begin(b))["reason"] == "daily_limit"
                assert (await b.post("/questions", json=BRIEF)).json()["count"] == 112
            finally:
                with connect() as db:
                    db.execute(
                        "DELETE FROM quorum_private.ai_spend WHERE draft=%s AND revision>1000",
                        (prior["id"],),
                    )

    asyncio.run(run())


def test_network_quota_survives_cookie_deletion(exhibition, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "simulation")
    app = application(SITE, exhibition, 0, True, public_host="tour.test")

    async def run():
        async with client(app, "2001:db8:1::1") as c:

            async def start():
                return (
                    await c.post(
                        "/drafts", json={"question": "Count patients with asthma"}
                    )
                ).json()

            await role(c)
            for _ in range(29):
                assert (await start())["state"] == "thinking"
            c.cookies.clear()
            c.headers.update(
                {"x-quorum-peer": "2001:db8:1::2", "x-forwarded-for": "192.0.2.5"}
            )
            await role(c)
            burst = await asyncio.gather(*(start() for _ in range(6)))
            assert sum(x.get("reason") == "network_limit" for x in burst) == 5
            c.cookies.clear()
            await role(c)
            assert (await start())["reason"] == "network_limit"
            assert (await c.post("/questions", json=BRIEF)).json()["count"] == 112
            c.cookies.clear()
            c.headers["x-quorum-peer"] = "2001:db8:2::1"
            await role(c)
            assert (await start())["state"] == "thinking"

    asyncio.run(run())


def test_redirects_never_downgrade(exhibition):
    app = application(SITE, exhibition, 0, True, public_host="tour.test")

    async def run():
        async with client(app) as c:
            assert (await c.head("/")).status_code == 200
            # Simulate the Unix socket hop without trusting arbitrary proxy headers.
            for path in ("app", "demo", "drafts", "questions"):
                method = "GET" if path == "app" else "POST"
                response = await c.request(
                    method,
                    "http://tour.test/" + path + "/",
                    json={} if method == "POST" else None,
                )
                assert response.status_code == 307
                assert response.headers["location"] == "https://tour.test/" + path

    asyncio.run(run())


def test_public_network_expiry_and_followups(exhibition):
    peer = secrets.token_bytes(32)
    ticket = secrets.token_bytes(32)
    with reader(exhibition, SITE, "public") as db:
        db.execute(
            "SELECT quorum_api.visit('researcher',%s,%s,%s)", (ticket, ticket, peer)
        )
        v = int(
            db.execute(
                "SELECT quorum_api.ai_status(%s)->>'version'", (ticket,)
            ).fetchone()[0]
        )
        drafts = [
            db.execute(
                "SELECT quorum_api.new_draft(%s,'Count patients with asthma',%s)",
                (ticket, v),
            ).fetchone()[0]
            for _ in range(2)
        ]
    with connect() as db:
        db.execute(
            "INSERT INTO quorum_private.ai_spend(draft,revision,micros) SELECT %s,i,500 FROM generate_series(1,60) i",
            (drafts[0],),
        )
    try:
        with reader(exhibition, SITE, "public") as db:
            assert db.execute(
                "SELECT quorum_api.allowance(%s)", (ticket,)
            ).fetchone() == ("network_limit",)
            assert db.execute(
                "SELECT quorum_api.claim_draft(%s,%s,0,NULL)", (ticket, drafts[1])
            ).fetchone() == (None,)
            assert db.execute(
                "SELECT quorum_api.draft(%s,%s)->'data'->>'reason'", (ticket, drafts[1])
            ).fetchone() == ("network_limit",)
        with connect() as db:
            db.execute(
                "UPDATE quorum_private.visitors SET joined=now()-interval '49 hours' WHERE network=%s",
                (peer,),
            )
        with reader(exhibition, SITE, "public") as db:
            db.execute("SELECT quorum_api.ai_clean()")
        with connect() as db:
            assert db.execute(
                "SELECT count(*) FROM quorum_private.visitors WHERE network=%s", (peer,)
            ).fetchone() == (0,)
    finally:
        with connect() as db:
            db.execute(
                "DELETE FROM quorum_private.ai_spend WHERE draft=%s", (drafts[0],)
            )


def test_landing_matches_real_counter(exhibition):
    import json
    from pathlib import Path

    from scripts.demo_landing import examples

    expected = json.loads(Path("web/src/landing.json").read_text())
    assert examples(exhibition) == expected


def test_profile_relationships():
    from quorum.invented import PROFILE, groups, pathways

    # Measure the generated population, allowing for groups of 10–15.
    rows = [
        s for s, (_, people) in zip(pathways(), groups(), strict=True) for _ in people
    ]

    def frequency(name, group):
        return 100 * sum(name in row for row in group) / len(group)

    for name, target in PROFILE["population"].items():
        assert abs(frequency(name, rows) - target) < 3
    for diabetic in (False, True):
        subset = [r for r in rows if ("diabetes" in r) == diabetic]
        for name, rates in PROFILE["with_diabetes"].items():
            assert abs(frequency(name, subset) - rates[diabetic]) < 5
        for name in ("insulin", "metformin"):
            assert (
                abs(frequency(name, subset) - PROFILE["treatment"][name][diabetic]) < 5
            )
    assert set(PROFILE) == {
        "population",
        "with_diabetes",
        "labs",
        "treatment",
        "followup",
        "followup_peaks",
    }
    for spec in PROFILE["labs"].values():
        assert all(
            len(values) == 19 and values == sorted(values)
            for values in spec["percentiles"]
        )


def test_empty_demo_then_loaded_folder(tmp_path, monkeypatch):
    from uuid import UUID

    from quorum.api import Server, reviewer_site
    from quorum.load import load
    from tests.test_questions import generate

    for name in (
        "DATABASE_URL",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
        "QUORUM_KEY_FILE",
    ):
        monkeypatch.delenv(name, raising=False)
    root = tmp_path / "operator"
    monkeypatch.setenv("QUORUM_HOME", str(root))
    default = UUID(int=0)
    assert reviewer_site(SITE) == (SITE, False)
    site, invented = reviewer_site(default)
    assert (site, invented) == (SITE, True)
    assert not (root / "pg").exists()

    async def verify(server, expected, marker):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app),
            base_url=f"http://127.0.0.1:{server.server_port}",
        ) as c:
            html = (await c.get("/")).text
            assert marker in html and 'class="hero wrap"' in html
            assert ("data-invented" in html) == (expected == 112)
            assert (
                await c.post("/demo", json={"role": "researcher"})
            ).status_code == 200
            assert (await c.post("/questions", json=BRIEF)).json()["count"] == expected

    with Server(site, 0, True, invented=True) as server:
        asyncio.run(verify(server, 112, "4,000 invented patients"))
    monkeypatch.setenv("QUORUM_HOME", str(root))
    files = tmp_path / "fixture"
    files.mkdir()
    generate(files, 40)
    load(files, default)
    assert reviewer_site(default) == (default, False)
    with Server(default, 0, True) as server:
        asyncio.run(verify(server, 40, "Using your loaded folder"))
