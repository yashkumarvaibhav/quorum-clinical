"""Invent new histories from rounded group statistics, without source records."""

import csv
import random
from contextlib import ExitStack
from datetime import date, timedelta
from pathlib import Path

from .clean import HEADERS, UNITS, vocabulary

SIZE = 4000
PROFILE = vocabulary("demo_profile")
CONDITIONS = {
    "diabetes": ("44054006", "Diabetes"),
    "prediabetes": ("15777000", "Prediabetes"),
    "hypertension": ("59621000", "Hypertension"),
    "lipid": ("55822004", "Hyperlipidemia"),
    "obesity": ("162864005", "Obesity"),
    "asthma": ("195967001", "Asthma"),
    "thyroid": ("83664006", "Hypothyroidism"),
    "anemia": ("271737000", "Anemia"),
}
MEDICINES = {
    "metformin": ("diabetes", "860975", "Metformin"),
    "insulin": ("diabetes", "865098", "Insulin lispro"),
    "lisinopril": ("hypertension", "314076", "Lisinopril"),
    "atorvastatin": ("lipid", "259255", "Atorvastatin"),
    "albuterol": ("asthma", "2123111", "Albuterol"),
    "levothyroxine": ("thyroid", "966222", "Levothyroxine"),
}
TESTS = {
    "39156-5": "BMI",
    "4548-4": "HbA1c",
    "2339-0": "Glucose",
    "8480-6": "Systolic",
    "8462-4": "Diastolic",
    "2093-3": "Cholesterol",
}


def groups():
    # Thirty-two sets of ten pathways, each covering 10 to 15 people.
    sizes = (12, 10, 13, 15, 11, 14, 10, 15, 12, 13)
    first = 0
    for block in range(320):
        end = first + sizes[block % len(sizes)]
        yield block, range(first, end)
        first = end
    assert first == SIZE


def pathways():
    """Stratify whole groups, never sample a source person's combination."""
    rng = random.Random(745661)
    blocks = [set() for _ in groups()]

    def assign(name, rates, given=None):
        for present, rate in enumerate(rates):
            eligible = [b for b in blocks if (given in b) == bool(present)]
            for block in rng.sample(eligible, round(len(eligible) * rate / 100)):
                block.add(name)

    for name in ("female", "diabetes", "asthma", "thyroid", "anemia"):
        assign(name, [PROFILE["population"][name]])
    for name, rates in PROFILE["with_diabetes"].items():
        assign(name, rates, "diabetes")
    for name, rates in PROFILE["treatment"].items():
        assign(name, rates, MEDICINES[name][0])
    for code, lab in PROFILE["labs"].items():
        assign(code, lab["percent"], lab["by"])
    assign("followup", [0, PROFILE["followup"]], "metformin")
    # A single test pathway has deliberately different borderline readings.
    next(b for b in blocks if {"diabetes", "metformin", "4548-4", "followup"} <= b).add(
        "border"
    )
    return blocks


def draw(rng, points):
    # Piecewise interpolation between the 5th and 95th percentiles.
    position = rng.uniform(-1, len(points))
    i = max(0, min(len(points) - 2, int(position)))
    return round(points[i] + (points[i + 1] - points[i]) * (position - i), 1)


def generate(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        writers = {}
        for name, fields in HEADERS.items():
            stream = stack.enter_context(
                (folder / (name + ".csv")).open("x", encoding="utf8", newline="")
            )
            writers[name] = csv.DictWriter(
                stream, fieldnames=fields.split(), lineterminator="\n"
            )
            writers[name].writeheader()
        for (block, people), traits in zip(groups(), pathways(), strict=True):
            for index, number in enumerate(people):
                history(
                    writers, random.Random(745661 + block), number, block, index, traits
                )


def history(writers, rng, number, block, index, traits):
    person = f"fiction-{number:04d}"
    start = date(2019, 1, 1) + timedelta(days=rng.randrange(1200))
    age = rng.randrange(12, 84)
    born = date(start.year - age, 1, 1) + timedelta(days=rng.randrange(365))
    if "border" in traits:
        born = date(1965, 3, 10)
    # Distinct birthdays and encounters. Preserve relative calendar windows.
    displacement = timedelta(days=7 * index)
    born += displacement
    start += displacement
    writers["patients"].writerow(
        {"Id": person, "BIRTHDATE": born, "GENDER": "F" if "female" in traits else "M"}
    )

    def event(source, day, code, label, **fields):
        when = "DATE" if source == "observations" else "START"
        writers[source].writerow(
            dict(
                PATIENT=person,
                ENCOUNTER=f"{person}-{day}",
                CODE=code,
                DESCRIPTION=label,
                **{when: day.isoformat()},
                **fields,
            )
        )

    def condition(code, label):
        event("conditions", start - timedelta(days=rng.randrange(1, 365)), code, label)

    def medicine(code, label):
        for month in range(rng.randint(1, 5)):
            event("medications", start + timedelta(days=90 * month), code, label)

    def lab(day, code, label, value, unit):
        event("observations", day, code, label, TYPE="numeric", VALUE=value, UNITS=unit)

    for name, pair in CONDITIONS.items():
        if name in traits:
            condition(*pair)
    for name, (_, code, label) in MEDICINES.items():
        if name in traits:
            medicine(code, label)

    visits = rng.randint(2, 5) if "diabetes" in traits else rng.randint(1, 3)
    if "border" in traits:
        visits = 2
    peak = draw(rng, PROFILE["followup_peaks"])
    for visit in range(visits):
        day = start + timedelta(days=visit * 100 + rng.randint(0, 14) if visit else 0)
        for code, label in TESTS.items():
            if code not in traits or (code == "39156-5" and visit):
                continue
            spec = PROFILE["labs"][code]
            value = draw(rng, spec["percentiles"][spec["by"] in traits])
            if code == "4548-4" and visit and "metformin" in traits:
                if "followup" not in traits:
                    continue
                value = peak if visit == 1 else min(value, peak)
                if "border" in traits:
                    value = 5.8 if index < 3 else 10.3 if index < 5 else 6.5
            lab(day, code, label, value, UNITS[code])

    # Deliberate unit anomalies, duplicate rows and missing measurements.
    if block % 11 == 0:
        lab(start, "1751-7", "Albumin", 4.3, "g/dL")
        lab(start, "10834-0", "Globulin", 2.9, "g/L")
        lab(start, "2885-2", "Protein", 72, "g/dL")
    if block % 37 == 0:
        for _ in range(2):
            lab(start, "4548-4", "HbA1c", 6.4, "kg")
    if block % 53 == 0:
        lab(start, "2093-3", "Cholesterol", "", "mg/dL")
