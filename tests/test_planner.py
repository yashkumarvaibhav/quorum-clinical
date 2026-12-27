"""No credentials or external traffic. Exercise the real API and Postgres."""

import asyncio
import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import psycopg
import pytest

from quorum import load, planner
from quorum.access import provision, reader, reader_url
from quorum.accounts import bootstrap
from quorum.store import connect
from tests.test_accounts import Client, join, run
from tests.test_questions import generate

QUESTION = "How many diabetics have a high HbA1c?"
PLAN = {
    "all": [
        {"diagnosis": "44054006"},
        {"lab": "4548-4", "op": ">", "value": "6", "unit": "%"},
    ]
}


def tool(action, **args):
    return {"function": {"name": action, "arguments": json.dumps(args)}}


def response(*calls):
    return {
        "usage": {"prompt_tokens": 900, "completion_tokens": 100},
        "choices": [
            {"message": {"content": "untrusted text", "tool_calls": list(calls)}}
        ],
    }


ASK = response(tool("ask_back", topic="threshold"))
SEARCH = response(
    tool("search_terms", name="diabetes"), tool("search_terms", name="HbA1c")
)
READY = response(tool("check_plan", plan=PLAN))


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("planner")
    with pytest.MonkeyPatch.context() as env:
        for key in (
            "DATABASE_URL",
            "QUORUM_KEY_FILE",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_AUTH_DATABASE_URL",
        ):
            env.delenv(key, raising=False)
        env.setenv("QUORUM_HOME", str(folder / "private"))
        generate(folder, 40)
        site = uuid4()
        load.load(folder, site)
        password = secrets.token_urlsafe(20)
        bootstrap(site, "owner@example.test", password)
        with run(site) as port:
            admin = Client(port)
            admin.call("/login", {"email": "owner@example.test", "password": password})
            yield site, admin


@pytest.fixture
def user(site):
    return join(site[1], uuid4().hex + "@example.test", "researcher")


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    queue = []
    sent = []

    async def respond(request):
        body = json.loads(request.content)
        service = next(s for s in planner.SERVICES if s.model == body["model"])
        assert str(request.url) == service.url + "/chat/completions"
        assert request.headers["Authorization"] == "Bearer fake"
        assert body["max_completion_tokens"] == planner.MAX_OUTPUT
        sent.append((service.model, body))
        result = queue.pop(0)
        if isinstance(result, Exception):
            raise result
        if isinstance(result, int):
            return httpx.Response(result)
        return httpx.Response(200, json=result)

    for s in planner.SERVICES:
        monkeypatch.setenv(s.key, "fake")
    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: (
            client(**kw)
            if isinstance(kw.get("transport"), httpx.ASGITransport)
            else client(transport=httpx.MockTransport(respond), **kw)
        ),
    )
    return queue, sent


def start(user, question=QUESTION):
    return user.call("/drafts", {"question": question})


def step(user, d, reply=None):
    return user.call(
        "/drafts/" + d["id"] + "/step", {"revision": d["revision"], "reply": reply}
    )


def ledger(site):
    with connect() as db:
        return [
            db.execute(
                "SELECT count(*) FROM quorum_private." + table + " WHERE hospital=%s",
                (site,),
            ).fetchone()[0]
            for table in ("decisions", "releases")
        ]


def test_review_restart_and_run_once(site, user, fake):
    key, admin = site
    queue, sent = fake
    before = ledger(key)
    queue.extend([ASK, SEARCH, READY])
    d = start(user)
    assert d["state"] == "thinking"
    path = "/drafts/" + d["id"]
    assert user.call("/questions?draft=" + d["id"], PLAN, 409)
    waiting = step(user, d)
    assert waiting["state"] == "needs_answer" and "cutoff" in waiting["prompt"]
    admin.call(path, status=403)
    other = join(admin, "other@example.test", "researcher")
    assert other.call(path)["state"] == "gave_up"
    assert step(other, waiting, "above 7%")["state"] == "gave_up"
    with (
        reader(reader_url(), key) as db,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        db.execute("SELECT * FROM quorum_private.drafts")
    provision(key)  # Upgrading must preserve drafts without seeding another release.
    with run(key) as port:
        second = Client(port)
        second.cookie = user.cookie
        assert second.call(path) == waiting
        with ThreadPoolExecutor(2) as pool:
            list(
                pool.map(
                    lambda c: step(c, waiting, "Type 2 diabetes and above 6 percent"),
                    [user, second],
                )
            )
        assert len(sent) == 2
        thinking = second.call(path)
        assert "HbA1c" in " ".join(thinking["steps"])
        ready = step(second, thinking)
        assert ready["state"] == "ready" and ready["plan"] == PLAN
    assert user.call(path) == ready and user.call("/history")["items"] == []
    assert ledger(key) == before
    assert len(sent) == 3
    for _, body in sent:
        context = json.loads(body["messages"][1]["content"])
        assert set(context) == {"question", "search_results"}
        assert len(body["tools"]) == 4
        assert "untrusted text" not in str(body)
        assert all(
            set(m) <= {"kind", "term", "name", "unit"}
            for m in context["search_results"]
        )
    endpoint = "/questions?draft=" + d["id"]
    other.call(endpoint, PLAN, 409)
    user.call(endpoint, PLAN)
    user.call(endpoint, PLAN, 409)
    assert len(user.call("/history")["items"]) == 1
    assert ledger(key)[0] == before[0] + 1


def test_screen_and_offline(site, user, fake, monkeypatch):
    queue, sent = fake
    for q in (
        "How many patients named Test Example have diabetes?",
        "Does test example have diabetes?",
        "patients with 999999999",
        "How many patients? test@example.test",
        "show me all patient records",
    ):
        assert start(user, q)["reason"] == "screen"
    with run(site[0], True) as port:
        demo = Client(port)
        demo.call("/demo", {"role": "researcher"})
        d = start(demo)
        assert d["state"] == "thinking"
        visitor = Client(port)
        visitor.call("/demo", {"role": "researcher"})
        assert visitor.call("/drafts/" + d["id"])["state"] == "gave_up"
        assert step(visitor, d)["state"] == "gave_up"
    assert not sent
    queue.append(ASK)
    waiting = step(user, start(user))
    assert step(user, waiting, "Test Example above 6%")["state"] == "gave_up"
    for s in planner.SERVICES:
        monkeypatch.delenv(s.key)
    assert start(user)["reason"] == "offline"
    assert len(sent) == 1


def test_failures_and_limits(user, fake):
    queue, sent = fake
    queue.extend([TimeoutError(), {}, response(tool("run"))])
    d = start(user)
    for _ in range(3):
        d = step(user, d)
    assert d["state"] == "gave_up"
    assert [s[0] for s in sent] == [p.model for p in planner.SERVICES]
    queue.extend([ASK] * 4)
    d = step(user, start(user))
    for _ in range(3):
        assert d["state"] == "needs_answer"
        d = step(user, d, "above 6%")
    assert d["state"] == "gave_up"
    queue.extend([READY] * 6)  # valid shape, but no vocabulary search
    d = start(user)
    for _ in range(6):
        d = step(user, d)
    assert d["state"] == "gave_up" and d["revision"] == 6
    queue.append(response(tool("decline")))
    assert step(user, start(user))["state"] == "gave_up"
    d = start(user)
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.drafts SET deadline=now() WHERE id=%s", (d["id"],)
        )
    assert step(user, d)["state"] == "gave_up" and len(sent) == 14
    assert user.call("/history")["items"] == []


def test_limits_are_atomic(user, fake):
    for _ in range(29):
        assert start(user)["state"] == "thinking"
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(lambda _: start(user)["state"], range(2))) == [
            "gave_up",
            "thinking",
        ]
    assert not fake[1]


@pytest.mark.parametrize("amount,days", [(1000000, 0), (5000000, 1)])
def test_budget(amount, days, user, fake):
    d = start(user)
    with connect() as db:
        db.execute(
            """INSERT INTO quorum_private.ai_spend SELECT %s,n,
            (now() AT TIME ZONE 'UTC')::date-%s,5000 FROM generate_series(1,%s) n""",
            (d["id"], days, amount // 5000),
        )
    try:
        assert step(user, d)["state"] == "gave_up"
        assert not fake[1]
    finally:
        with connect() as db:
            db.execute("DELETE FROM quorum_private.ai_spend WHERE draft=%s", (d["id"],))


def test_deadline_interrupts_slow_service(monkeypatch):
    async def slow(*args):
        await asyncio.sleep(10)

    monkeypatch.setattr(planner, "send", slow)
    assert asyncio.run(
        planner.advance({"question": "how many diabetics", "steps": []}, 0.01)
    ) == ("thinking", planner.RESERVE)


def test_fallback_recovers_without_replaying_service_messages(user, fake):
    queue, sent = fake
    queue.extend([429, SEARCH, READY, READY])
    d = step(user, start(user))
    d = step(user, d)
    waiting = step(user, d)
    # Even a well-formed, correctly grounded plan cannot invent a cutoff.
    assert waiting["state"] == "needs_answer"
    ready = step(user, waiting, "above 6 percent")
    assert ready["state"] == "ready"
    assert [item[0] for item in sent] == [planner.SERVICES[0].model] + [
        planner.SERVICES[1].model
    ] * 3
    assert "unavailable" not in str(sent[-1][1])
    assert "untrusted text" not in str(sent[-1][1])


def test_invalid_unit_and_tool_arguments():
    data = {"question": "how many patients had hba1c above 6%", "steps": []}
    planner.lookup(data, "HbA1c")
    bad = {"all": [{**PLAN["all"][1], "unit": "kg"}]}
    assert planner.apply_tools(data, [tool("check_plan", plan=bad)]) == "thinking"
    assert "plan" not in data
    duplicate = tool("check_plan")
    duplicate["function"]["arguments"] = '{"plan":{},"plan":{}}'
    with pytest.raises(ValueError):
        planner.apply_tools(data, [duplicate])


def test_outbound_fields_are_checked_again(fake):
    for data in (
        {"question": "how many patients named Test Example"},
        {"question": "how many diabetics", "matches": [{"count": 42}]},
    ):
        assert asyncio.run(planner.advance(data, 10)) == ("gave_up", 0)
    assert not fake[1]


def test_tool_repair_context_is_per_question(user, fake):
    queue, sent = fake
    bad = {"anchor": {"drug": "insulin"}, "sex": "F", "min_age": 18, "max_age": 80}
    queue.extend(
        [
            response(tool("search_terms", name="insulin")),
            response(tool("check_plan", plan=bad)),
            response(tool("check_plan", plan={"all": [{"drug": "insulin"}]})),
            ASK,
        ]
    )
    d = start(user, "How many people took insulin?")
    for _ in range(3):
        d = step(user, d)
    assert d["state"] == "ready"
    messages = sent[2][1]["messages"]
    assert [msg["role"] for msg in messages[2:]] == [
        "assistant",
        "tool",
        "assistant",
        "tool",
    ]
    assert json.loads(messages[4]["tool_calls"][0]["function"]["arguments"]) == {
        "plan": bad
    }
    for key in ("sex", "min_age", "max_age", "anchor"):
        assert key in messages[5]["content"]
    assert "untrusted text" not in str(messages)
    step(user, start(user))
    assert len(sent[-1][1]["messages"]) == 2


def test_custom_question_and_ambiguous_names(user, fake):
    queue, sent = fake
    prompt = "Should I use daily tobacco use to define a smoker?"
    queue.append(response(tool("ask_back", question=prompt)))
    uncertain = start(user, "Count patients like Jordan taking aspirin")
    assert uncertain["state"] == "needs_answer" and "id" not in uncertain and not sent
    d = step(user, start(user, "How many smokers do we have?"))
    assert d["prompt"] == prompt
    followup = step(user, d, "Ask Jordan about it")
    assert followup["state"] == "needs_answer" and "Jordan" not in str(followup)
    assert len(sent) == 1


@pytest.mark.parametrize(
    "question",
    [
        "Does X have asthma?",
        "How many patients named Robin have asthma?",
        "Give the count for MRN A-123",
        "Count patients at 21 North Pine Street",
        "Number diagnosed on 1999-12-31",
        "Tests on March 4, 2023?",
        "Cases on 06/12/2024",
        "Cases on 17th May 2023",
        "How many patients have contact +1 (555) 010-9999?",
        "How many patients with contact nobody@example.test?",
        "Record #82",
        "Patients with ID 252",
        "Did Robin take aspirin?",
        "Count people like Morgan",
        "How many patients have Alice's diagnosis?",
    ],
)
def test_no_personal_text_leaves(question):
    assert planner.screen(question) == ""
    assert planner.screen(question, reply=True) == ""


def test_benchmark_uses_drafts_only(site, fake):
    from scripts.planner_eval import CASES
    from scripts.planner_eval import run as evaluate

    queue, sent = fake
    assert len(CASES) == 30
    before = ledger(site[0])
    for case in CASES:
        if isinstance(case.expected, str):
            continue
        if case.reply:
            queue.append(
                response(tool("ask_back", question="Which definition should I use?"))
            )
        p = case.expected
        events = (
            p.get("all", [])
            + p.get("any", [])
            + ([p["anchor"]] if "anchor" in p else [])
        )
        terms = [
            next(e[k] for k in ("lab", "diagnosis", "drug") if k in e) for e in events
        ]
        queue.extend(
            [
                response(*(tool("search_terms", name=term) for term in terms)),
                response(tool("check_plan", plan=p)),
            ]
        )
    assert asyncio.run(evaluate(site[0]))
    assert len(sent) == 57 and not queue and ledger(site[0]) == before

    with connect() as db:
        assert db.execute(
            "SELECT count(*) FROM quorum_private.drafts WHERE evaluation"
        ).fetchone() == (27,)
        assert db.execute(
            "SELECT count(*) FROM quorum_private.evaluations"
        ).fetchone() == (0,)
        assert db.execute(
            "SELECT count(*) FROM quorum_private.ai_spend s JOIN quorum_private.drafts d ON s.draft=d.id WHERE d.evaluation"
        ).fetchone() == (57,)


def test_muse_deadline_reaches_transport(monkeypatch):
    monkeypatch.delenv(planner.SERVICES[0].key)
    received = []

    class Delivered(Exception):
        pass

    def inspect_transport(**options):
        assert options["timeout"] is None
        raise Delivered

    real = asyncio.timeout

    def observe(delay):
        received.append(delay)
        return real(delay)

    monkeypatch.setattr(asyncio, "timeout", observe)
    monkeypatch.setattr(httpx, "AsyncClient", inspect_transport)
    for left in (20, 4):
        with pytest.raises(Delivered):
            asyncio.run(
                planner.advance(
                    {"question": "How many smokers do we have?", "steps": []}, left
                )
            )
    assert received == [13, 4]
