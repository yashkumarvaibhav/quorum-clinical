"""Change one fact at a time in a plan. Tests never need an AI service."""

import pytest

from quorum import planner
from quorum.evidence import check_draft
from quorum.plan import BRIEF
from scripts.planner_eval import CASES
from tests.draft_examples import example, plain


@pytest.mark.parametrize("case", CASES[:27], ids=range(1, 28))
def test_requested_plan_is_possible(case):
    assert planner.screen(case.question)
    if case.reply:
        assert planner.screen(case.reply, reply=True)
    result = check_draft(case.question + "\n" + case.reply, example(case))
    assert not result.errors
    assert result.plan == case.expected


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
    plan = example(case)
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
    count = len(plan.get("all", [])) + int("anchor" in plan)
    quoted = plain(plan, [question] * count, question, question)
    assert planner.check(data, quoted) != "ready"
    assert "plan" not in data


def test_brief_still_parses():
    q = "How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?"
    assert planner.screen(q)
    raw = plain(
        BRIEF,
        [
            "started metformin",
            "type 2 diabetes",
            "at least one HbA1c above 5.7% after their first metformin date",
        ],
        "aged 18 or over",
    )
    assert not check_draft(q, raw).errors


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
def test_ordinary_words_in_local_vocabulary(question):
    from quorum.language import alternative

    if "folks" in question:
        assert not planner.screen(question)
        candidate, omitted = alternative(question)
        assert candidate == question.replace("folks", "people") and not omitted
        assert planner.screen(candidate)
    else:
        assert planner.screen(question)


def test_unknown_condition_cannot_disappear_from_pair():
    assert check_draft(
        "How many have asthma and anxiety?",
        {"all": [{"diagnosis": "asthma", "words": "asthma"}]},
    ).errors


def test_unit_mismatch_requires_clarification():
    data = {
        "question": "How many had hemoglobin below 11 mg/dL?",
        "steps": [],
        "matches": planner.REVIEWED,
    }
    assert planner.check(
        data, plain(CASES[8].expected, ["hemoglobin below 11 mg/dL"])
    ) in ("needs_answer", "gave_up")
    assert "unit" in data["issues"][0]


@pytest.mark.parametrize(
    "words", ["metformin", "take insulin", "", None, "insul", ["insulin", "yesterday"]]
)
def test_exact_event_words_required(words):
    result = check_draft(
        "Count those taking insulin", {"all": [{"drug": "insulin", "words": words}]}
    )
    assert result.errors and not result.plan and not result.sources


def test_local_check_points_to_similar_reviewed_names():
    data = {"question": "How many people have hypertension?", "steps": []}
    assert planner.check(
        data, {"all": [{"diagnosis": "hypertensoin", "words": "hypertension"}]}
    ) in ("needs_answer", "gave_up")
    feedback = data["issues"]
    assert "all[0]: unknown diagnosis" in feedback[0]
    assert "hypertension" in feedback[0].lower()
    assert "hypertensoin" not in str(feedback)


def test_spelled_window_and_repetition():
    words = "two HbA1c tests above 6% within three weeks after insulin"
    raw = {
        "anchor": {"drug": "insulin", "words": "insulin"},
        "all": [
            {
                "lab": "HbA1c",
                "op": ">",
                "value": 6,
                "min_count": 2,
                "within_days": 21,
                "when": "after",
                "words": words,
            }
        ],
    }
    result = check_draft("Count people with " + words, raw)
    assert not result.errors and result.plan["all"][0]["unit"] == "%"
    raw["all"][0]["within_days"] = 3
    assert check_draft(words, raw).errors


def test_lost_number_even_with_window_and_repeated_value():
    case = CASES[20]
    for extra in (" and 49", " and 12"):
        assert check_draft(case.question + extra, example(case)).errors


def test_reject_clipped_conflicting_unit_and_invented_group():
    raw = {
        "all": [
            {
                "lab": "hemoglobin",
                "op": "<",
                "value": "11",
                "words": "hemoglobin below 11",
            }
        ]
    }
    assert check_draft("Count hemoglobin below 11 mg/dL", raw).errors
    raw = {"any": [{"drug": d, "words": d} for d in ("insulin", "metformin")]}
    assert check_draft("Count patients on insulin and metformin", raw).errors


def test_no_suggested_limits_or_unscreened_choices():
    for topic, (prompt, choices) in planner.PROMPTS.items():
        data = {"question": "How many have asthma?"}
        assert (
            planner.interpret(
                data,
                '{"action":"ask","topic":"'
                + topic
                + '","question":"above 75?","choices":["above 75"]}',
            )
            == "needs_answer"
        )
        assert data["prompt"] == prompt and data["choices"] == choices
        assert (choices or topic == "unit") and all(
            planner.screen(c, reply=True) == c for c in choices
        )
        assert not any(ch.isdigit() for ch in prompt + " ".join(choices))


def test_worked_example_and_provider_settings():
    import json

    payload = planner.payload(planner.SERVICES[0], {"question": "Count patients."})
    assert payload["reasoning_effort"] == "low" and payload["store"] is False
    assert "reasoning_effort" not in planner.payload(
        planner.SERVICES[1], {"question": "Count patients."}
    )
    instructions = payload["messages"][0]["content"]
    question = json.loads(instructions.split("Example input: ")[1].splitlines()[0])
    answer = instructions.split("Example output: ")[1].splitlines()[0]
    data = {**question, "steps": []}
    assert planner.interpret(data, answer) == "ready"
    assert data["plan"]["max_age"] == 49
    assert data["plan"]["anchor"] == {"drug": "insulin"}


@pytest.mark.parametrize(
    "unit", ["mg/dL", "kg", "%", "cm", "mmol/L", "mg / dL", "mmHg"]
)
def test_clipping_cannot_hide_units(unit):
    question = "Count hemoglobin below 11 " + unit
    event = {"lab": "hemoglobin", "op": "<", "value": 11, "words": ["hemoglobin", "11"]}
    result = check_draft(question, {"all": [event]})
    assert not result.plan and "unit" in result.errors[0]


@pytest.mark.parametrize(
    "question,words,value",
    [
        ("HbA1c above 6.5%", "HbA1c above 6", 6),
        ("HbA1c above 8%", "HbA1c above 8%", 7),
        ("HbA1c below 7%", ["HbA1c", "7"], 7),
        ("HbA1c measured twice", "HbA1c measured twice", 2),
        ("HbA1c within 7 days", "HbA1c within 7 days", 7),
    ],
)
def test_changed_or_invented_limit_needs_repair(question, words, value):
    data = {"question": question, "steps": []}
    event = {"lab": "HbA1c", "op": ">", "words": words, "value": value}
    assert planner.check(data, {"all": [event]}) in ("needs_answer", "gave_up")
    assert data["issues"] and "partial" not in data


def test_single_age_cannot_also_supply_a_lab_threshold():
    question = "Count patients under 40 at first insulin with an LDL result"
    raw = {
        "anchor": {"drug": "insulin", "words": "insulin"},
        "max_age": 39,
        "age_words": "under 40",
        "all": [{"lab": "LDL", "words": question, "op": "<", "value": 40}],
    }
    result = check_draft(question, raw)
    assert result.errors and not result.plan and not result.sources


def test_clipped_age_and_changed_sex_are_errors_even_with_other_hints():
    question = "Count women under 40 who weighed over 80 kg at first insulin"
    raw = {
        "anchor": {"drug": "insulin", "words": "insulin"},
        "max_age": 40,
        "age_words": "40",
        "sex": "M",
        "sex_words": "women",
        "all": [
            {"lab": "weight", "words": "weighed over 80 kg", "op": ">", "value": 80}
        ],
    }
    data = {"question": question, "steps": []}
    assert planner.check(data, raw) in ("needs_answer", "gave_up")
    assert "max_age" in str(data["issues"])
    assert "sex" in str(data["issues"])
    assert not {"max_age", "sex"} & data["partial"].keys()
    assert "plan" not in data
    raw.update(max_age=39, sex="F")
    assert planner.check(data, raw) == "ready"
    assert data["hints"] and "feedback" not in data
    assert data["plan"]["all"][0]["value"] == "80"


def test_weak_evidence_preserves_reviewable_event_without_retry():
    question = "Count people whose latest LDL was 120 or more"
    data = {"question": question, "steps": []}
    event = {
        "lab": "LDL",
        "op": ">=",
        "value": 120,
        "words": "LDL was 120 or more",
        "latest": True,
    }
    assert planner.check(data, {"all": [event]}) == "ready"
    assert "repairs" not in data and data["hints"]
    assert data["plan"]["all"][0]["latest"]
    assert data["sources"]["all.0"] == [[question.index("LDL"), len(question)]]


def test_duplicate_anchor_and_single_alternative_keep_their_sources():
    question = "Count people with asthma after starting insulin"
    anchor = {"drug": "insulin", "words": "insulin"}
    raw = {
        "anchor": anchor,
        "all": [anchor],
        "any": [{"diagnosis": "asthma", "words": "asthma after", "when": "after"}],
    }
    result = check_draft(question, raw)
    assert not result.errors
    assert result.plan == {
        "anchor": {"drug": "insulin"},
        "all": [{"diagnosis": "195967001", "when": "after"}],
    }
    assert len(result.labels) == 2 and set(result.sources) == {"anchor", "all.0"}
