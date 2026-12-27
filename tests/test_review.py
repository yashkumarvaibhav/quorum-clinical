"""Replay synthetic interpretations and change one claim at a time. Never use a service."""

import asyncio
import json
from copy import deepcopy
from pathlib import Path

import pytest

from quorum import planner as p
from quorum.language import suggestion
from quorum.screening import screen
from scripts.planner_eval import canonical
from scripts.planner_forty import CASES as FIRST
from scripts.planner_new import CASES as SECOND
from scripts.planner_styles import CASES as STYLES
from tests.draft_examples import intent


def judge(q, raw):
    d = {"question": q, "steps": []}
    state = p.interpret(d, json.dumps({"action": "plan", "topic": None, "intent": raw}))
    assert ("plan" in d) == (state == "ready")
    return state, d


def mutations(raw):
    if raw["sex"]:
        yield raw | {"sex": "M" if raw["sex"] == "F" else "F"}
    for key in ("min_age", "max_age"):
        if raw[key] is not None:
            yield raw | {key: raw[key] + 1}
    events = raw["events"]
    for i, ev in enumerate(events):
        if ev["group"] != "anchor":
            yield raw | {"events": events[:i] + events[i + 1 :]}
        for key in ("exclude", "latest", "minimum_records", "comparison", "when"):
            copy = deepcopy(raw)
            row = copy["events"][i]
            if key == "comparison" and ev[key]:
                cmp = row[key]
                cmp["op"] = {">": ">=", ">=": ">", "<": "<=", "<=": "<", "=": ">"}[
                    cmp["op"]
                ]
            elif key == "when" and ev[key]:
                row[key] = {
                    "before": "after",
                    "after": "before",
                    "on_or_before": "on_or_after",
                    "on_or_after": "on_or_before",
                    "same": "after",
                }[ev[key]]
            elif (
                key == "exclude"
                and ev["group"] != "anchor"
                or key == "latest"
                and ev["kind"] == "lab"
                and ev["group"] != "anchor"
            ):
                row[key] = not ev[key]
            elif key == "minimum_records" and ev[key] and ev[key] > 1:
                row[key] = None
            else:
                continue
            yield copy


def test_corpus_and_every_changed_answer():
    cases = FIRST + SECOND
    assert len(cases) == 80 and len(STYLES) == 40
    assert len({c.question for c in cases + STYLES}) == 120
    for case in cases + STYLES:
        assert screen(case.question) and not p.unsupported(screen(case.question))
    lines = Path(__file__).with_name("intent_cases.jsonl").read_text().splitlines()
    failures = []
    count = 0
    for i, (case, line) in enumerate(zip(cases, lines, strict=True)):
        q = screen(case.question)
        raw = json.loads(line)
        state, d = judge(q, raw)
        assert state == "ready" and canonical(d["plan"]) == canonical(case.expected), (
            q,
            d,
        )
        for altered in mutations(raw):
            count += 1
            state, d = judge(q, altered)
            if state not in ("needs_answer", "gave_up"):
                failures.append((i, q, d["plan"]))
    assert count >= 248
    assert not failures, failures


@pytest.mark.parametrize(
    "text",
    [
        "Count patients with gout near zentivo quorel",
        "Count people with gout in bed 18",
        "Count people with gout in ward blix",
        "Count women with gout in zentivo village",
        "Count asthma cases at zentivo clinic",
        "Count patients with gout, zentivo quorel has gout",
        "above 100 mg/dL for zentivo quorel",
        "zentivo quorel has gout",
        "Count people with asthma including zorven quillby",
        "Ask Jordan about it",
        "Count men with gout in flat 8",
    ],
)
def test_closed_outbound(monkeypatch, text):
    async def fail(*args):
        pytest.fail("Unexpected provider request")

    monkeypatch.setattr(p, "send", fail)
    monkeypatch.setattr(p, "configured", lambda *_: 0)
    for q in [text, "Count people with high glucose\n" + text]:
        data = {"question": q, "steps": []}
        with pytest.raises(ValueError):
            p.payload(p.SERVICES[0], data)
        assert asyncio.run(p.advance(data, 12)) == ("gave_up", 0)


def test_local_correction_and_no_history_in_request():
    assert suggestion("Count people with goutt") == ("gout", "Count people with gout")
    q = "Count men with PSA above 4"
    body = p.payload(
        p.SERVICES[0],
        {"question": q, "feedback": {"attempt": "zentivo"}, "matches": []},
    )
    assert "Prostate specific Ag" in str(body) and "Pneumonia" not in str(body)
    assert "zentivo" not in str(body)


@pytest.mark.parametrize(
    "q",
    [
        "Count people who had asthma at least 30 days after first taking insulin.",
        "How many had a stroke more than 90 days after first taking aspirin?",
        "How many had a stroke while taking aspirin?",
        "Count people who took insulin and aspirin concurrently.",
        "How many people took metformin daily?",
        "Count patients prescribed aspirin and metformin in the same visit.",
    ],
)
def test_unavailable_operation_beats_a_plausible_plan(q):
    assert (
        judge(q, intent({"all": [{"drug": "aspirin", "words": "aspirin"}]}))[0]
        == "gave_up"
    )


@pytest.mark.parametrize("phrase", ["currently", "still", "right now"])
def test_current_requires_a_single_explicit_choice(monkeypatch, phrase):
    calls = []

    async def fake(service, body):
        calls.append(body)
        raw = intent({"all": [{"drug": "aspirin", "words": "aspirin"}]})
        return {
            "usage": {"prompt_tokens": 100, "completion_tokens": 100},
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {"action": "plan", "topic": None, "intent": raw}
                        )
                    }
                }
            ],
        }

    monkeypatch.setattr(p, "send", fake)
    monkeypatch.setattr(p, "configured", lambda *_: 0)
    d = {"question": f"How many people are {phrase} taking aspirin?", "steps": []}
    assert asyncio.run(p.advance(d, 10)) == ("needs_answer", 0) and not calls
    d["question"] += "\n" + d["choices"][0]
    assert asyncio.run(p.advance(d, 10))[0] == "ready" and len(calls) == 1
    assert "Any recorded prescription" in str(d["hints"])


@pytest.mark.parametrize(
    "tail",
    [
        "1234",
        "123-45",
        "at 1234",
        "in the 2026 group",
        "of 1042",
        "to 2399",
        "with a personal code 910",
        "in room 11",
        "near zentivo",
        "à zentivo",
        "für qwertinu",
        "de qwerla",
        "ke liye zentivo",
    ],
)
def test_unassigned_numbers_and_unknowns_never_reach_payload(tail):
    for line in (
        "Count women with gout ",
        "Count women with high glucose\nabove 8 mg/dL ",
    ):
        with pytest.raises(ValueError):
            p.payload(p.SERVICES[0], {"question": line + tail})


def test_confirmation_retains_source_words_and_does_not_rewrite():
    q = "How many women with asthma also had anemia?"
    raw = intent(
        {
            "sex": "M",
            "sex_words": "women",
            "all": [
                {"diagnosis": "asthma", "words": "asthma"},
                {"diagnosis": "anemia", "words": "anemia"},
            ],
        }
    )
    before = deepcopy(raw)
    state, d = judge(q, raw)
    assert state == "needs_answer" and "women" in d["conflicts"] and d["revise"]
    assert raw == before and "plan" not in d


def test_real_quotation_on_wrong_lab_or_scope_is_not_proof():
    q = "Count patients with LDL above 130 mg/dL and glucose below 100 mg/dL."
    raw = intent(
        {
            "all": [
                {
                    "lab": "LDL",
                    "op": "<",
                    "value": "100",
                    "words": ["LDL", "below 100 mg/dL"],
                },
                {
                    "lab": "glucose",
                    "op": ">",
                    "value": "130",
                    "words": ["glucose", "above 130 mg/dL"],
                },
            ]
        }
    )
    assert judge(q, raw)[0] == "needs_answer"
    q = "How many women had their first prescription for aspirin after a stroke?"
    raw = intent(
        {
            "sex": "F",
            "sex_words": "women",
            "anchor": {"diagnosis": "stroke", "words": "a stroke"},
            "all": [
                {
                    "drug": "aspirin",
                    "when": "after",
                    "words": "first prescription for aspirin after",
                }
            ],
        }
    )
    assert judge(q, raw)[0] == "needs_answer"
    q = "Count patients with glucose above 100 mg/dL and high LDL."
    raw = intent(
        {
            "all": [
                {
                    "lab": "glucose",
                    "op": ">",
                    "value": "100",
                    "words": "glucose above 100 mg/dL",
                },
                {"lab": "LDL", "words": "high LDL"},
            ]
        }
    )
    assert judge(q, raw)[0] == "needs_answer"


def test_nonenglish_excerpts_are_grounded_in_original_text():
    q = "Quantos homens tomaram insulina?"
    raw = intent(
        {
            "sex": "M",
            "sex_words": "men",
            "all": [{"drug": "insulin", "words": "took insulin"}],
        }
    )
    state, d = judge(q, raw)
    assert state == "ready"
    assert [q[a:b] for spans in d["sources"].values() for a, b in spans] == [
        "insulina",
        "homens",
    ]


def test_repetitions_bound_immediately_before_the_named_test():
    q = "Count women with at least three glucose tests above 100 mg/dL."
    raw = intent(
        {
            "sex": "F",
            "sex_words": "women",
            "all": [
                {
                    "lab": "glucose",
                    "words": "glucose tests above 100 mg/dL",
                    "op": ">",
                    "value": "100",
                    "min_count": 3,
                }
            ],
        }
    )
    state, d = judge(q, raw)
    assert state == "ready"
    assert "three" in [q[a:b] for a, b in d["sources"]["all.0"]]
    assert (
        judge(q.replace("three glucose", "three LDL tests and glucose"), raw)[0]
        != "ready"
    )


def test_translated_verb_with_shared_ingredient_spelling():
    q = "Wie viele Männer nehmen Insulin?"
    raw = intent(
        {
            "sex": "M",
            "sex_words": "men",
            "all": [{"drug": "insulin", "words": "take insulin"}],
        }
    )
    state, d = judge(q, raw)
    assert state == "ready"
    assert [q[a:b] for spans in d["sources"].values() for a, b in spans] == [
        "Insulin",
        "Männer",
    ]
