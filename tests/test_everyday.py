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


def test_every_eligible_selector_reaches_review():
    import asyncio

    from scripts.catalog_coverage import PROBES, reaches

    async def failed():
        return [
            (kind, term, phrase)
            for kind, terms in json.loads(PROBES.read_text(encoding="utf-8")).items()
            for term, phrase in terms.items()
            if not await reaches(kind, term, phrase)
        ]

    assert asyncio.run(failed()) == []


def test_all_options_terminate_and_preserve_other_filters():
    from quorum.catalog import ALTERNATIVES
    from quorum.choices import definitions
    from quorum.evidence import MENTION, NAMES
    from quorum.phrases import render

    for phrase, terms in ALTERNATIVES.items():
        question = f"women with {phrase} and gout"
        choices = definitions(question)["choices"]
        assert len(set(choices)) == len(terms)
        for term, choice in zip(terms, choices, strict=True):
            assert choice.startswith("women with ") and choice.endswith(" and gout")
            assert screen(choice) and definitions(choice) is None
            assert [
                NAMES[m[0].lower()] for m in MENTION.finditer(render(choice).text)
            ] == [term, "90560007"], choice
    q = "women with arthritis and lung cancer"
    for choice in definitions(q)["choices"]:
        assert "and lung cancer" in choice
        assert len(definitions(choice)["choices"]) == 5


def test_compound_names_do_not_override_unknown_words():
    from quorum.choices import definitions
    from quorum.language import alternative

    for q in ("asthma and zentivo with arthritis", "arthritis and gout in Reading"):
        assert not definitions(q)["choices"]
    for word in (
        "asmaa",
        "tylenoll",
        "lyricaa",
        "allegraa",
        "gott",
        "Goutt",
        "gouty",
        "glucoze",
    ):
        assert alternative("people with " + word) is None


def test_product_phrases_never_send_name_like_brands():
    for word, suffix in [
        ("Camila", "pack"),
        ("Kyleena", "IUD"),
        ("Yaz", "pills"),
        ("Mirena", "IUD"),
    ]:
        q = "people prescribed " + word
        assert not screen(q)
        assert not screen(q, reply=True)
        body = planner.payload(planner.SERVICES[0], {"question": q + " " + suffix})
        assert word.casefold() not in json.dumps(body).casefold()


@pytest.mark.parametrize(
    "word",
    ["Asma", "Allegra", "Lyrica", "Normal", "Reading", "Leiden", "Maine", "Camila"],
)
def test_names_in_address_subject_and_location_slots(word):
    for template in (
        "hey {}, how many have diabetes?",
        "could {} have asthma",
        "{} received aspirin",
        "give {} the number of patients with emphysema",
        "people with gout in {}",
        "people with pneumonia for {}",
        "women with diabetes except {}",
    ):
        text = template.format(word)
        assert not screen(text) and not screen(text, reply=True)
        for q in (text, "people with asthma\n" + text):
            with pytest.raises(ValueError):
                planner.payload(planner.SERVICES[0], {"question": q})
