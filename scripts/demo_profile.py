"""Build coarse statistics from the supplied synthetic CSVs, never patient rows."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import quantiles

from quorum.catalog import GROUPS
from quorum.clean import DRUGS, UNITS

CONDITIONS = {
    "diabetes": "44054006",
    "prediabetes": "15777000",
    "hypertension": "59621000",
    "lipid": "55822004",
    "obesity": "162864005",
    "asthma": "195967001",
    "thyroid": "83664006",
    "anemia": "271737000",
}
TREATMENTS = {
    "metformin": "diabetes",
    "insulin": "diabetes",
    "lisinopril": "hypertension",
    "atorvastatin": "lipid",
    "albuterol": "asthma",
    "levothyroxine": "thyroid",
}
TESTS = {
    "39156-5": "obesity",
    "4548-4": "diabetes",
    "2339-0": "diabetes",
    "8480-6": "hypertension",
    "8462-4": "hypertension",
    "2093-3": "lipid",
}


def rows(folder, name):
    with (folder / (name + ".csv")).open(newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def rate(group, denominator):
    # Round to tenths of a percentage point. Pool very small cells with the nearest endpoint.
    hits = len(group & denominator)
    if len(denominator) < 100:
        raise ValueError("insufficient population for a stable summary")
    if min(hits, len(denominator) - hits) < 10:
        return 0 if hits < 10 else 100
    return round(100 * hits / len(denominator), 1)


def profile(folder):
    people = set()
    seen = defaultdict(set)
    for row in rows(folder, "patients"):
        people.add(row["Id"])
        if row["GENDER"] == "F":
            seen["female"].add(row["Id"])
    codes = {v: k for k, v in CONDITIONS.items()}
    codes["233678006"] = "asthma"  # Pool childhood and general asthma.
    for row in rows(folder, "conditions"):
        if row["CODE"] in codes:
            seen[codes[row["CODE"]]].add(row["PATIENT"])
    first = {}
    for row in rows(folder, "medications"):
        person = row["PATIENT"]
        for name in DRUGS.get(row["CODE"], "").split("+"):
            if name in GROUPS["insulin"]:
                name = "insulin"
            if name in TREATMENTS:
                seen[name].add(person)
            if name == "metformin" and row["START"]:
                day = row["START"][:10]
                first[person] = min(day, first.get(person, day))
    values = defaultdict(list)
    peaks = {}
    for row in rows(folder, "observations"):
        code = row["CODE"]
        if code not in TESTS or row["UNITS"] != UNITS[code] or not row["VALUE"]:
            continue
        person = row["PATIENT"]
        if person not in people:
            continue
        value = float(row["VALUE"])
        seen[code].add(person)
        values[code, person in seen[TESTS[code]]].append(value)
        if code == "4548-4" and person in first and row["DATE"][:10] > first[person]:
            seen["followup"].add(person)
            peaks[person] = max(value, peaks.get(person, value))

    def conditional(name, by):
        if len(people & seen[by]) < 100:
            return [rate(seen[name], people)] * 2
        return [
            rate(seen[name], group) for group in (people - seen[by], people & seen[by])
        ]

    result = {
        "population": {
            name: rate(seen[name], people)
            for name in ["female", *CONDITIONS, *TREATMENTS]
        },
        "with_diabetes": {
            name: conditional(name, "diabetes")
            for name in ["hypertension", "lipid", "obesity", "prediabetes"]
        },
        "treatment": {name: conditional(name, by) for name, by in TREATMENTS.items()},
        "followup": rate(seen["followup"], seen["metformin"] & people),
        "followup_peaks": [
            round(x, 1) for x in quantiles(peaks.values(), n=20, method="inclusive")
        ],
        "labs": {},
    }
    for code, by in TESTS.items():
        samples = []
        for present in (False, True):
            data = values[code, present]
            if (
                len(data) < 100
                or len(seen[code] & (seen[by] if present else people - seen[by])) < 30
            ):
                raise ValueError("insufficient test coverage for quantiles: " + code)
            samples.append(
                [round(x, 1) for x in quantiles(data, n=20, method="inclusive")]
            )
        result["labs"][code] = {
            "by": by,
            "percent": conditional(code, by),
            "percentiles": samples,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(profile(parser.parse_args().folder), indent=2, sort_keys=True))
