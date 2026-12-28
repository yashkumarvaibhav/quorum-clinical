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


@pytest.mark.parametrize(
    ("phrase", "term"),
    [
        ("were shot", "262574004"),
        ("tore their ACL", "444470001"),
        ("broke their ankle", "16114001"),
        ("are alcoholics", "7200002"),
        ("had an irregular heartbeat", "49436004"),
        ("have ADHD", "192127007"),
        ("have nerve damage", "368581000119106"),
        ("had their appendix burst", "47693006"),
        ("had a brain injury from an accident", "275272006"),
        ("had an oxygen level recorded", "2708-6"),
        ("had an atropine shot", "1190795"),
        ("overdosed", "55680006"),
    ],
)
def test_search_terms_are_local_only(phrase, term):
    from quorum.evidence import MENTION, NAMES
    from quorum.suggestions import suggest

    q = f"How many women {phrase}?"
    assert not screen(q)
    with pytest.raises(ValueError):
        planner.payload(planner.SERVICES[0], {"question": q})
    options = suggest(q)
    assert options
    found = []
    for opt in options["choices"]:
        assert opt.startswith("How many women ") and screen(opt)
        assert not definitions(opt)
        (m,) = MENTION.finditer(render(opt).text)
        found.append(NAMES[m[0].lower()])
    assert term in found


@pytest.mark.parametrize(
    "q",
    [
        "people with asthma and zentivo",
        "people with asthma near Zeren",
        "How many people with ADHD named Joe",
        "How many people in Reading have their address on file?",
        "How many were shot twice?",
        "How many women over 65 had a torn ACL?",
        "How many men have never overdosed?",
        "which people with phone 555 123 4567 had an ACL tear?",
        "How many had a fever above 39 and iron saturation below 15%?",
        "How many people changed their pills?",
        "How many people with a temperature over 90 furlongs?",
        "Count patients using 640 mg diazepam tablets",
        "How many people had low iron content?",
    ],
)
def test_no_rewrite_for_unsafe_or_unsupported_context(q):
    from quorum.suggestions import suggest

    assert suggest(q) is None


def test_fever_unit_and_formulation_are_visible_before_selection():
    from quorum.suggestions import suggest

    assert suggest("patients with a fever above 39")["choices"] == [
        "How many patients had body temperature above 39 °C?",
        "How many patients had body temperature above 39 °F?",
    ]
    assert suggest("people prescribed 25 mg tablets of hydrochlorothiazide")[
        "choices"
    ] == ["How many patients were prescribed hydrochlorothiazide 25 mg tablet?"]
    options = suggest("women who had a stroke and later broke their hip")
    assert (
        options["choices"][0]
        == "How many women had a diagnosis of closed hip fracture after their first stroke?"
    )


def test_parentheses_are_explanatory_only_for_the_exact_ingredients():
    q = "How many women had an epinephrine auto injector (epinephrine)?"
    rendered = render(q)
    assert rendered.text == "How many women had an epinephrine auto injector?"
    assert rendered.source(22, 47) == [22, len(q) - 1]
    for formula in [
        "levonorgestrel+ethinyl estradiol",
        "levonorgestrel + ethinyl estradiol",
    ]:
        assert render(f"Seasonique ({formula})").text == "Seasonique"
    assert "levonorgestrel" in render("Seasonique (levonorgestrel)").text
    for word in ("Zentivo", "Jordan", "Camila", "Reading"):
        assert not screen(f"patients prescribed Seasonique ({word})")


def test_blood_is_not_an_implicit_specimen_choice():
    for name in ("creatinine", "potassium", "sodium", "chloride", "calcium"):
        q = f"patients with blood {name} below 10"
        choices = definitions(q)["choices"]
        assert len(choices) == 2
        assert all("below 10" in opt and not definitions(opt) for opt in choices)
        assert "whole blood" in choices[0] and "serum" in choices[1]


def test_written_limits_and_sensitive_lab_names():
    from quorum.suggestions import suggest

    options = suggest(
        "Count patients with globulin in serum at ten grams per deciliter or less."
    )
    assert (
        options["choices"][0] == "How many patients had serum globulin at most 10 g/dL?"
    )
    assert not suggest("women with ADHD, asthma and gout in Reading")
    assert not suggest("people with ADHD and asthma and gout")
    assert not suggest("blood iron while taking simvastatin")


def test_inexact_gloss_stays_in_evidence_and_flags_need_a_choice():
    q = "NuvaRing (etonogestrel/ethinyl estradiol)"
    assert render(q).text == "NuvaRing"
    assert "aspirin" in render("NuvaRing (etonogestrel/aspirin)").text
    for text in ("elevated bilirubin", "high white blood cell count test"):
        option = definitions("patients with " + text)
        assert "record only" in option["prompt"]
        (q,) = option["choices"]
        assert screen(q) and definitions(q) is None
    assert not definitions("patients with low iron saturation below 15%")


def test_recognizing_initials_does_not_authorize_them():
    from quorum.suggestions import suggest

    q = "How many patients had RA after a first MI?"
    assert not screen(q)
    assert any(
        "rheumatoid arthritis" in option.lower()
        and "first myocardial infarction" in option.lower()
        for option in suggest(q)["choices"]
    )

    for word in ("RA", "MI"):
        assert not screen(word + " has gout")
        assert not screen("people named " + word + " with a fever")


def test_question_and_reply_name_placements():
    from quorum.suggestions import suggest

    names = [
        "Jordan",
        "Asma",
        "Camila",
        "Reading",
        "Allegra",
        "Yaz",
        "Mirena",
        "Mary",
        "Maine",
        "Rahul",
        "Leiden",
        "Normal",
        "Lyrica",
        "Sanjini",
        "Calixeno",
        "Saanvera",
        "Zephri",
        "Zentivo",
        "Kyleena",
        "Faulkison",
    ]
    templates = [
        "{} has ADHD",
        "people like {} who overdosed",
        "men with an irregular heartbeat near {}",
        "how many women in {} had a fever above 39",
        "{} got shot",
        "hi {} how many people have nerve damage",
        "give {} the count for a torn ACL",
        "people in {} who suffer from depression",
        "{} suffered from depression",
        "patients with a fever who know {}",
        "Tell {} the number of people with a brain injury from an accident",
        "high iron saturation above 15% for {}",
        "{} took aspirin and later broke their hip",
        "people with diabetes except {}",
        "{} has a fever above 39",
        "how many take aspirin for {}",
    ]
    for template in templates:
        for name in names:
            line = template.format(name)
            for request in (line, "patients with asthma\n" + line):
                with pytest.raises(ValueError):
                    planner.payload(planner.SERVICES[0], {"question": request})
            for choice in (suggest(line) or {}).get("choices", []):
                assert name.casefold() not in choice.casefold() and screen(choice)


def test_catalog_only_questions_retain_only_approved_vocabulary():
    from quorum.suggestions import suggest

    for text in (
        "men with an irregular heartbeat",
        "women with torn ACL and a sprained wrist",
        "people with a mass of left ventricular measurements",
        "people with a fever above 38.5",
        "women with a 20 mg tablet of simvastatin",
        "people with unknown fetal complications",
        "patients with a PR antigen lab result by immunostaining",
    ):
        options = suggest(text)
        if options:
            for q in options["choices"]:
                assert screen(q)
                planner.payload(planner.SERVICES[0], {"question": q})


def test_parentheses_and_qualifiers_must_belong_to_the_same_test():
    q = "women with low glucose (< 80 mg/dL) and a fluoxetine prescription"
    options = definitions(q)["choices"]
    assert len(options) == 2
    for choice in options:
        assert not definitions(choice) and not planner.needs_cutoff(render(choice).text)
        assert "(< 80 mg/dL)" in choice and "fluoxetine" in choice
    assert planner.needs_cutoff(
        "women with low iron saturation and glucose (< 80 mg/dL)"
    )
    assert planner.needs_cutoff("women with low iron saturation (> 80%)")


def test_search_cannot_lose_age_exclusions_or_family_relationships():
    from quorum.suggestions import suggest

    for q in (
        "children with torn ACL",
        "pediatric patients diagnosed with asthma",
        "guys whose partners had a miscarriage",
        "people whose family had a stroke",
        "women with a burn who did not have a heart attack",
        "men with positive urine tests for glucose",
        "people with a fever above 39 twice",
    ):
        assert not suggest(q)
    assert (
        "first degree burn"
        in suggest("people with first-degree burn injuries")["choices"][0]
    )


def test_negation_in_a_catalog_label_is_not_a_group_exclusion():
    assert not planner.ambiguity(
        {"question": render("patients with migraine without aura and gout").text}
    )
    assert planner.ambiguity({"question": "patients without asthma and gout"})
    assert planner.ambiguity(
        {"question": render("patients without migraine without aura or gout").text}
    )


def test_local_time_reference_and_rate_keep_the_original_direction():
    from quorum.suggestions import suggest

    for word in ("after", "before"):
        q = f"{word} a first stroke, how many women broke their hip?"
        expected = f"How many women had a diagnosis of closed hip fracture {word} their first stroke?"
        assert expected in suggest(q)["choices"]
    q = "Number of people with a respiratory rate <= 10 per minute?"
    assert "How many patients had respiratory rate <= 10 /min?" in suggest(q)["choices"]


def test_a_product_ingredient_substring_is_not_a_second_criterion():
    q = "people prescribed an epinephrine auto injector (epinephrine)"
    product = {
        "product": "epinephrine auto injector",
        "words": "epinephrine auto injector",
    }
    ingredient = {"drug": "epinephrine", "words": "epinephrine"}
    held(q, {"all": [product, ingredient]})
    held(q, {"all": [product, dict(ingredient, exclude=True)]})
    assert check(q, {"all": [product]})[0] == "ready"
    assert (
        check(
            "people prescribed an epinephrine auto injector and separately epinephrine",
            {"all": [product, ingredient]},
        )[0]
        == "ready"
    )
    assert render("automated MCV (mean corpuscular volume)").text == "automated MCV"
    assert "hemoglobin" in render("automated MCV (hemoglobin)").text


def test_search_keeps_the_retinopathy_subtype_and_type_number():
    from quorum.suggestions import ranked

    for spelling, code in [
        ("proliferative", "1501000119109"),
        ("non-proliferative", "1551000119108"),
    ]:
        for number in ("II", "2"):
            names = ranked(
                f"{spelling} diabetic retinopathy due to type {number} diabetes"
            )
            assert [item for _, item in names] == [("diagnosis", code)]


def test_simple_selector_keeps_instructions_and_complex_request_keeps_example():
    def instructions(q):
        return planner.payload(planner.SERVICES[0], {"question": q})["messages"][0][
            "content"
        ]

    simple = instructions("How many patients had a diagnosis of asthma?")
    assert "Example input" not in simple and "diagnosis: Asthma" in simple
    assert simple.startswith(planner.RULES.split("Example input:")[0])
    assert "Example input" in instructions("patients with asthma after first metformin")
