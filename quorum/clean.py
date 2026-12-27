"""Project into allowlisted fields before COPY. Never persist a source row."""

import csv
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import blake2b
from pathlib import Path
from uuid import UUID

from .store import fingerprint, link


def vocabulary(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text())


DRUGS = vocabulary("drugs")
UNITS = vocabulary("units")
DIAGNOSES = set(vocabulary("diagnoses"))
PANELS = {"2885-2", "10834-0", "1751-7"}
ALIASES = {"1742-6", "1920-8", "6768-6"}
# Brand-only pack and device mappings remain proposals pending product review.
REVIEW_PRODUCTS = {
    "748962",
    "831533",
    "757594",
    "1856546",
    "1605257",
    "807283",
    "748879",
    "749762",
    "749785",
    "751905",
    "1359133",
    "978950",
    "749882",
    "1367439",
    "748856",
    "1946840",
}
SOURCES = ("patients", "conditions", "medications", "observations")
HEADERS = {
    "patients": "Id BIRTHDATE DEATHDATE SSN DRIVERS PASSPORT PREFIX FIRST LAST SUFFIX MAIDEN MARITAL RACE ETHNICITY GENDER BIRTHPLACE ADDRESS CITY STATE COUNTY ZIP LAT LON HEALTHCARE_EXPENSES HEALTHCARE_COVERAGE",
    "conditions": "START STOP PATIENT ENCOUNTER CODE DESCRIPTION",
    "medications": "START STOP PATIENT PAYER ENCOUNTER CODE DESCRIPTION BASE_COST PAYER_COVERAGE DISPENSES TOTALCOST REASONCODE REASONDESCRIPTION",
    "observations": "DATE PATIENT ENCOUNTER CODE DESCRIPTION VALUE UNITS TYPE",
}


def read(folder, source):
    with (folder / (source + ".csv")).open(newline="", encoding="utf-8-sig") as f:
        rows = csv.reader(f, strict=True)
        header = next(rows, None)
        if header != HEADERS[source].split():
            raise ValueError("unexpected CSV header")
        for i, row in enumerate(rows, 1):
            yield i, tuple(row) if len(row) == len(header) else ()


def calendar(text, stamp=False):
    if stamp:
        if (
            len(text) != 20
            or text[10] != "T"
            or text[-1] != "Z"
            or text[13] != ":"
            or text[16] != ":"
        ):
            raise ValueError
        parsed = datetime.fromisoformat(text)
        if parsed.date().isoformat() != text[:10]:
            raise ValueError
        return parsed
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise ValueError
    day = date.fromisoformat(text)
    if str(day) != text:
        raise ValueError
    return day


def shifted_offset(key, site, raw):
    n = int.from_bytes(fingerprint(key, site, b"shift", raw)[:8], "big")
    return timedelta(days=(1 + n % 365) * (1 if n % 2 else -1))


def parents(folder, db, site, key, shift):
    by_id = defaultdict(list)
    for i, row in read(folder, "patients"):
        by_id[row[0] if row else ""].append((i, row))
    metadata = {}
    output = {}
    for raw, group in by_id.items():
        i, row = group[0]
        if not raw.strip() or any(other != row for _, other in group):
            for pos, _ in group:
                output[pos] = (
                    "aside",
                    "identity",
                    "missing or conflicting patient key",
                )
            continue
        try:
            birth = calendar(row[1])
            death = calendar(row[2]) if row[2] else None
            if death and death < birth:
                raise ValueError
            offset = shifted_offset(key, site, raw) if shift else timedelta()
            output[i] = (
                "kept",
                "patient",
                "unique valid parent",
                None,
                birth + offset,
                death + offset if death else None,
                0,
            )
            metadata[raw] = (birth, death, offset)
        except (ValueError, OverflowError):
            output[i] = ("aside", "date", "invalid lifespan")
        for pos, _ in group[1:]:
            output[pos] = ("removed", "duplicate", "exact repeated row")
    if not metadata:
        raise ValueError("no usable parents")
    ids = link(db, site, key, metadata)
    for raw, patient in ids.items():
        pos = by_id[raw][0][0]
        original = output[pos]
        output[pos] = (*original[:3], patient, *original[4:])
    return output, {raw: (str(ids[raw]), *data) for raw, data in metadata.items()}


def lab(row, site, key):
    stamp, raw, encounter, code, _, value, unit, kind = row
    if kind != "numeric" or code not in UNITS:
        return ("aside", "vocabulary", "text or unsupported observation")
    if not re.fullmatch(r"[+-]?[0-9]{1,12}(?:\.[0-9]{1,12})?", value):
        return ("aside", "number", "missing or invalid measurement")
    number = Decimal(value)
    if not number:
        number = abs(number)
    panel = None
    if code in PANELS:
        token = json.dumps([raw, encounter, stamp])
        panel = UUID(bytes=fingerprint(key, site, b"panel", token)[:16])
    details = (code, None, number, unit, panel)
    if (code == "10834-0" and unit == "g/L") or (
        code == "2885-2" and unit == "g/dL" and number >= 60
    ):
        return ("aside", "protein", "possible scale mismatch pending review", *details)
    if code in ALIASES and unit == "[iU]/L":
        return ("kept", "enzyme", "activity alias to U/L", code, None, number, "U/L")
    if code == "33914-3" and unit == "mL/min":
        return ("aside", "index", "missing filtration surface index", *details)
    if unit != UNITS[code]:
        return ("aside", "unit", "missing or incompatible unit", code)
    if unit == "%" and not 0 <= number <= 100:
        return ("aside", "range", "percentage outside bounds", *details)
    if code in {"46240-8", "85343-2", "85344-0", "85352-3"} and number != int(number):
        return ("aside", "count", "fractional discrete count", *details)
    if code == "32207-3" or (code == "38483-4" and number >= 10):
        return ("aside", "scale", "unconfirmed measurement scale", *details)
    return ("kept", "numeric", "validated numeric unit", *details)


def events(folder, source, people, site, key):
    seen = set()
    observation = source == "observations"
    for i, row in read(folder, source):
        if not row:
            yield i, ("aside", "columns", "wrong field count")
            continue
        digest = blake2b(repr(row).encode(), digest_size=20).digest()
        if digest in seen:
            yield i, ("removed", "duplicate", "exact repeated row")
            continue
        seen.add(digest)
        person = people.get(row[1 if observation else 2])
        if not person:
            yield i, ("aside", "parent", "unknown patient")
            continue
        patient, birth, death, offset = person
        try:
            stamped = source != "conditions"
            start = calendar(row[0], stamped)
            end = calendar(row[1], stamped) if not observation and row[1] else None
            day = start.date() if stamped else start
            stop = end.date() if stamped and end else end
            shifted = day + offset
            shifted_stop = stop + offset if stop else None
        except (ValueError, OverflowError):
            yield i, ("aside", "date", "invalid event date", patient)
            continue
        age = day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))
        fields = (patient, shifted, shifted_stop, age if age >= 0 else None)
        if (end and end < start) or day < birth or (death and day > death):
            # Preserve safe panel evidence even if another rule also excludes it.
            detail = lab(row, site, key) if observation and row[3] in PANELS else ()
            if detail and detail[1] == "protein":
                yield (
                    i,
                    (
                        "aside",
                        "protein_chronology",
                        "suspect scale and outside lifespan",
                        *fields,
                        *detail[3:],
                    ),
                )
            else:
                yield (
                    i,
                    (
                        "aside",
                        "chronology",
                        "reversed interval or outside lifespan",
                        *fields,
                        *detail[3:],
                    ),
                )
            continue
        if observation:
            result = lab(row, site, key)
        elif source == "conditions":
            result = (
                ("kept", "diagnosis", "known diagnosis code", row[4])
                if row[4] in DIAGNOSES
                else ("aside", "code", "unsupported diagnosis")
            )
        else:
            drug = DRUGS.get(row[5])
            label = row[6].lower()
            if row[5] in REVIEW_PRODUCTS:
                yield (
                    i,
                    ("aside", "brand", "unconfirmed brand mapping", *fields, row[5]),
                )
                continue
            if (
                not drug
                or not label.strip()
                or not all(word.split()[0] in label for word in drug.split("+"))
                or ("metformin" in row[6].lower()) != ("metformin" in drug.split("+"))
            ):
                result = ("aside", "drug", "unknown or conflicting product")
            else:
                result = (
                    "kept",
                    "generic",
                    "mapped product to ingredients",
                    row[5],
                    drug,
                )
        yield i, (*result[:3], *fields, *result[3:])
