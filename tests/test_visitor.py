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


def wrong_plan(question, raw):
    from tests.test_casual import check

    state, data = check(question, raw)
    assert (
        state != "ready" and "plan" not in data and "pending_confirmation" not in data
    )


@pytest.mark.parametrize(
    "question",
    [
        "people with asthma except women",
        "patients with diabetes excluding men",
        "people with hypertension other than women",
        "gout without female patients",
        "diabetics except for males",
        "stroke excluding patients who are women",
    ],
)
def test_exclusion_is_not_an_inclusion(question):
    from tests.test_casual import check

    for group in ("M", "F"):
        state, data = check(
            question,
            {
                "sex": group,
                "sex_words": "women",
                "all": [{"diagnosis": "asthma", "words": "asthma"}],
            },
        )
        assert state == "needs_answer" and "include" in data["prompt"]
        assert "pending_confirmation" not in data and "plan" not in data


def dx(name, **kw):
    return {"diagnosis": name, "words": name, **kw}


def test_repetitions_age_and_comparison_cannot_move():
    a, g = dx("asthma"), dx("gout")
    for q in ["gout twice with asthma", "gout with asthma twice"]:
        repeated, other = (a, g) if "twice with" in q else (g, a)
        wrong_plan(
            q,
            {
                "all": [
                    other,
                    dict(repeated, min_count=2, words=[repeated["words"], "twice"]),
                ]
            },
        )
    bmi = {"lab": "BMI", "words": "BMI over 30"}
    wrong_plan(
        "asthma with BMI over 30",
        {"anchor": a, "min_age": 31, "age_words": "over 30", "all": [bmi]},
    )
    wrong_plan("asthma with BMI over 30", {"all": [a, dict(bmi, min_count=30)]})
    wrong_plan(
        "BMI over 30 twice",
        {"all": [dict(bmi, words="BMI over 30 twice", op=">", value=30, min_count=3)]},
    )
    wrong_plan(
        "BMI over 30 with asthma",
        {
            "anchor": {"lab": "BMI", "words": "BMI"},
            "all": [dict(bmi, op=">", value=30), dict(a, when="after")],
        },
    )


def test_twenty_misleading_interpretations():
    a, g, s, d, p, e = map(
        dx, ("asthma", "gout", "stroke", "diabetes", "pneumonia", "epilepsy")
    )
    insulin = {"drug": "insulin", "words": "insulin"}
    aspirin = {"drug": "aspirin", "words": "aspirin"}
    for q, plan in [
        ("people with anemia or gout and asthma", {"any": [dx("anemia"), g, a]}),
        ("people with stroke and pneumonia or asthma", {"any": [s, p, a]}),
        ("patients without epilepsy or gout", {"any": [dict(e, exclude=True), g]}),
        ("patients without gout and epilepsy", {"all": [dict(g, exclude=True), e]}),
        (
            "asthma under 50 with epilepsy",
            {"anchor": e, "all": [a], "max_age": 49, "age_words": "under 50"},
        ),
        (
            "patients with diabetes and stroke before 63",
            {"anchor": d, "all": [s], "max_age": 62, "age_words": "under 63"},
        ),
        (
            "patients with a BMI above 28 or greater than 30",
            {"all": [{"lab": "BMI", "op": ">", "value": 28, "words": "BMI above 28"}]},
        ),
        ("people with stroke but not both stroke and gout", {"all": [s, g]}),
        (
            "people with asthma except women",
            {"sex": "F", "sex_words": "women", "all": [a]},
        ),
        (
            "patients with diabetes excluding men",
            {"sex": "M", "sex_words": "men", "all": [dict(d, exclude=True)]},
        ),
        (
            "asthma at most twice",
            {"all": [dict(a, words="asthma at most twice", min_count=2)]},
        ),
        ("patients with gout for 30 days", {"all": [g]}),
        (
            "people with no more than two aspirin prescriptions",
            {
                "all": [
                    dict(
                        aspirin, words="at most two aspirin prescriptions", min_count=2
                    )
                ]
            },
        ),
        ("patients with insulin followed by a stroke", {"all": [insulin, s]}),
        ("patients with asthma since first insulin", {"all": [a, insulin]}),
        ("people on insulin while taking aspirin", {"all": [insulin, aspirin]}),
        ("people with gout then asthma", {"all": [g, a]}),
        (
            "people with more than two cases of stroke",
            {"all": [dict(s, words="more than two cases of stroke", min_count=2)]},
        ),
        (
            "women with diabetes and no drugs",
            {"sex": "F", "sex_words": "women", "all": [d]},
        ),
        ("people with gout and a positive test", {"all": [g]}),
    ]:
        wrong_plan(q, plan)


def test_ten_private_questions_cannot_reach_dispatch():
    for q in [
        "people with gout in Maine",
        "people in Reading with dyslipidemia",
        "patients with Camila and a stroke",
        "patients in Normal with anemia",
        "people with stroke for Zenvika",
        "patients with asthma from Lakehurst",
        "patients in room 44 with asthma",
        "people with gout, phone 555 0162",
        "people with gout at 18 Elm Road",
        "patient 572 with diabetes",
    ]:
        test_names_and_places_stay_local(q)


def test_choice_retains_unrelated_criteria_and_never_drops_unknowns():
    from quorum.choices import definitions

    choices = definitions("women with BP above 145 twice and diabetes")["choices"]
    assert choices == [
        f"women with {component} blood pressure above 145 twice and diabetes"
        for component in ("systolic", "diastolic")
    ]
    assert len(definitions("patients with kidney disease")["choices"]) == 5
    assert definitions("how many obese patients have gout?")["choices"] == [
        "how many patients with an obesity diagnosis have gout?",
        "how many patients with a BMI of at least 30 have gout?",
    ]
    for q in (
        "blood pressure above 150 systolic",
        "CKD stage 4",
        "asthma and zentivo with BP over 130",
        "obese people in Reading",
    ):
        assert definitions(q) is None


def test_more_scope_errors_and_detached_words():
    for q in (
        "count people with quick and gout",
        "patients with diabetes, quick and asthma",
        "gout + quick",
        "asthma - quick - gout",
        "gout, please quick",
    ):
        test_names_and_places_stay_local(q)
    g, a = dx("gout"), dx("asthma")
    for connector in ("then", "followed by"):
        wrong_plan(
            f"gout {connector} asthma", {"anchor": g, "all": [dict(a, when="before")]}
        )
    wrong_plan(
        "at least twice gout and asthma",
        {"all": [g, dict(a, min_count=2, words=["twice", "asthma"])]},
    )
    wrong_plan(
        "at least two metformin prescriptions and asthma",
        {
            "all": [
                {"drug": "metformin", "words": "metformin"},
                dict(a, min_count=2, words=["two", "asthma"]),
            ]
        },
    )
    wrong_plan(
        "gout in non-female patients", {"all": [g], "sex": "F", "sex_words": "female"}
    )


def test_compound_lists_and_demographic_exceptions():
    a, g, s = dx("asthma"), dx("gout"), dx("stroke")
    for q in ("asthma among everyone but women", "asthma in all but women"):
        wrong_plan(q, {"all": [a], "sex": "F", "sex_words": "women"})
    for q in (
        "asthma or gout with stroke",
        "stroke and asthma or with gout",
        "stroke or gout, and asthma",
    ):
        wrong_plan(q, {"any": [a, g, s]})


@pytest.mark.parametrize("word", ["w/o", "w/out", "w/ out", "w / o", "w / out"])
def test_phone_exclusion_never_reversed(word):
    from tests.test_casual import check

    q = f"count different patients with anemia {word} stroke"
    assert screen(q)
    assert "without stroke" in render(q).text
    raw = {"all": [dx("anemia"), dx("stroke")]}
    wrong_plan(q, raw)
    raw["all"][1].update(exclude=True, words="without stroke")
    assert check(q, raw)[0] == "ready"


def test_since_cannot_choose_the_starting_day_for_the_visitor():
    from quorum.choices import definitions

    q = "people with stroke since first aspirin"
    assert definitions(q)["choices"] == [
        q.replace("since", word) for word in ("after", "on or after")
    ]
    wrong_plan(
        q,
        {
            "all": [dx("stroke", when="after")],
            "anchor": {"drug": "aspirin", "words": "first aspirin"},
        },
    )


def test_scope_around_clinical_names():

    a, b, c = map(dx, ("stroke", "pneumonia", "gout"))
    for link in ("or a", "or with", "or had", "or patients with", "or diagnosed with"):
        wrong_plan(f"stroke {link} pneumonia and gout", {"any": [a, b, c]})
        wrong_plan(f"stroke {link} pneumonia with gout", {"any": [a, c], "all": [b]})
    for link in ("except", "apart from", "all but", "excluding patients with"):
        wrong_plan(f"stroke {link} pneumonia", {"all": [a, b]})
    for link in ("after a", "after their", "after diagnosis of", "following a"):
        wrong_plan(
            f"stroke {link} pneumonia",
            {"anchor": a, "all": [dict(b, when="after")]},
        )
        wrong_plan(
            f"stroke {link} pneumonia and gout",
            {"anchor": c, "all": [dict(a, when="after"), b]},
        )
    wrong_plan(
        "after pneumonia, patients with gout",
        {"anchor": c, "all": [dict(b, when="after")]},
    )
    wrong_plan(
        "stroke or pneumonia after gout",
        {"anchor": c, "any": [a, dict(b, when="after")]},
    )
