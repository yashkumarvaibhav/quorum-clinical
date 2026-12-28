"""Independent language changes keep the same evidence and outbound boundary."""

import asyncio

import pytest

from quorum import planner
from quorum.choices import definitions
from quorum.phrases import render
from quorum.screening import screen
from tests.test_casual import check, held
from tests.test_planner import response


def test_age_reference_is_an_explicit_replacement():
    q = "How many women over 60 have arthritis of the knee?"
    (chosen,) = definitions(q)["choices"]
    assert "first diagnosis" in chosen and not definitions(chosen)
    raw = {
        "anchor": {
            "diagnosis": "Osteoarthritis of knee",
            "words": "Osteoarthritis of knee",
        },
        "sex": "F",
        "sex_words": "women",
        "min_age": 61,
        "age_words": "over 60",
    }
    state, data = check(chosen, raw)
    assert state == "ready" and data["plan"] == {
        "sex": "F",
        "min_age": 61,
        "anchor": {"diagnosis": "239873007"},
    }
    held(chosen, dict(raw, min_age=60))
    assert not definitions("women over 60 with gout and asthma")
    assert not definitions("women over 60 with gout in Reading")


def test_preposition_needs_a_clinical_complement():
    q = "How many people suffer from depression?"
    assert screen(q) and "have major depression" in render(q).text
    for suffix in [
        "Reading",
        "Maine",
        "Allegra",
        "Camila",
        "Jordan",
        "Zerantia",
        "depression in Reading",
    ]:
        q = "people suffering from " + suffix
        assert not screen(q) and not screen(q, reply=True)


def test_attached_cutoff_reaches_dispatch_and_is_verified():
    q = "How many people had low iron saturation, below 15%?"
    lab = {
        "lab": "iron saturation",
        "words": "low iron saturation, below 15%",
        "value": "15",
        "op": "<",
        "source_unit": "%",
    }

    async def send(*_):
        return response("plan", plan={"all": [lab]})

    data = {"question": q, "steps": []}
    assert asyncio.run(planner.advance(data, 15, dispatch=send))[0] == "ready", data
    assert data["plan"] == {
        "all": [{"lab": "2502-3", "op": "<", "value": "15", "unit": "%"}]
    }
    held(q, {"all": [dict(lab, op="<=")]})
    held(q, {"all": [dict(lab, value="14")]})


@pytest.mark.parametrize(
    "q",
    [
        "low iron saturation",
        "low LDL and glucose below 15 mg/dL",
        "high LDL below 5",
        "low BMI and age under 50",
        "elevated glucose and LDL over 90 mg/dL",
    ],
)
def test_another_quantity_is_not_a_cutoff(q):
    assert planner.needs_cutoff(q)


def test_later_cannot_be_weakened_or_reversed():
    q = "patients with asthma who later had a stroke"
    a = {"diagnosis": "asthma", "words": "asthma"}
    b = {"diagnosis": "stroke", "words": "stroke"}
    held(q, {"all": [a, b]})
    held(q, {"anchor": b, "all": [dict(a, when="after", words=q)]})
