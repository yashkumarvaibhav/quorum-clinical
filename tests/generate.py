"""Deterministic invented records. No input directory or external service."""

import csv
import sys
from pathlib import Path

from quorum.clean import HEADERS


def generate(folder: Path, adults=12):
    folder.mkdir(parents=True, exist_ok=True)
    data = {name: [] for name in HEADERS}

    def add(source, **values):
        data[source].append(values)

    def patient(raw, born):
        add(
            "patients",
            Id=raw,
            BIRTHDATE=born,
            FIRST="FictionCanary",
            LAST="SampleSurname",
            SSN="999-88-4321",
            ADDRESS="987 Example Plaza",
            DRIVERS="SecretDriverXYZ",
            PASSPORT="NeverPersistABC",
            ZIP="00009",
            CITY="Pretendville",
            LAT="12.34567891",
        )

    day = "2024-02-29"
    start = day + "T09:00:00Z"
    later = "2024-03-01T10:00:00Z"

    def drug(raw, when=start, stop=""):
        add(
            "medications",
            PATIENT=raw,
            START=when,
            STOP=stop,
            CODE="860975",
            DESCRIPTION="Metformin hydrochloride",
            PAYER="PayerMarker",
            ENCOUNTER="VisitMarker",
        )

    def lab(raw, value, stamp=later, unit="%", code="4548-4"):
        add(
            "observations",
            PATIENT=raw,
            DATE=stamp,
            CODE=code,
            TYPE="numeric",
            VALUE=value,
            UNITS=unit,
            ENCOUNTER="VisitMarker",
            DESCRIPTION="FictionCanary",
        )

    for i in range(adults + 4):
        raw = f"InventedPerson-{i}"
        patient(raw, "2006-02-28" if i != adults else "2006-03-01")
        add(
            "conditions",
            PATIENT=raw,
            START="2024-04-01",
            CODE="44054006",
            DESCRIPTION="Diabetes",
        )
        drug(raw)
        if i == adults:
            drug(raw, later)
            lab(raw, "7.2", "2024-03-03T09:00:00Z")
        elif i == adults + 1:
            lab(raw, "7.1", day + "T21:00:00Z")
        elif i == adults + 2:
            lab(raw, "5.7")
        elif i == adults + 3:
            lab(raw, "8.0", unit="mg/dL")
        else:
            lab(raw, "6.1")
    raw = "InventedPerson-0"
    lab(raw, "6.1")
    lab(raw, "6.5")
    lab(raw, "72.0", unit="g/dL", code="2885-2")
    lab(raw, "2.9", unit="g/L", code="10834-0")
    lab(raw, "4.3", unit="g/dL", code="1751-7")
    lab(raw, "NaN")
    lab(raw, "9.0", "2024-02-30T12:00:00Z")
    lab("MissingPatientMarker", "6.0")
    lab(raw, "7.0", unit="FictionCanary")
    drug(raw, stop="2023-01-02T00:00:00Z")
    patient("UnparseableMarker", "2000-13-39")
    for name, rows in data.items():
        with (folder / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=HEADERS[name].split())
            writer.writeheader()
            writer.writerows(rows)
    return data


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
