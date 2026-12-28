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
from tests.draft_examples import example, intent, plain
from tests.test_accounts import Client, join, run
from tests.test_questions import generate

QUESTION = "How many diabetics have a high HbA1c?"
PLAN = {
    "all": [
        {"diagnosis": "44054006"},
        {"lab": "4548-4", "op": ">", "value": "6", "unit": "%"},
    ]
}


def response(action, **args):
    if action == "plan":
        args = {"intent": intent(args["plan"]), "topic": None}
    return {
        "usage": {"prompt_tokens": 900, "completion_tokens": 100},
        "choices": [{"message": {"content": json.dumps(dict(action=action, **args))}}],
    }


ASK = response("ask", topic="threshold")
READY = response("plan", plan=plain(PLAN, ["diabetics", ["HbA1c", "above 6 percent"]]))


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
            officer = join(admin, "officer@example.test", "officer")
            admin.call("/admin/ai", {"version": 0, "service": "openai"})
            officer.call(
                "/officer/ai",
                {
                    "version": 1,
                    "service": "openai",
                    "draft_hours": 24,
                    "sent_hours": 168,
                },
            )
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
    queue.append(READY)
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
        assert len(sent) == 1
        ready = second.call(path)
        assert "HbA1c" in " ".join(ready["steps"])
        assert ready["state"] == "ready" and ready["plan"] == PLAN
    assert user.call(path) == ready and user.call("/history")["items"] == []
    assert ledger(key) == before
    assert len(sent) == 1
    for _, body in sent:
        context = json.loads(body["messages"][1]["content"])
        assert set(context) <= {"question", "clarifications"}
        assert body["response_format"]["json_schema"]["strict"] is True
        assert "tools" not in body and "untrusted text" not in str(body)
    assert context["clarifications"] == [waiting["prompt"]]
    assert [ready["question"][a:b] for a, b in ready["sources"]["all.1"]] == [
        "HbA1c",
        "above 6 percent",
    ]
    endpoint = "/questions?draft=" + d["id"]
    other.call(endpoint, PLAN, 409)
    user.call(endpoint, {"all": [PLAN["all"][0]]}, 409)
    assert not user.call("/history")["items"]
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
    assert not sent


def test_failures_and_limits(user, fake):
    queue, sent = fake
    for fault in (TimeoutError(), {}, response("run")):
        queue.append(fault)
        d = step(user, start(user, "Count people with asthma"))
        assert d["state"] == "gave_up"
    assert [item[0] for item in sent] == [planner.SERVICES[0].model] * 3
    queue.append(
        response(
            "plan",
            plan={
                "all": [
                    {"drug": "insulin", "words": "insulin"},
                    {"lab": "unknown", "words": "missing"},
                ]
            },
        )
    )
    d = step(user, start(user, "How many took insulin and had a lab test?"))
    assert d["state"] == "gave_up" and d["revision"] == 1
    assert d["partial"] == {"all": [{"drug": "insulin"}]} and "plan" not in d
    assert user.call("/drafts/" + d["id"]) == d
    queue.append(response("decline"))
    assert (
        step(user, start(user, "Count people with asthma"))["reason"] == "unsupported"
    )
    d = start(user)
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.drafts SET deadline=now() WHERE id=%s", (d["id"],)
        )
    assert step(user, d)["state"] == "gave_up" and len(sent) == 5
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


def test_deadline_interrupts_slow_service():
    async def slow(*args):
        await asyncio.sleep(10)

    assert asyncio.run(
        planner.advance(
            {"question": "how many diabetics", "steps": []}, 0.01, dispatch=slow
        )
    ) == ("gave_up", planner.RESERVE)


def test_no_provider_retry(user, fake):
    queue, sent = fake
    queue.append(429)
    d = step(user, start(user, "Count men with asthma"))
    assert d["state"] == "gave_up"
    assert step(user, d)["state"] == "gave_up"
    assert len(sent) == 1


def test_invalid_unit_and_duplicate_arguments():
    data = {"question": "how many patients had hba1c above 6%", "steps": []}
    bad = {
        "all": [
            {
                "lab": "HbA1c",
                "words": "hba1c above 6%",
                "op": ">",
                "value": "6",
                "unit": "kg",
            }
        ]
    }
    assert planner.check(data, bad) == "gave_up"
    assert "plan" not in data and "unit" in data["issues"][0]
    assert planner.interpret(data, '{"action":"plan","plan":{},"plan":{}}') == "gave_up"
    assert "duplicate" in data["issues"][0]


def test_outbound_fields_are_checked_again(fake):
    for data in (
        {"question": "how many patients named Test Example"},
        {"question": "how many diabetics", "matches": [{"count": 42}]},
    ):
        assert asyncio.run(planner.advance(data, 10)) == ("gave_up", 0)
    assert not fake[1]


def test_no_repair_context(user, fake):
    queue, sent = fake
    queue.extend(
        [
            response(
                "plan",
                plan={
                    "anchor": {"drug": "insulin", "words": "insulin"},
                    "min_age": 18,
                    "age_words": "untrusted text",
                },
            ),
            ASK,
        ]
    )
    d = step(user, start(user, "How many people took insulin?"))
    assert d["state"] != "ready" and len(sent) == 1
    step(user, start(user, "Count people with anemia"))
    assert len(sent) == 2
    for _, body in sent:
        assert "untrusted text" not in str(body)
        assert "check" not in json.loads(body["messages"][1]["content"])


def test_custom_question_and_ambiguous_names(user, fake):
    queue, sent = fake
    prompt = "Should I use daily tobacco use to define a smoker?"
    queue.append(response("ask", topic="smoking"))
    uncertain = start(user, "Count patients like Jordan taking aspirin")
    assert uncertain["state"] == "needs_answer" and "id" not in uncertain and not sent
    d = step(user, start(user, "How many smokers do we have?"))
    assert d["prompt"] == prompt
    followup = step(user, d, "Ask Jordan about it")
    assert followup["state"] == "needs_answer" and "Jordan" not in str(followup)
    assert not sent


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
        queue.append(response("plan", plan=example(case)))
    assert asyncio.run(evaluate(site[0]))
    assert len(sent) == 27 and not queue and ledger(site[0]) == before

    with connect() as db:
        assert db.execute(
            "SELECT count(*) FROM quorum_private.drafts WHERE evaluation"
        ).fetchone() == (27,)
        assert db.execute(
            "SELECT count(*) FROM quorum_private.evaluations"
        ).fetchone() == (0,)
        assert db.execute(
            "SELECT count(*) FROM quorum_private.ai_spend s JOIN quorum_private.drafts d ON s.draft=d.id WHERE d.evaluation"
        ).fetchone() == (30,)


def test_muse_deadline_reaches_transport(monkeypatch):
    monkeypatch.delenv(planner.SERVICES[0].key)
    received = []

    class Delivered(Exception):
        pass

    async def inspect_transport(service, body):
        assert service == planner.SERVICES[1]
        raise Delivered

    real = asyncio.timeout

    def observe(delay):
        received.append(delay)
        return real(delay)

    monkeypatch.setattr(asyncio, "timeout", observe)
    for left in (20, 4):
        with pytest.raises(Delivered):
            asyncio.run(
                planner.advance(
                    {"question": "Count patients with asthma", "steps": []},
                    left,
                    service=planner.SERVICES[1],
                    dispatch=inspect_transport,
                )
            )
    assert received == [13, 4]


@pytest.mark.parametrize(
    "question",
    [
        "What is the average BMI?",
        "What share have asthma?",
        "What percentage of people have diabetes?",
        "How many people died with asthma?",
        "How many people live in this city?",
        "How many stopped taking insulin?",
    ],
)
def test_unsupported_question_declined(user, fake, question):
    draft = step(user, start(user, question))
    assert draft["state"] == "gave_up" and draft["reason"] == "unsupported"
    assert "partial" not in draft and not fake[1]


def test_partial_after_one_call_requires_separate_manual_plan(user, fake):
    queue, sent = fake
    queue.extend(
        [response("plan", plan={"all": [{"diagnosis": "asthma", "words": "asthma"}]})]
        * 3
    )
    draft = start(user, "Count patients with asthma and hypertension")
    draft = step(user, draft)
    assert len(sent) == 1 and draft["state"] == "gave_up"
    assert "plan" not in draft and draft["partial"] == {
        "all": [{"diagnosis": "195967001"}]
    }
    assert not user.call("/history")["items"]
    endpoint = "/questions?draft=" + draft["id"]
    corrected = {"all": [*draft["partial"]["all"], {"diagnosis": "59621000"}]}
    assert "hypertension" in " ".join(draft["missing"])
    user.call(endpoint, draft["partial"], 409)
    user.call(endpoint, corrected, 409)
    assert not user.call("/history")["items"]
    user.call("/questions", corrected)
    assert len(user.call("/history")["items"]) == 1


def test_measurement_cases_and_reservation(site, fake):
    from scripts.planner_eval import CASES, canonical, spent
    from scripts.planner_eval import run as measure
    from scripts.planner_forty import CASES as forty

    assert len(forty) == len({case.question for case in forty}) == 40
    assert not {case.question for case in forty} & {case.question for case in CASES}
    assert all(canonical(case.expected) for case in forty)
    before = spent()
    with pytest.raises(RuntimeError, match="spending limit"):
        asyncio.run(measure(site[0], CASES[:1], before + planner.RESERVE - 1))
    assert spent() == before and not fake[1]
    queue, sent = fake
    queue.extend([response("plan", plan=example(CASES[0]))] * 31)
    assert asyncio.run(measure(site[0], CASES[:1] * 31))
    assert len(sent) == 31 and spent() > before


def test_unknown_word_in_question_and_reply_stays_local(user, fake):
    _, sent = fake
    suggestion = start(user, "Count patients with goutt")
    assert suggestion["prompt"] == "Did you mean gout?" and "id" not in suggestion
    waiting = step(user, start(user))
    again = step(user, waiting, "above 6 percent for zentivo quorel")
    assert again["state"] == "needs_answer" and "zentivo" not in str(again)
    assert not sent


def test_conflict_cannot_run_or_trigger_repair(user, fake):
    queue, sent = fake
    queue.append(
        response(
            "plan",
            plan={
                "sex": "M",
                "sex_words": "women",
                "all": [{"diagnosis": "asthma", "words": "asthma"}],
            },
        )
    )
    d = step(user, start(user, "Count women with asthma"))
    assert d["state"] == "needs_answer" and "women" in d["conflicts"]
    assert "plan" not in d and "partial" not in d
    user.call(
        "/questions?draft=" + d["id"],
        {"sex": "M", "all": [{"diagnosis": "195967001"}]},
        409,
    )
    assert step(user, d, "men")["state"] == "gave_up"
    assert len(sent) == 1


def test_model_followup_needs_real_reply_only(user, fake):
    queue, sent = fake
    queue.extend(
        [
            response("ask", topic="timing"),
            response(
                "plan",
                plan={
                    "all": [
                        {
                            "lab": "HbA1c",
                            "latest": True,
                            "words": ["HbA1c", "Latest only"],
                        }
                    ]
                },
            ),
        ]
    )
    waiting = step(user, start(user, "Count patients with HbA1c on file"))
    assert waiting["choices"] == ["Any time", "Latest only"]
    assert len(sent) == 1
    rejected = step(user, waiting, "Latest only for zorvek")
    assert rejected["unrecognized"] and rejected["revision"] == waiting["revision"]
    assert len(sent) == 1
    ready = step(user, rejected, "Latest only")
    assert ready["state"] == "ready" and ready["plan"]["all"][0]["latest"]
    assert len(sent) == 2 and "zorvek" not in str(sent)
    assert step(user, waiting, "Latest only") == ready and len(sent) == 2


def test_one_click_only_approves_displayed_proposal(user, fake):
    queue, sent = fake
    queue.append(
        response(
            "plan",
            plan={
                "sex": "M",
                "sex_words": "women",
                "all": [{"diagnosis": "asthma", "words": "asthma"}],
            },
        )
    )
    d = step(user, start(user, "Count women with asthma"))
    assert d["summary"] == ["Recorded sex · Male", "Required · Asthma"]
    endpoint = "/drafts/" + d["id"] + "/step"
    assert user.call(endpoint, {"revision": 0, "confirm": True}) == d
    assert (
        user.call(
            endpoint, {"revision": d["revision"], "confirm": True, "reply": "women"}
        )
        == d
    )
    approved = user.call(endpoint, {"revision": d["revision"], "confirm": True})
    assert approved["confirmed"] and approved["plan"] == {
        "sex": "M",
        "all": [{"diagnosis": "195967001"}],
    }
    assert approved["question"] == "Count women with asthma" and len(sent) == 1
    assert user.call(endpoint, {"revision": d["revision"], "confirm": True}) == approved
    assert user.call("/history")["items"] == []


def test_blocked_quantity_cannot_be_confirmed(user, fake):
    queue, sent = fake
    queue.append(
        response(
            "plan",
            plan={
                "sex": "M",
                "sex_words": "women",
                "all": [
                    {
                        "lab": "glucose",
                        "op": ">",
                        "value": 125,
                        "words": "glucose above 110",
                    }
                ],
            },
        )
    )
    d = step(user, start(user, "Count women with glucose above 110"))
    assert "summary" not in d and "plan" not in d
    checked = user.call(
        "/drafts/" + d["id"] + "/step", {"revision": d["revision"], "confirm": True}
    )
    assert checked == d and len(sent) == 1


def test_previous_filter_checks_cannot_authorize_a_count(user, fake):
    queue, _ = fake
    queue.append(READY)
    waiting = step(user, start(user))
    ready = step(user, waiting, "Type 2 diabetes and above 6 percent")
    assert ready["state"] == "ready"
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.drafts SET data=jsonb_set(data,'{compiled}','5') WHERE id=%s",
            (ready["id"],),
        )
    assert user.call("/drafts/" + ready["id"])["reason"] == "expired"
    user.call("/questions?draft=" + ready["id"], ready["plan"], 409)
    assert user.call("/history")["items"] == []


def test_one_tap_catalog_choices_and_no_match(user, fake):
    queue, sent = fake
    for q in ["patients with dengue", "patients with arthritis and newword"]:
        d = start(user, q)
        assert "id" not in d and not d.get("choices") and not d.get("correction")
    d = start(user, "women with arthritis and gout")
    assert len(d["choices"]) == 4 and "id" not in d and not sent
    chosen = next(q for q in d["choices"] if "knee" in q)
    queue.append(
        response(
            "plan",
            plan={
                "sex": "F",
                "sex_words": "women",
                "all": [
                    {
                        "diagnosis": "knee osteoarthritis",
                        "words": "knee osteoarthritis",
                    },
                    {"diagnosis": "gout", "words": "gout"},
                ],
            },
        )
    )
    ready = step(user, start(user, chosen))
    assert ready["plan"]["all"] == [
        {"diagnosis": "239873007"},
        {"diagnosis": "90560007"},
    ]
    assert len(sent) == 1


def test_local_search_never_dispatches_input_or_appends_it_to_reply(user, fake):
    queue, sent = fake
    for q in (
        "Count patients with ADHD named Test Example",
        "How many women had an ACL tear and zentivo?",
        "How many patients were shot twice?",
        "How many patients had a fever above 39 and below 41?",
    ):
        d = start(user, q)
        assert not d.get("id") and not d.get("choices") and not d.get("correction")
    draft = start(user, "How many women tore their ACL?")
    assert draft["state"] == "needs_answer" and not draft.get("id") and not sent
    (choice,) = draft["choices"]
    assert choice == "How many women had a diagnosis of ACL injury?"
    ready = step(user, start(user, choice))
    assert ready["state"] == "ready" and ready["question"] == choice
    assert ready["plan"] == {"all": [{"diagnosis": "444470001"}], "sex": "F"}
    ((a, b),) = ready["sources"]["all.0"]
    assert choice[a:b] == "ACL injury"
    assert not sent
    assert "Recognized exact catalog wording locally" in ready["steps"]
    # A qualifier outside the template must still be interpreted.
    queue.append(ASK)
    qualified = "How many women had a diagnosis of ACL injury after first aspirin?"
    step(user, start(user, qualified))
    assert len(sent) == 1
    context = json.loads(sent[0][1]["messages"][1]["content"])
    assert context["question"].casefold() == qualified.casefold()
    assert "tore" not in json.dumps(context).casefold()
    waiting = step(user, start(user))
    assert not step(user, waiting, "Zentivo tore their ACL").get("choices")
    assert len(sent) == 1
