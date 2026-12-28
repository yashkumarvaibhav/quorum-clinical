"""Replay provider responses, including redundant first flags on starting events."""

import json
from pathlib import Path

import pytest

from quorum.phrases import render
from quorum.plan import Plan
from quorum.screening import screen
from scripts.planner_forty import CASES as ORIGINAL
from scripts.planner_new import CASES as ADDITIONAL
from tests.draft_examples import intent
from tests.test_review import judge

ASPIRIN = {"drug": "aspirin"}
STROKE = {"diagnosis": "230690007"}
GLUCOSE = {"lab": "2339-0"}
AGE = {"min_age": 45, "max_age": 55}
BAND = {
    "lab": "HbA1c",
    "op": ">=",
    "value": "6",
    "upper_op": "<=",
    "upper_value": "6.5",
}


def test_every_saved_anchor_accepts_explicit_first():
    corpus = (
        Path(__file__)
        .with_name("intent_cases.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    for case, line in zip(ORIGINAL + ADDITIONAL, corpus, strict=True):
        raw = json.loads(line)
        for event in raw["events"]:
            if (
                event["group"] == "anchor"
                and not event["latest"]
                and not event["comparison"]
            ):
                event["first"] = True
                state, data = judge(case.question, raw)
                assert state == "ready", case.question
                assert data["plan"] == case.expected, case.question


@pytest.mark.parametrize(
    ("question", "anchor", "extra", "expected"),
    [
        (
            "How many patients had a stroke within 30 days after their first aspirin?",
            {"drug": "aspirin", "words": "first aspirin"},
            {
                "all": [
                    {
                        "diagnosis": "stroke",
                        "words": "stroke within 30 days after",
                        "when": "after",
                        "within_days": 30,
                    }
                ]
            },
            {"anchor": ASPIRIN, "all": [dict(STROKE, when="after", within_days=30)]},
        ),
        (
            "Number of people under 40 when they first took simvastatin",
            {"drug": "simvastatin", "words": "first took simvastatin"},
            {"age_words": "under 40", "max_age": 39},
            {"anchor": {"drug": "simvastatin"}, "max_age": 39},
        ),
        (
            "Women between 45 and 55 at their first hypertension diagnosis",
            {"diagnosis": "hypertension", "words": "first hypertension diagnosis"},
            dict(AGE, age_words="between 45 and 55", sex="F", sex_words="Women"),
            dict(AGE, sex="F", anchor={"diagnosis": "59621000"}),
        ),
        (
            "How many patients took aspirin before their first glucose test?",
            {"lab": "glucose", "words": "first glucose test"},
            {"all": [{"drug": "aspirin", "when": "before", "words": "aspirin before"}]},
            {"anchor": GLUCOSE, "all": [dict(ASPIRIN, when="before")]},
        ),
        (
            "How many people were under 40 at their first ever stroke?",
            {"diagnosis": "stroke", "words": "first ever stroke"},
            {"age_words": "under 40", "max_age": 39},
            {"anchor": STROKE, "max_age": 39},
        ),
        (
            "How many were between 45 and 55 when they started insulin?",
            {"drug": "insulin", "words": "started insulin"},
            dict(AGE, age_words="45 and 55"),
            dict(AGE, anchor={"drug": "insulin"}),
        ),
        (
            "How many men were under 40 at their first Humalog prescription?",
            {"product": "Humalog", "words": "first Humalog prescription"},
            {"age_words": "under 40", "max_age": 39, "sex": "M", "sex_words": "men"},
            {"anchor": {"product": "865098"}, "max_age": 39, "sex": "M"},
        ),
        (
            "How many had a stroke in the first 30 days after taking aspirin?",
            {"drug": "aspirin", "words": "taking aspirin"},
            {
                "all": [
                    {
                        "diagnosis": "stroke",
                        "words": "stroke in the first 30 days after",
                        "when": "after",
                        "within_days": 30,
                    }
                ]
            },
            {"anchor": ASPIRIN, "all": [dict(STROKE, when="after", within_days=30)]},
        ),
        (
            "Count patients with HbA1c above 6% after their first BMI test",
            {"lab": "BMI", "words": "first BMI test"},
            {
                "all": [
                    {
                        "lab": "HbA1c",
                        "words": "HbA1c above 6% after",
                        "op": ">",
                        "value": 6,
                        "source_unit": "%",
                        "when": "after",
                    }
                ]
            },
            {
                "anchor": {"lab": "39156-5"},
                "all": [
                    {
                        "lab": "4548-4",
                        "when": "after",
                        "unit": "%",
                        "op": ">",
                        "value": "6",
                    }
                ],
            },
        ),
    ],
)
def test_implicit_and_explicit_anchor(question, anchor, extra, expected):
    assert screen(question)
    for first in (False, True):
        raw = intent(dict(extra, anchor=dict(anchor, first=first)))
        state, data = judge(question, raw)
        assert state == "ready", data
        assert data["plan"] == expected
        assert "anchor" in data["sources"]


def test_age_and_lab_between_are_independent():
    q = "Women between the ages of 45 and 55 at first aspirin with HbA1c between 6 and 6.5"
    assert screen(q)
    surface = render(q)
    plan = dict(
        AGE,
        age_words="aged between 45 and 55",
        sex="F",
        sex_words="Women",
        anchor=dict(ASPIRIN, words="first aspirin", first=True),
        all=[dict(BAND, words="HbA1c between 6 and 6.5")],
    )
    state, d = judge(surface.text, intent(plan))
    assert state == "ready", d
    assert d["plan"] == dict(
        AGE, sex="F", anchor=ASPIRIN, all=[dict(BAND, lab="4548-4", unit="%")]
    )
    a, b = surface.source(*d["sources"]["min_age"][0])
    assert q[a:b] == "between the ages of 45 and 55"
    for change in [
        {"max_age": 54},
        {"min_age": None},
        {"age_words": "45"},
        {"all": []},
        {"age_words": "6 and 6.5"},
    ]:
        state, d = judge(surface.text, intent(plan | change))
        assert state != "ready" and "pending_confirmation" not in d


@pytest.mark.parametrize(
    "change",
    [
        {"latest": True},
        {"op": ">", "value": 6},
        {"when": "after"},
        {"exclude": True},
        {"min_count": 2},
    ],
)
def test_anchor_flag_does_not_erase_conflicts(change):
    q = "How many patients were under 40 at their first HbA1c test?"
    raw = intent(
        {
            "anchor": {
                "lab": "HbA1c",
                "first": True,
                "words": "first HbA1c test",
                **change,
            },
            "max_age": 39,
            "age_words": "under 40",
        }
    )
    state, d = judge(q, raw)
    assert state != "ready" and "pending_confirmation" not in d
    with pytest.raises(ValueError):
        Plan.parse({"anchor": {"lab": "4548-4", "first": True}})


def test_lab_range_cannot_be_turned_into_an_age_range():
    q = "How many patients at first aspirin had BMI between 25 and 30?"
    raw = intent(
        {
            "anchor": dict(ASPIRIN, words="first aspirin", first=True),
            "min_age": 25,
            "max_age": 30,
            "age_words": "between 25 and 30",
            "all": [{"lab": "BMI", "words": "BMI"}],
        }
    )
    state, d = judge(q, raw)
    assert state != "ready" and "pending_confirmation" not in d


def test_age_does_not_imply_same_day_for_a_lab_range():
    q = "Women between 45 and 55 at first aspirin with HbA1c between 6 and 6.5"
    rule = dict(BAND, words="HbA1c between 6 and 6.5", when="same")
    plan = dict(
        AGE,
        age_words="between 45 and 55",
        sex="F",
        sex_words="Women",
        anchor=dict(ASPIRIN, words="first aspirin", first=True),
        all=[rule],
    )
    state, d = judge(q, intent(plan))
    assert state != "ready" and "pending_confirmation" not in d
    rule["words"] += " on the same day"
    state, d = judge(q + " on the same day", intent(plan))
    assert state == "ready" and d["plan"]["all"][0]["when"] == "same"


def test_first_marker_on_a_follow_up_lab_survives():
    q = "First HbA1c after first metformin above 6"
    event = {
        "lab": "HbA1c",
        "op": ">",
        "value": 6,
        "first": True,
        "when": "after",
        "words": q,
    }
    plan = {
        "anchor": {"drug": "metformin", "words": "first metformin", "first": True},
        "all": [event],
    }
    state, d = judge(q, intent(plan))
    assert state == "ready"
    assert d["plan"]["anchor"] == {"drug": "metformin"}
    assert d["plan"]["all"][0]["first"] is True
    event["first"] = False
    state, d = judge(q, intent(plan))
    assert state != "ready" and "pending_confirmation" not in d


def test_time_window_is_not_an_ordered_sequence():
    from quorum.planner import unsupported

    assert not unsupported("Stroke in the first two weeks after aspirin")
    assert unsupported("First two strokes after aspirin")
    assert unsupported("Last two days after aspirin")


def test_at_first_can_date_the_outcome_itself():
    plan = {
        "max_age": 49,
        "age_words": "under 50",
        "anchor": {"drug": "metformin", "words": "first metformin", "first": True},
        "all": [
            {
                "lab": "HbA1c",
                "words": "HbA1c above 7",
                "op": ">",
                "value": 7,
                "when": "same",
            }
        ],
    }
    for q, expected in [
        ("How many patients under 50 had HbA1c above 7 at first metformin?", "ready"),
        ("How many patients under 50 at first metformin had HbA1c above 7?", "gave_up"),
    ]:
        state, _ = judge(q, intent(plan))
        assert state == expected


@pytest.mark.parametrize("direction", ["before", "after"])
def test_window_does_not_request_an_ordinal(direction):
    q = f"Count patients with glucose above 140 mg/dL in the 7 days {direction} starting insulin."
    event = {
        "lab": "glucose",
        "op": ">",
        "value": "140",
        "source_unit": "mg/dL",
        "when": direction,
        "within_days": 7,
        "words": q,
    }
    plan = {
        "anchor": {"drug": "insulin", "words": "starting insulin", "first": True},
        "all": [event],
    }
    state, d = judge(q, intent(plan))
    assert state == "ready"
    assert d["plan"]["all"] == [
        dict(GLUCOSE, op=">", value="140", unit="mg/dL", when=direction, within_days=7)
    ]
    for flag in ("first", "latest"):
        state, d = judge(q, intent(dict(plan, all=[dict(event, **{flag: True})])))
        assert state != "ready" and "pending_confirmation" not in d
