"""Local regressions for plain-language questions and outbound text."""

import json

import pytest

from quorum import planner
from quorum.screening import screen


@pytest.mark.parametrize(
    ("question", "sent"),
    [
        (
            "Hi, I'm a med student. How many patients have had pneumonia?",
            "Please How many patients have had pneumonia?",
        ),
        (
            "Our startup wants to know: how many patients have chronic pain and got oxycodone?",
            "Please how many patients have chronic pain and got oxycodone?",
        ),
        (
            "any patient whose most recent BMI is below 20? count please",
            "most recent BMI is below 20",
        ),
        (
            "how many had an A1c of 8 or higher within 90 days after a diabetes dx",
            "8 or higher within 90 days after a diabetes diagnosis",
        ),
    ],
)
def test_group_question(question, sent):
    assert screen(question)
    body = planner.payload(planner.SERVICES[0], {"question": question})
    assert sent in json.loads(body["messages"][1]["content"])["question"]


@pytest.mark.parametrize(
    "q",
    [
        "Hi, I'm a med student in Reading. How many patients have had pneumonia?",
        "Hi, I'm Camila. How many patients have had pneumonia?",
        "Our startup wants to know: how many patients in Normal have asthma?",
        "any patient whose name is Rose with BMI below 20?",
        "diabetes dx for Jordan",
    ],
)
def test_introduction_never_licenses_personal_words(q):
    assert not screen(q)
    assert not screen(q, reply=True)
