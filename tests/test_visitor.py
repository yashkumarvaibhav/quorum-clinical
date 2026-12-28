"""Invented group phrasing and adversarial model responses, no network."""

import json

import pytest

from quorum import planner
from quorum.language import alternative
from quorum.phrases import render
from quorum.screening import screen


@pytest.mark.parametrize(
    "q",
    [
        "patients in Reading",
        "gout from maine",
        "women in Normal with asthma",
        "people in the city of Reading",
        "patients with Camila",
        "count patients on camila",
        "people with gout in Reading and asthma",
        "stroke at Normal",
        "Asma has diabetes",
        "patients with gout in austin",
        "count women with asthma in Leeds",
        "patients from Reading with bp over 155",
        "men with camila in their history",
        "patients with asthma for Mr Test",
        "Count patients with gout near York",
    ],
)
def test_names_and_places_stay_local(q):
    assert not screen(q) and not screen(q, reply=True)
    for line in (q, "Count people with gout\n" + q):
        with pytest.raises(ValueError):
            planner.payload(planner.SERVICES[0], {"question": line})


@pytest.mark.parametrize(
    "word",
    [
        "asmaa",
        "camilla",
        "Camilia",
        "kayleena",
        "gouty",
        "Goutt",
        "Gott",
        "scott",
        "ally",
        "aden",
        "Joan",
    ],
)
def test_no_medical_guess_for_near_names(word):
    for prefix in (
        "count patients with ",
        "count asthma cases for ",
        "count patients on ",
    ):
        assert not alternative(prefix + word)


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("count distinct patients who had gout", "distinct patients"),
        ("how many unique patients have gout", "unique patients"),
        ("for my assignment, how many patients had anemia?", "Please how many"),
        ("Quick question: how many patients have had asthma?", "Please how many"),
        ("hw many patients hav epilepsy", "how many patients have epilepsy"),
        ("gout diagnosed before 43", "under 43"),
        ("stroke before 60, how many", "under 60"),
        (
            "last blood pressure was over 150 systolic",
            "last systolic blood pressure was over 150",
        ),
        ("count people with stage 2 CKD", "Chronic kidney disease stage 2"),
    ],
)
def test_complete_phrases(q, expected):
    assert screen(q)
    body = planner.payload(planner.SERVICES[0], {"question": q})
    text = json.loads(body["messages"][1]["content"])["question"]
    assert expected in text
    assert text == render(q).text


def test_no_bare_ages_or_loose_introductions():
    for q in (
        "asthma before 2024",
        "BMI before 45",
        "for my patient, count asthma",
        "for my assignment, how many patients with camila",
    ):
        assert not screen(q)
