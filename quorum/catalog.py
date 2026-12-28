"""Reviewed public vocabulary only. No live labels, frequencies or patient data."""

import re
from pathlib import Path

from .clean import DRUGS, INSULINS, PARTNERS, UNITS, vocabulary

DIAGNOSES = vocabulary("conditions")
LABS = vocabulary("observations")
DIAGNOSES["44054006"] = "Type 2 diabetes"
LABS["4548-4"] = "HbA1c (Hemoglobin A1c)"
INGREDIENTS = (
    PARTNERS
    | INSULINS
    | {token for value in DRUGS.values() for token in value.split("+")}
)

# Expand only explicitly reviewed names. Preserve narrower formulations.
GROUPS = {
    "insulin": sorted(INSULINS | {s for s in INGREDIENTS if "insulin" in s.split()}),
    "human insulin": ["regular human insulin", "isophane human insulin"],
    "penicillin": ["penicillin g", "penicillin v"],
    "norethindrone": ["norethindrone", "norethindrone acetate"],
    "fluticasone": ["fluticasone propionate"],
    "medroxyprogesterone": ["medroxyprogesterone acetate"],
    "glibenclamide": ["glyburide", "glibenclamide"],
    "glyburide": ["glyburide", "glibenclamide"],
    "glucophage": ["metformin"],
    "paracetamol": ["acetaminophen"],
}
DRUG_NAMES = INGREDIENTS | GROUPS.keys()


# Product aliases were reviewed alongside the supplied ingredient dictionary.
# Searching a brand offers a product selector, preserving formulation scope.
BRANDS = {
    "106892": "Humulin",
    "865098": "Humalog",
    "308971": "Tegretol",
    "235389": "Enovid",
    "205923": "Epogen",
    "978950": "Natazia",
    "1359133": "Estrostep Fe",
    "749785": "Ortho Tri-Cyclen",
    "807283": "Mirena",
    "1605257": "Liletta",
    "749762": "Seasonique",
    "748962": "Camila",
    "749882": "Norinyl 1+50",
    "1946840": "Verzenio",
    "748879": "Levora",
    "831533": "Errin",
    "1856546": "Kyleena",
    "1367439": "NuvaRing",
    "751905": "TriNessa",
    "757594": "Jolivette",
    "748856": "Yaz",
}


# Static, reviewed whole phrases only. A row gives a selector, a unique
# spoken label, then optional synonyms. Never learn terms from CSV text.
SPOKEN = {}
SPELLINGS = {}
for line in (
    Path(__file__).with_name("everyday.txt").read_text(encoding="utf-8").splitlines()
):
    kind, term, label, *variants = line.split("|")
    SPOKEN[kind, term] = label
    for spelling in [label, *variants]:
        if SPELLINGS.setdefault(spelling.casefold(), (kind, term)) != (kind, term):
            raise ValueError("Ambiguous everyday name needs an explicit choice")


def entries():
    for code, name in DIAGNOSES.items():
        yield {"kind": "diagnosis", "term": code, "name": name}
    for code, name in LABS.items():
        # The same display label is published under two code systems.
        if code in {"10480-2", "417181009"}:
            name = SPOKEN["lab", code]
        yield {"kind": "lab", "term": code, "name": name, "unit": UNITS.get(code)}
    for term in sorted(DRUG_NAMES):
        yield {
            "kind": "drug",
            "term": term,
            "name": term,
            "ingredients": GROUPS.get(term, [term]),
        }
    for code, ingredients in DRUGS.items():
        name = ingredients.replace("+", " + ")
        if code in BRANDS:
            name = f"{BRANDS[code]} ({name})"
        if ("product", code) in SPOKEN and code not in BRANDS:
            name = SPOKEN["product", code]
        yield {"kind": "product", "term": code, "name": name}


def key(text):
    return re.sub("[^a-z0-9]", "", text.casefold())


# Search suggestions only. A person still chooses a single reviewed concept.
ALIASES = {
    "hemoglobin": ("718-7",),
    "haemoglobin": ("718-7",),
    "hgb": ("718-7",),
    "a1c": ("4548-4",),
    "smoker": ("449868002",),
    "smokers": ("449868002",),
    "smoking": ("449868002", "72166-2"),
    "ldl": ("18262-6",),
    "hdl": ("2085-9",),
    "weight": ("29463-7",),
    "diabetes": ("44054006",),
    "typeiidiabetes": ("44054006",),
    "highbloodpressure": ("59621000", "8480-6", "8462-4"),
    "heartattack": ("22298006", "399211009"),
    "sugar": ("2339-0", "2345-7", "44054006", "4548-4"),
    "bloodsugar": ("2339-0", "2345-7", "4548-4"),
    "bmi": ("39156-5",),
    "totalprotein": ("2885-2",),
}


for spelling, (_, term) in SPELLINGS.items():
    ALIASES.setdefault(key(spelling), (term,))


ALTERNATIVES = {}
for line in (
    Path(__file__)
    .with_name("alternatives.txt")
    .read_text(encoding="utf-8")
    .splitlines()
):
    phrase, terms = line.split("|")
    ALTERNATIVES[phrase.casefold()] = tuple(terms.split())
    ALIASES[key(phrase)] = ALTERNATIVES[phrase.casefold()]


def search(q, kind=None):
    needle = key(q)
    if not needle:
        return []
    ranked = []
    for item in entries():
        if kind and item["kind"] != kind:
            continue
        name, term = key(item["name"]), key(item["term"])
        # Plain hemoglobin and glycated hemoglobin are different measurements.
        if needle in ("hemoglobin", "haemoglobin", "hgb") and item["term"] == "4548-4":
            continue
        suggestions = ALIASES.get(needle, ())
        alias = item["term"] in suggestions
        if not alias and needle not in name and needle not in term:
            continue
        # Exact codes still lead directly to a particular formulation.
        rank = (
            needle != term,
            suggestions.index(item["term"]) if alias else len(suggestions),
            item["kind"] == "product",
            not alias and needle != name,
            not name.startswith(needle),
            len(name),
            name,
            term,
        )
        ranked.append((rank, item))
    ranked.sort(key=lambda pair: pair[0])
    return [item for _, item in ranked[:30]]
