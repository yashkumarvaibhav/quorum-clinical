"""Independent mutations and boundaries beyond the 80 positive questions."""

import asyncio
import json

import pytest

from quorum import planner
from quorum.evidence import check_draft
from quorum.screening import screen
from scripts.planner_eval import canonical
from scripts.planner_forty import CASES as FIRST
from scripts.planner_new import CASES as SECOND
from tests.draft_examples import intent


def response(*events):
    return json.dumps(
        {"action": "plan", "topic": None, "intent": intent({"all": list(events)})}
    )


def test_two_disjoint_sets_all_supported():
    assert len(SECOND) == 40
    assert len({c.question for c in FIRST + SECOND}) == 80
    for case in FIRST + SECOND:
        assert canonical(case.expected)
        assert screen(case.question)
        assert not planner.unsupported(case.question)
    assert "Hypertension" in planner.shortlist(
        "hypertension"
    ) and "Asthma" not in planner.shortlist("hypertension")


@pytest.mark.parametrize(
    "lab,n,unit,want,canonical_unit",
    [
        ("height", "6", "feet", "182.88", "cm"),
        ("height", "72", "inches", "182.88", "cm"),
        ("height", "1.8", "m", "180", "cm"),
        ("weight", "160", "pounds", "72.5747792", "kg"),
        ("weight", "80", "kg", "80", "kg"),
        ("hemoglobin", "120", "g/L", "12", "g/dL"),
        ("glucose", "1100", "mg/L", "110", "mg/dL"),
        ("temperature", "104", "°F", "40", "Cel"),
        ("HbA1c", "48", "mmol/mol", "6.54304", "%"),
    ],
)
def test_original_measurement_survives_compilation(lab, n, unit, want, canonical_unit):
    q = f"Count patients with {lab} above {n} {unit}"
    assert screen(q)
    data = {"question": q, "steps": []}
    item = {"lab": lab, "op": ">", "value": n, "source_unit": unit, "words": q}
    assert planner.interpret(data, response(item)) == "ready"
    e = data["plan"]["all"][0]
    assert e["op"] == ">" and e["unit"] == canonical_unit
    assert (
        canonical(data["plan"])["all"][0]["value"]
        == canonical({"all": [{**e, "value": want}]})["all"][0]["value"]
    )
    if unit != canonical_unit:
        assert any(unit in line and canonical_unit in line for line in data["hints"])


@pytest.mark.parametrize(
    "lab,value,unit,claim",
    [
        ("height", "6", "feet", "cm"),
        ("height", "6", "cubits", None),
        ("height", "6", "kg", "kg"),
        ("height", "6", "feet and 2 inches", "feet"),
        ("glucose", "7", "mmol/L", "mmol/L"),
        ("HbA1c", "7", "mg/dL", None),
        ("hemoglobin", "110", "g/L", "g/dL"),
        ("temperature", "102", "°F", "°F"),
        ("weight", "70", "stones", None),
        ("height", "6", "ft/in", None),
    ],
)
def test_unknown_conflicting_clipped_or_nonrepresentable(lab, value, unit, claim):
    words = f"{lab} above {value}"
    d = {"question": words + " " + unit, "steps": []}
    e = {"lab": lab, "words": words, "op": ">", "value": value, "source_unit": claim}
    assert planner.interpret(d, response(e)) != "ready"
    assert "plan" not in d


def test_unit_followup_is_bound_locally(monkeypatch):
    monkeypatch.setattr(planner, "configured", lambda *_: 0)
    d = {"question": "Count patients with height above 6", "steps": []}
    e = {"lab": "height", "op": ">", "value": 6, "words": "height above 6"}
    assert planner.interpret(d, response(e)) == "needs_answer"
    assert d["topics"] == ["unit"]
    d["question"] += "\nfeet"
    assert asyncio.run(planner.advance(d, 10)) == ("ready", 0)
    assert d["plan"]["all"][0]["value"] == "182.88"
    assert len(d["sources"]["all.0"]) == 2


@pytest.mark.parametrize(
    "q",
    [
        "Count patients with BMI between 25 and 30",
        "Count patients whose first HbA1c result after metformin exceeded 7%",
        "Count people whose first result after starting insulin was high",
        "Count patients with exactly two insulin prescriptions",
        "Count patients with insulin on two distinct days",
    ],
)
def test_never_weaken(q):
    d = {"question": q, "steps": []}
    assert (
        planner.interpret(d, response({"drug": "insulin", "words": "insulin"}))
        == "gave_up"
    )
    assert d["reason"] == "unsupported" and "partial" not in d


def test_same_reading_is_not_two_occurrences():
    d = {"question": "Count people with BMI above 25 and BMI below 30", "steps": []}
    parts = [
        {"lab": "BMI", "words": "BMI above 25", "op": ">", "value": 25},
        {"lab": "BMI", "words": "BMI below 30", "op": "<", "value": 30},
    ]
    assert planner.interpret(d, response(*parts)) == "gave_up"
    assert d["reason"] == "unsupported"


def test_any_result_prevents_repeating_threshold():
    d = {"question": "Count patients with high glucose", "steps": []}
    ask = '{"action":"ask","topic":"threshold","intent":null}'
    assert planner.interpret(d, ask) == "needs_answer"
    d["question"] += "\nAny recorded result"
    assert planner.interpret(d, ask) == "gave_up"
    assert (
        planner.interpret(d, response({"lab": "glucose", "words": "glucose"}))
        == "ready"
    )
    assert d["plan"] == {"all": [{"lab": "2339-0"}]}


def test_unrelated_age_cannot_define_high():
    d = {
        "question": "Count patients aged 50 or older at first metformin use with high glucose",
        "steps": [],
    }
    assert (
        planner.interpret(d, response({"lab": "glucose", "words": "glucose"}))
        == "needs_answer"
    )


def test_reject_legacy_or_untrusted_shape():
    d = {"question": "Count people with asthma", "steps": []}
    for raw in (
        '{"action":"plan","plan":{}}',
        '{"action":"plan","intent":{"filters":"untrusted"},"topic":null}',
    ):
        assert planner.interpret(d, raw) == "gave_up"
        assert "untrusted" not in str(d)


@pytest.mark.parametrize(
    "q,raw",
    [
        (
            "Count patients without asthma who have anemia",
            {
                "all": [
                    {"diagnosis": "asthma", "words": "asthma"},
                    {
                        "diagnosis": "anemia",
                        "exclude": True,
                        "words": ["without", "anemia"],
                    },
                ]
            },
        ),
        (
            "Count patients with asthma following insulin",
            {
                "anchor": {"drug": "insulin", "words": "insulin"},
                "all": [
                    {
                        "diagnosis": "asthma",
                        "words": "asthma following",
                        "when": "before",
                    }
                ],
            },
        ),
        (
            "Count patients at least 50 at first metformin use",
            {
                "anchor": {"drug": "metformin", "words": "metformin"},
                "max_age": 50,
                "age_words": "at least 50",
            },
        ),
        (
            "Count patients with glucose at least 1 mg/dL",
            {"all": [{"lab": "glucose", "words": "glucose"}]},
        ),
        (
            "Count patients with asthma or anemia who took metformin",
            {
                "all": [{"diagnosis": "anemia", "words": "anemia"}],
                "any": [
                    {"diagnosis": "asthma", "words": "asthma"},
                    {"drug": "metformin", "words": "metformin"},
                ],
            },
        ),
    ],
)
def test_misassigned_scope(q, raw):
    assert check_draft(q, raw).errors


def test_units_do_not_hide_private_markers():
    assert screen("Count people with glucose above 7 mmol/L")
    assert not screen("Count people with glucose above 7 mmol/L named Example")
    assert not screen("Count people with asthma including zorven quillby")


def select_plan(question, event, anchor=None):
    plan = {"all": [dict(event, words=question)]}
    if anchor:
        plan["anchor"] = {"drug": anchor, "words": "first " + anchor}
    data = {"question": question, "steps": []}
    state = planner.interpret(
        data, json.dumps({"action": "plan", "topic": None, "intent": intent(plan)})
    )
    assert "pending_confirmation" not in data
    return data.get("plan") if state == "ready" else None


@pytest.mark.parametrize(
    "term,drug,op,word,value,code",
    [
        ("systolic", "lisinopril", "<", "under", "130", "8480-6"),
        ("HbA1c", "metformin", ">", "above", "6", "4548-4"),
    ],
)
def test_first_lab_selection(term, drug, op, word, value, code):
    q = f"first {term} after the first {drug} {word} {value}"
    assert screen(q)
    event = {"lab": term, "op": op, "value": value, "first": True, "when": "after"}
    plan = select_plan(q, event, drug)
    assert plan["anchor"] == {"drug": drug}
    assert plan["all"] == [
        dict(event, lab=code, unit="%" if term == "HbA1c" else "mm[Hg]")
    ]
    for change in [
        {"first": False},
        {"when": "before"},
        {"first": False, "latest": True},
        {"op": op + "="},
        {"value": "99"},
    ]:
        assert not select_plan(q, event | change, drug)
    assert not select_plan(
        q.replace("first", "second", 1), dict(event, first=False), drug
    )


def test_bound_evidence():
    q = "one HbA1c between 6 and 6.5"
    assert screen(q)
    event = {
        "lab": "HbA1c",
        "op": ">=",
        "value": "6",
        "upper_op": "<=",
        "upper_value": "6.5",
    }
    assert select_plan(q, event)["all"] == [dict(event, lab="4548-4", unit="%")]
    for change in [
        {"upper_value": "6.6"},
        {"op": ">"},
        {"upper_op": "<"},
        {"upper_unit": "%"},
    ]:
        assert not select_plan(q, event | change)
    for suffix in (" or higher", " or below", " mg/dL", " but only one result"):
        assert not select_plan(q + suffix, event)
    strict = q.replace("between", "strictly between")
    assert not select_plan(strict, event)
    assert select_plan(strict, dict(event, op=">", upper_op="<"))
    assert not select_plan(
        "Count patients whose first two HbA1c results were above 6",
        {"lab": "HbA1c", "op": ">", "value": 6, "min_count": 2},
    )
    assert (
        select_plan(
            "height between 5 and 6 feet",
            dict(event, lab="height", value=5, upper_value=6, upper_unit="feet"),
        )["all"][0]["upper_value"]
        == "182.88"
    )


def test_separate_day_evidence():
    event = {"drug": "insulin", "min_count": 2, "distinct_days": True}
    q = "Count patients with insulin on two distinct days"
    assert screen(q)
    assert select_plan(q, event) == {"all": [event]}
    assert not select_plan(q, dict(event, distinct_days=False))
    assert not select_plan(q.replace("two", "more than two"), event)
    assert not select_plan(q.replace("two", "at most two"), event)


@pytest.mark.parametrize(
    "q",
    [
        "first available HbA1c above 6",
        "first measured HbA1c above 6",
        "HbA1c above 6 on first measurement",
        "HbA1c above 6 on the second test",
    ],
)
def test_ordinal_cannot_disappear(q):
    assert screen(q)
    assert not select_plan(q, {"lab": "HbA1c", "op": ">", "value": 6})


def test_first_anchor_cannot_borrow_a_later_high():
    q = "Count patients whose first HbA1c result after metformin was above 6"
    weaker = {
        "anchor": {"lab": "HbA1c", "words": "first HbA1c"},
        "all": [
            {"drug": "metformin", "when": "before", "words": "metformin"},
            {"lab": "HbA1c", "op": ">", "value": 6, "words": q},
        ],
    }
    data = {"question": q, "steps": []}
    assert (
        planner.interpret(
            data,
            json.dumps({"action": "plan", "topic": None, "intent": intent(weaker)}),
        )
        == "gave_up"
    )
    assert "pending_confirmation" not in data
