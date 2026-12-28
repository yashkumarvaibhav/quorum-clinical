"""Synthetic altered plans, paired evidence and privacy regressions."""

import asyncio

import pytest

from quorum import planner
from quorum.drafts import view
from quorum.language import alternative
from quorum.phrases import render
from quorum.screening import normalize, screen
from tests.draft_examples import intent
from tests.test_planner import response
from tests.test_review import judge

ASTHMA = {"diagnosis": "asthma", "words": "asthma"}
MET = {"drug": "metformin", "words": "metformin"}


def check(q, plan):
    return judge(render(normalize(q)).text, intent(plan))


def held(question, plan):
    state, data = check(question, plan)
    assert state != "ready" and "pending_confirmation" not in data
    assert "plan" not in data


@pytest.mark.parametrize(
    "phrase",
    [
        "kids with asthma",
        "elderly patients with asthma",
        "children with asthma",
        "asthma patients under 16",
        "asthma in boys",
        "recurrent asthma",
        "asthma on medication?",
        "asthma on therapy",
        "asthma for a year",
        "asthma and positive test",
        "people with repeated asthma",
        "patients with asthma recently",
        "patients with asthma at baseline",
        "patients with asthma and other diagnoses",
        "patients with asthma and a zentivo condition",
        "patients with asthma and anemia",
        "patients with arthritis and asthma",
        "patients with asthma who received antibiotics",
        "patients with asthma on a beta blocker",
        "patients with asthma who used a rescue inhaler",
        "patients with asthma who had ferritin checked",
        "patients with asthma and no other conditions",
        "asthma among women or men",
        "severe asthma",
        "patients with asthma twice",
        "people with asthma in the last month",
        "niños con asthma",
        "Kinder mit asthma",
        "enfants avec asthma",
        "crianças com asthma",
        "bachche with asthma",
    ],
)
def test_missing_criterion_cannot_be_approved(phrase):
    held("Count " + phrase, {"all": [ASTHMA]})


@pytest.mark.parametrize(
    "phrase",
    [
        "doubled their metformin dose",
        "halved their metformin",
        "stopped taking metformin",
        "took metformin daily",
        "started metformin and then switched drugs",
        "are currently taking metformin",
        "took metformin twice",
        "took metformin on separate days",
        "increased their metformin dosage",
        "took metformin in the last year",
        "changed their metformin",
        "took metformin with a new drug",
        "received metformin in ward zentivo",
    ],
)
def test_occurrence_cannot_explain_an_unsupported_restriction(phrase):
    held("How many patients " + phrase + "?", {"all": [MET]})


@pytest.mark.parametrize("days", [180, 181, 360])
def test_duplicate_duration_needs_one_matching_bound_window(days):
    q = f"Count asthma within 6 months, so {days} days, after first metformin"
    plan = {
        "anchor": MET,
        "all": [
            dict(ASTHMA, words="asthma within 6 months", when="after", within_days=180)
        ],
    }
    if days == 180:
        st, data = check(q, plan)
        assert st == "ready" and data["plan"]["all"][0]["within_days"] == 180
        held(q.replace(", so", " or"), plan)
        held(q.replace(", so", ", then"), plan)
    else:
        held(q, plan)


@pytest.mark.parametrize(
    "text,op",
    [
        ("not above", "<="),
        ("not below", ">="),
        ("not greater than", "<="),
        ("not under", ">="),
    ],
)
def test_negated_limit_preserves_inclusion(text, op):
    q = "How many had BMI " + text + " 40?"
    lab = {"lab": "BMI", "words": render(q).text, "op": op, "value": 40}
    assert check(q, {"all": [lab]})[0] == "ready"
    held(q, {"all": [dict(lab, op=op[0])]})
    held(q, {"all": [dict(lab, exclude=True)]})


def test_age_at_first_event_and_minimum_repetition():
    q = "How many had a first heart attack before the age of 50?"
    plan = {
        "anchor": {"diagnosis": "heart attack", "words": "first heart attack"},
        "max_age": 49,
        "age_words": "under 50",
    }
    st, d = check(q, plan)
    assert st == "ready" and d["plan"]["max_age"] == 49
    held(q, dict(plan, max_age=50))
    for text in ("at least twice", "at least two times", "twice or more"):
        st, d = check("Count metformin " + text, {"all": [dict(MET, min_count=2)]})
        assert st == "ready" and d["plan"]["all"][0]["min_count"] == 2
    for text in ("at most twice", "exactly twice", "only twice"):
        held("Count metformin " + text, {"all": [dict(MET, min_count=2)]})


def test_abbreviations_and_actual_source_coordinates():
    q = "Count patients with AFib and CHF on Plavix"
    raw = {
        "all": [
            {"diagnosis": "AFib", "words": "Atrial fibrillation"},
            {"diagnosis": "CHF", "words": "Chronic congestive heart failure"},
            {"drug": "clopidogrel", "words": "Clopidogrel"},
        ]
    }

    async def complete(service, body):
        return response("plan", plan=raw)

    d = {"question": q, "steps": []}
    assert asyncio.run(planner.advance(d, 10, dispatch=complete))[0] == "ready"
    assert [q[a:b] for spans in d["sources"].values() for a, b in spans] == [
        "AFib",
        "CHF",
        "Plavix",
    ]
    assert d["plan"]["all"] == [
        {"diagnosis": "49436004"},
        {"diagnosis": "88805009"},
        {"drug": "clopidogrel"},
    ]


def test_hindi_preposition_does_not_move_first_to_next_event():
    for q in (
        "Pehle epilepsy diagnosis se pehle clopidogrel prescribed hua tha",
        "epilepsy ke pehle clopidogrel prescribed",
    ):
        assert "before first epilepsy" in render(q).text
        held(
            q,
            {
                "anchor": {"drug": "clopidogrel", "words": "clopidogrel"},
                "all": [
                    {
                        "diagnosis": "epilepsy",
                        "words": "before first epilepsy",
                        "when": "before",
                    }
                ],
            },
        )


@pytest.mark.parametrize(
    "q",
    [
        "How many patients stopped taking warfarin after a qzorvik?",
        "Count patients with asthma and zentivo",
        "Count patients with asthma after a quickly?",
        "Count patients with asthma or an pleasee",
        "Latest only unknown and insulin",
        "Any time zentivo without gout",
        "Count patients with asthma for the plsss",
    ],
)
def test_suggestion_never_truncates_a_clinical_phrase(q):
    assert alternative(q, reply=True) is None


def test_previous_review_cannot_authorize_dropped_criteria():
    for state, key in [("ready", "compiled"), ("needs_answer", "pending_confirmation")]:
        assert (
            view("earlier", {"state": state, "data": {key: 2}})["reason"] == "expired"
        )


@pytest.mark.parametrize(
    "q",
    [
        "Mark has CHF",
        "Uma got gout",
        "Inka got asthma",
        "Quick has diabetes",
        "Count people with gout for So",
        "AFib with Quick",
        "CHF with Quick pls",
        "Pat has gout",
        "Count people with Afib, rose",
        "Plavix for Mark",
        "Rose took Plavix",
        "How many patients with Afib named Example?",
        "CHF with qzorvik",
        "afib in unknownabc",
    ],
)
def test_known_short_forms_cannot_authorize_a_name(q):
    for line in (q, "Count patients with gout\n" + q):
        with pytest.raises(ValueError):
            planner.payload(planner.SERVICES[0], {"question": line})
    assert not screen(q)


INSIDE = planner.Service("QUORUM_INTERNAL_KEY", "http://localhost/test", "test", 0, 0)


@pytest.mark.parametrize(
    "question,corrected,event",
    [
        (
            "how many ppl got gout",
            "how many people got gout",
            {"diagnosis": "gout", "words": "gout"},
        ),
        (
            "ldl btw 100 and 130",
            "ldl between 100 and 130",
            {
                "lab": "LDL",
                "words": "ldl between 100 and 130",
                "op": ">=",
                "value": 100,
                "upper_op": "<=",
                "upper_value": 130,
            },
        ),
    ],
)
def test_inside_asks_before_using_a_rewrite(question, corrected, event):
    calls = []

    async def send(service, body):
        calls.append(body)
        return response("plan", plan={"all": [event]})

    def advance(data):
        return asyncio.run(planner.advance(data, 10, service=INSIDE, dispatch=send))[0]

    data = {"question": question, "steps": []}
    assert advance(data) == "needs_answer"
    assert data["choices"] == [corrected] and not calls
    changed = dict(data, question=question + "\nCount patients with asthma")
    assert advance(changed) != "ready" and not calls
    data["question"] += "\n" + corrected
    assert advance(data) == "ready" and len(calls) == 1
    assert data["question"] == corrected
    assert data["sources"]["all.0"] == [
        [corrected.index(event["words"]), len(corrected)]
    ]
    if "lab" in event:
        assert data["plan"]["all"][0]["upper_value"] == "130"


def test_inside_correction_does_not_drop_an_earlier_criterion():
    async def send(service, body):
        return response("plan", plan={"all": [ASTHMA]})

    data = {
        "question": "women with asthma\nppl with asthma",
        "steps": [],
        "topics": ["condition"],
    }
    assert (
        asyncio.run(planner.advance(data, 10, service=INSIDE, dispatch=send))[0]
        == "needs_answer"
    )
    data["question"] += "\n" + data["choices"][0]
    assert (
        asyncio.run(planner.advance(data, 10, service=INSIDE, dispatch=send))[0]
        != "ready"
    )
    assert data["question"].startswith("women with asthma\n")
    assert "pending_confirmation" not in data


def test_inside_asks_to_revise_unexplained_qualifier():
    async def send(service, body):
        return response("plan", plan={"all": [ASTHMA]})

    data = {"question": "people with zentivo asthma", "steps": []}
    assert (
        asyncio.run(planner.advance(data, 10, service=INSIDE, dispatch=send))[0]
        == "needs_answer"
    )
    assert data["revise"] and data["conflicts"] == ["zentivo"]
    assert "pending_confirmation" not in data


def test_translated_feminine_and_child_categories_are_preserved():
    for phrase in ("cuántas pacientes", "cuántas niñas", "quantas pacientes"):
        held(phrase + " con asthma", {"all": [ASTHMA]})


@pytest.mark.parametrize(
    "phrase",
    [
        "current asthma",
        "asthma active",
        "new asthma",
        "asthma on medication",
        "asthma a few times",
    ],
)
def test_other_restrictions_cannot_be_ignored(phrase):
    held(phrase, {"all": [ASTHMA]})


@pytest.mark.parametrize("service", [INSIDE, planner.SERVICES[0]])
def test_child_age_reply_must_supply_an_upper_bound_and_event(service):
    async def answer(service, body):
        return response(
            "plan", plan={"anchor": ASTHMA, "max_age": 17, "age_words": "under 18"}
        )

    data = {"question": "How many kids have asthma?", "steps": []}
    assert asyncio.run(planner.advance(data, 10, service=service, dispatch=answer)) == (
        "needs_answer",
        0,
    )
    assert data["topics"] == ["age"] and not data["choices"]
    changed = dict(
        data, question="children with asthma\n18 or older at first diagnosis"
    )
    assert (
        planner.check(
            changed, {"anchor": ASTHMA, "min_age": 18, "age_words": "18 or older"}
        )
        != "ready"
    )
    data["question"] += "\nunder 18 at first asthma diagnosis"
    assert (
        asyncio.run(planner.advance(data, 10, service=service, dispatch=answer))[0]
        == "ready"
    )
    assert data["plan"] == {"anchor": {"diagnosis": "195967001"}, "max_age": 17}


@pytest.mark.parametrize("name,term", [("low-density", "LDL"), ("high-density", "HDL")])
def test_density_is_part_of_the_lab_name(name, term):
    q = f"Count people with {name} lipoprotein cholesterol above 100 mg/dL"
    assert render(q).text == f"Count people with {term} above 100 mg/dL"
    held(q, {"all": [{"lab": term, "words": term}]})
