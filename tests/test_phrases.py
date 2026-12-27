"""Every example is invented. No external transport is used."""

import asyncio
from itertools import product

import pytest

from quorum import planner
from quorum.evidence import numbers
from quorum.language import unknown_spans
from quorum.phrases import render
from quorum.screening import screen
from tests.test_planner import response


@pytest.mark.parametrize(
    "q",
    [
        "How many ladies got letrozole?",
        "two or more strokes on record",
        "How many people weigh over 200 lb?",
        "How many patients have T2DM?",
        "How many people took aspirin at some point?",
        "How many people were in their fifties at first stroke?",
        "How many patients had neither a stroke nor a heart attack?",
        "Wie viele Frauen haben einen Schlaganfall?",
        "Combien de personnes ont reçu une prescription de metformine ?",
        "¿Cuántos pacientes tienen diabetes tipo 2?",
        "Quantos homens tomaram metformina?",
        "Kitne mareezon ko asthma hai?",
    ],
)
def test_allow_group_language(q):
    assert screen(q)
    assert planner.payload(planner.SERVICES[0], {"question": q})


def test_span_and_number_boundaries():
    assert list(numbers("han tenido una receta")) == []
    q = "How many ladies got letrozole and zorvek?"
    assert [q[a:b] for a, b in unknown_spans(q)] == ["zorvek"]
    assert not planner.unsupported("first albuterol prescription after hypertension")
    assert planner.unsupported("first glucose measurement after insulin")


def test_unknown_names_are_local():
    # Check the boundary with single names, two-word names, and replies.
    for first, last in product(
        ("Zivaro", "Taviri", "Xenani", "Morvel", "Kurvani"),
        ("Quoriel", "Nerwitz", "Yarugen", "Fenlico", "Benoro"),
    ):
        for name in (
            first,
            last.upper(),
            first.lower() + " " + last.lower(),
            first + " " + last,
        ):
            for prefix in (
                "Count patients with gout for ",
                "Count people with asthma\nLatest only for ",
            ):
                with pytest.raises(ValueError):
                    planner.payload(planner.SERVICES[0], {"question": prefix + name})


def test_source_map_connects_original_decade_and_alias(monkeypatch):
    q = "How many ladies were in their fifties at first stroke?"

    async def fake(*_):
        return response(
            "plan",
            plan={
                "anchor": {"diagnosis": "stroke", "words": "first stroke"},
                "min_age": 50,
                "max_age": 59,
                "age_words": "aged 50 to 59",
                "sex": "F",
                "sex_words": "female",
            },
        )

    monkeypatch.setattr(planner, "configured", lambda *_: 0)
    monkeypatch.setattr(planner, "send", fake)
    d = {"question": q, "steps": []}
    assert asyncio.run(planner.advance(d, 10))[0] == "ready"
    assert d["question"] == q
    for key, want in (
        ("min_age", "in their fifties"),
        ("max_age", "in their fifties"),
        ("sex", "ladies"),
    ):
        assert [q[a:b] for a, b in d["sources"][key]] == [want]


def test_neither_and_repetition():
    q = "Count people with neither a stroke nor a heart attack."
    ev = [
        {"diagnosis": term, "exclude": True, "words": term}
        for term in ("stroke", "heart attack")
    ]
    d = {"question": q, "steps": []}
    assert planner.check(d, {"all": ev}) == "ready"
    assert planner.check({"question": q, "steps": []}, {"any": ev}) != "ready"
    q = render("two or more strokes on record").text
    assert (
        planner.check(
            {"question": q, "steps": []},
            {"all": [{"diagnosis": "stroke", "min_count": 2, "words": "stroke"}]},
        )
        == "ready"
    )


def test_suggestions_require_a_unique_near_spelling():
    from quorum.language import suggestion

    assert suggestion("Count people with high HDL and no cutoff mentioned") is None
    assert suggestion("Count people with goutt") == ("gout", "Count people with gout")
    assert suggestion("Count patients on metfromin") == (
        "metformin",
        "Count patients on metformin",
    )
