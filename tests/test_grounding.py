"""Change one fact at a time in a plan. Tests never need an AI service."""

from copy import deepcopy

import pytest

from quorum import planner
from quorum.grounding import validate
from quorum.plan import BRIEF, Plan
from scripts.planner_eval import CASES


@pytest.mark.parametrize("case", CASES[:27], ids=range(1, 28))
def test_requested_plan_is_possible(case):
    assert planner.screen(case.question)
    if case.reply:
        assert planner.screen(case.reply, reply=True)
    assert not validate(case.question + "\n" + case.reply, Plan.parse(case.expected))


@pytest.mark.parametrize(
    "field,value",
    [
        ("sex", None),
        ("sex", "M"),
        ("max_age", None),
        ("max_age", 40),
        ("min_age", 18),
        ("within_days", None),
        ("within_days", 7),
        ("min_count", None),
        ("min_count", 7),
        ("op", ">="),
        ("value", "60"),
        ("latest", True),
        ("when", "on_or_after"),
    ],
)
def test_changed_or_dropped_filter(field, value):
    case = CASES[22]
    plan = deepcopy(case.expected)
    event = plan if field in ("sex", "min_age", "max_age") else plan["all"][0]
    if value is None:
        del event[field]
    else:
        event[field] = value
    data = {"question": case.question, "steps": [], "matches": planner.REVIEWED}
    assert planner.check(data, plan) != "ready"


@pytest.mark.parametrize(
    "question,plan",
    [
        (
            "How many people took insulin?",
            {"anchor": {"drug": "insulin"}, "sex": "F", "min_age": 18, "max_age": 80},
        ),
        ("How many under 40 started insulin?", {"all": [{"drug": "insulin"}]}),
        (
            "Count people who took insulin or metformin",
            {"all": [{"drug": "insulin"}, {"drug": "metformin"}]},
        ),
        (
            "How many have asthma and hypertension?",
            {"all": [{"diagnosis": "195967001"}]},
        ),
        (
            "How many people had two HbA1c tests and insulin?",
            {"all": [{"lab": "4548-4"}, {"drug": "insulin", "min_count": 2}]},
        ),
        (
            "How many took insulin after metformin?",
            {
                "anchor": {"drug": "insulin"},
                "all": [{"drug": "metformin", "when": "after"}],
            },
        ),
        ("Count people with no recorded insulin", {"all": [{"drug": "insulin"}]}),
        (
            "Count those with hemoglobin below 9",
            {"all": [{"lab": "4548-4", "op": "<", "unit": "%", "value": "9"}]},
        ),
        (
            "How many people took metformin?",
            {"all": [{"drug": "metformin", "min_count": 2}]},
        ),
        (
            "How many people took metformin?",
            {"all": [{"drug": "metformin", "exclude": True}]},
        ),
        (
            "How many had HbA1c after insulin?",
            {
                "anchor": {"drug": "insulin"},
                "all": [{"lab": "4548-4", "within_days": 40, "when": "after"}],
            },
        ),
    ],
)
def test_unfaithful_plan_never_ready(question, plan):
    data = {"question": question, "steps": [], "matches": planner.REVIEWED}
    assert planner.check(data, plan) != "ready"
    assert "plan" not in data


def test_brief_still_parses():
    q = "How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?"
    assert planner.screen(q)
    assert not validate(q, Plan.parse(BRIEF))


@pytest.mark.parametrize(
    "question",
    [
        "How many smokers do we have?",
        "Roughly how many folks in the cohort were ever prescribed naproxen?",
        "How frequently was ferritin checked across the population?",
        "Did we have anyone with arthritis?",
        "Among our patients, how many received a beta blocker?",
        "How many folks aren't taking any antibiotics?",
        "Is there anyone whose glucose was measured twice?",
        "How many patients with asthma used a rescue inhaler?",
    ],
)
def test_ordinary_words_need_no_dictionary(question):
    assert planner.screen(question)


def test_unknown_condition_cannot_disappear_from_pair():
    assert validate(
        "How many have asthma and anxiety?",
        Plan.parse({"all": [{"diagnosis": "195967001"}]}),
    )


def test_unit_mismatch_requires_clarification():
    data = {
        "question": "How many had hemoglobin below 11 mg/dL?",
        "steps": [],
        "matches": planner.REVIEWED,
    }
    assert planner.check(data, CASES[8].expected) == "thinking"
    assert "unit" in data["trace"][0][2]["errors"][0]
