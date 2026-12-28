"""Two fresh challenge rounds, now regression fixtures. No calls or records."""

from quorum.language import alternative
from quorum.screening import screen
from tests.test_casual import held
from tests.test_visitor import dx


def challenge(cases, words, patterns):
    for question, altered in cases:
        held(question, altered)
    for word in words:
        for form in patterns:
            text = form.format(word)
            for reply in (True, False):
                assert not screen(text, reply=reply), text
                assert not alternative(text, reply), text


def cases4(a, b, c):
    A, B, C = map(dx, (a, b, c))
    for link in (
        "after taking",
        "following the diagnosis of",
        "after a first",
        "before being diagnosed with",
        "on or before the first",
        "on or after the first",
        "after their first",
        "strictly before",
        "after first",
    ):
        when = (
            "on_or_before"
            if link.startswith("on or before")
            else "on_or_after"
            if link.startswith("on or after")
            else "before"
            if "before" in link
            else "after"
        )
        yield f"{a} {link} {b}", {"anchor": A, "all": [dict(B, when=when)]}
        yield (
            f"{a} {link} {b}",
            {
                "anchor": B,
                "all": [dict(A, when="before" if "after" in when else "after")],
            },
        )
        yield f"{a} {link} {b} with {c}", {"anchor": C, "all": [dict(A, when=when), B]}
        yield f"{link} {a}, people had {b}", {"anchor": B, "all": [dict(A, when=when)]}
        yield (
            f"{link} {a}, people had {b}",
            {
                "anchor": A,
                "all": [dict(B, when="before" if "after" in when else "after")],
            },
        )
    for link in (
        "except for men with",
        "except patients who had",
        "except people prescribed",
        "excluding all those who had",
        "excluding anyone with",
        "not including patients with",
        "but excluding those diagnosed with",
        "apart from those who had",
    ):
        yield f"{a}, {link} {b}", {"all": [A, B]}
        yield f"{a}, {link} {b} or {c}", {"all": [A], "any": [B, C]}
        yield f"{a}, {link} {b} or {c}", {"all": [A], "any": [dict(B, exclude=True), C]}
    for link in (
        "or patients with",
        "or with a history of",
        "or were diagnosed with",
        "or diagnosed with a",
        "or a history of",
        "or on",
    ):
        yield f"patients with {a} {link} {b}", {"all": [A, B]}
        yield f"patients with {a} {link} {b} without {c}", {"any": [A, B, C]}
        yield f"patients with {a} {link} {b} and {c}", {"all": [A], "any": [C, B]}
        yield (
            f"{a} {link} {b} after {c}",
            {"anchor": C, "any": [A, dict(B, when="after")]},
        )


def test_diagnoses():
    challenge(
        cases4("emphysema", "pneumonia", "breast cancer"),
        [
            "Asma",
            "Allegra",
            "Lyrica",
            "Savella",
            "Reading",
            "Maine",
            "Leiden",
            "Normal",
            "Camila",
            "Yaz",
            "Mirena",
            "Kyleena",
            "Grant",
            "Grace",
            "Rose",
        ],
        [
            "from {} count people with pneumonia",
            "count people with knee arthritis for {} only",
            "could {} have gout",
            "tell {} the count of people with breast cancer",
            "please {} count the people on aspirin",
            "were people from {} taking aspirin",
            "patients in {} with breast cancer",
            "women with asthma except {}",
            "patients whose surname is {}",
            "how many had asthma? thanks {}",
            "{} has a record of diabetes",
            "was {} diagnosed with emphysema",
            "who in {} has diabetes",
            "does anyone from {} have a broken hip",
            "{} please show all patients",
            "please tell {} about gout",
        ],
    )


def wrong():
    A = dx("emphysema")
    B = dx("gout")
    C = {"drug": "aspirin", "words": "aspirin"}
    for cue in (
        "except patients on",
        "excluding people taking",
        "except for users of",
        "but not those with",
        "other than patients on",
        "apart from those prescribed",
        "all but patients taking",
        "without any",
        "excluding patients with",
    ):
        yield f"count people with emphysema {cue} aspirin", {"all": [A, C]}
        yield (
            f"people with emphysema {cue} aspirin or gout",
            {"all": [A], "any": [C, B]},
        )
        yield (
            f"people with emphysema {cue} aspirin or gout",
            {"all": [A], "any": [dict(C, exclude=True), B]},
        )
    for cue in (
        "after the first prescription of",
        "before first taking",
        "on or after the first use of",
        "following their first prescription for",
        "strictly before taking",
        "after receiving",
        "before they were given",
        "prior to starting",
    ):
        direction = (
            "on_or_after"
            if cue.startswith("on or")
            else "before"
            if ("before" in cue or "prior" in cue)
            else "after"
        )
        yield (
            f"emphysema {cue} aspirin",
            {"anchor": A, "all": [dict(C, when=direction)]},
        )
        yield (
            f"people with emphysema {cue} aspirin",
            {
                "anchor": C,
                "all": [dict(A, when="before" if "after" in direction else "after")],
            },
        )
        yield (
            f"gout or emphysema {cue} aspirin",
            {"anchor": C, "any": [B, dict(A, when=direction)]},
        )
        yield (
            f"{cue} aspirin, patients had gout",
            {"anchor": B, "all": [dict(C, when=direction)]},
        )
        yield (
            f"people with gout and emphysema {cue} aspirin",
            {"anchor": C, "all": [dict(B, when=direction), A]},
        )
    for link in (
        "or who had",
        "or with a",
        "or have had",
        "or ever diagnosed with",
        "or was diagnosed with",
        "or had a diagnosis of",
    ):
        yield f"people on aspirin {link} gout", {"all": [C, B]}
        yield (
            f"people on aspirin {link} gout and emphysema",
            {"any": [C, A], "all": [B]},
        )
        yield f"people with emphysema on aspirin {link} gout", {"any": [C, B, A]}
        yield (
            f"people with emphysema and on aspirin {link} gout",
            {"any": [A, B], "all": [C]},
        )


def test_prescriptions():
    challenge(
        wrong(),
        [
            "Asma",
            "Allegra",
            "Lyrica",
            "Savella",
            "Reading",
            "Maine",
            "Leiden",
            "Normal",
            "Camila",
            "Yaz",
            "Mirena",
            "Kyleena",
            "Grant",
            "Grace",
            "Rose",
            "Lee",
            "June",
        ],
        [
            "{} got diagnosed with pneumonia",
            "how many people have diabetes in {}?",
            "gout cases for patient {}",
            "{} with a heart attack and arthritis",
            "hey {}, how many patients have emphysema",
            "{} was given metformin",
            "received metformin by {}",
            "how many males in {} have diabetes",
            "does {} have a prescription for metformin",
            "had {} been prescribed aspirin",
            "patients who live in {} with a stroke",
            "what about {} with heart failure",
            "asthma patients from {} or with a fracture",
            "people who got aspirin for {}",
            "count patients near {} with high cholesterol",
            "{} has been taking aspirin",
        ],
    )
