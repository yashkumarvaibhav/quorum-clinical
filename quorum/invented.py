"""Fixed fictional histories, independent of source files and wall time."""

import csv
import random
from contextlib import ExitStack
from datetime import date, timedelta
from pathlib import Path

from .clean import HEADERS

SIZE = 2000


def groups():
    # Sixteen sets of ten pathways, each covering 10 to 15 people.
    sizes = (12, 10, 13, 15, 11, 14, 10, 15, 12, 13)
    first = 0
    for block in range(160):
        end = first + sizes[block % len(sizes)]
        yield block, range(first, end)
        first = end
    assert first == SIZE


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
        for block, people in groups():
            for index, number in enumerate(people):
                history(writers, random.Random(745661 + block), number, block, index)


def history(writers, rng, number, block, index):
    person = f"fiction-{number:04d}"
    start = date(2019, 1, 1) + timedelta(days=rng.randrange(1200))
    age = rng.randrange(12, 84)
    born = date(start.year - age, 1, 1) + timedelta(days=rng.randrange(365))
    if block == 0:
        born = date(1965, 3, 10)
    # Distinct birthdays and encounters. Preserve relative calendar windows.
    displacement = timedelta(days=7 * index)
    born += displacement
    start += displacement
    writers["patients"].writerow(
        {"Id": person, "BIRTHDATE": born, "GENDER": rng.choice("FM")}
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

    # Correlated fictional attributes for demonstrating filters, not clinical estimates.
    bmi = rng.randrange(185, 380 if age >= 21 else 295)
    diabetic = rng.randrange(100) < (3 + age // 6 + 15 * (bmi >= 300))
    pressure = rng.randrange(100) < (age // 2 + 13 * (bmi >= 300))
    lipid = rng.randrange(100) < (age // 3 + 12 * diabetic)
    metformin = diabetic and rng.random() < 0.74
    insulin = diabetic and rng.random() < 0.24
    if block == 0:
        diabetic = metformin = True
    if diabetic:
        condition("44054006", "Diabetes")
    elif bmi > 290 and rng.random() < 0.38:
        condition("15777000", "Prediabetes")
    if metformin:
        medicine("860975", "Metformin")
    if insulin:
        medicine("865098", "Insulin lispro")
    if pressure:
        condition("59621000", "Hypertension")
        if rng.random() < 0.78:
            medicine("314076", "Lisinopril")
    if lipid:
        condition("55822004", "Hyperlipidemia")
        if rng.random() < 0.7:
            medicine("259255", "Atorvastatin")
    if bmi >= 300:
        condition("162864005", "Obesity")
    if rng.random() < 0.105:
        condition("195967001", "Asthma")
        medicine("2123111", "Albuterol")
    if rng.random() < 0.06:
        condition("83664006", "Hypothyroidism")
        medicine("966222", "Levothyroxine")
    if rng.random() < 0.04:
        condition("271737000", "Anemia")
    lab(start, "39156-5", "BMI", bmi / 10, "kg/m2")
    base = rng.randint(64, 93) if diabetic else rng.randint(42, 59)
    visits = rng.randint(2, 5) if diabetic else rng.randint(1, 3)
    # Some people have no follow-up in this hospital.
    if diabetic and block % 8 == 0:
        visits = 1
    if block == 0:
        visits = 2
    for visit in range(visits):
        day = start + timedelta(days=visit * 100 + rng.randint(0, 14) if visit else 0)
        systolic = (
            rng.randint(133, 165) - min(visit, 2) * 5
            if pressure
            else rng.randint(103, 132)
        )
        lab(day, "8480-6", "Systolic", systolic, "mm[Hg]")
        lab(day, "8462-4", "Diastolic", systolic - rng.randint(36, 54), "mm[Hg]")
        if diabetic or rng.random() < 0.32:
            value = (
                base
                + rng.randint(-4, 4)
                - min(visit, 2) * (4 * metformin + 2 * insulin)
            )
            if block == 0 and visit:
                # A few borderline readings and outliers exercise both refusal rules.
                value = 58 if index < 3 else 103 if index < 5 else 65
            lab(day, "4548-4", "HbA1c", value / 10, "%")
            lab(day, "2339-0", "Glucose", value * 2 + rng.randint(-8, 10), "mg/dL")
        if lipid or rng.random() < 0.21:
            lab(
                day,
                "2093-3",
                "Cholesterol",
                rng.randint(213, 275) - visit * 9 if lipid else rng.randint(130, 207),
                "mg/dL",
            )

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
