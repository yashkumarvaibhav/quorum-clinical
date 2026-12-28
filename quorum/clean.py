"""Project into allowlisted fields before COPY. Never persist a source row."""

import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import blake2b
from pathlib import Path
from uuid import UUID

from .diagnostic import InputIssue, location, reporter
from .measure import BOUNDS, convert, numeric
from .store import fingerprint, link


def vocabulary(name):
    return json.loads(
        Path(__file__).with_name(name + ".json").read_text(encoding="utf-8")
    )


DRUGS = vocabulary("drugs")
UNITS = vocabulary("units")
PANELS = {"2885-2", "10834-0", "1751-7"}
# Sourced ingredient sets are documented in docs/exploration.md.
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
    columns = HEADERS[source].split()
    line = 1
    try:
        with (folder / (source + ".csv")).open("rb") as f:

            def lines():
                nonlocal line
                for line, raw in enumerate(f, 1):
                    yield raw.decode("utf-8-sig" if line == 1 else "utf-8")

            rows = csv.reader(lines(), strict=True)
            header = next(rows, [])
            if header != columns:
                column = next(
                    (
                        c
                        for i, c in enumerate(columns)
                        if i >= len(header) or c != header[i]
                    ),
                    "header",
                )
                raise InputIssue(
                    location(
                        source,
                        1,
                        column,
                        "restore the documented CSV header and column order",
                    )
                )
            for i, row in enumerate(rows, 1):
                yield i, line, tuple(row) if len(row) == len(columns) else ()
    except OSError:
        raise InputIssue(
            location(source, line, "file", "check the folder and read permission")
        ) from None
    except (csv.Error, UnicodeError):
        raise InputIssue(
            location(source, line, "record", "repair CSV quoting or UTF-8 encoding")
        ) from None


STAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
    r"(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:[.,][0-9]+)?)?(?:Z|[+-][0-9]{2}:?[0-5][0-9])?)?"
)


@lru_cache(maxsize=8192)
def calendar(text):
    text = text.strip()
    if not STAMP.fullmatch(text):
        return None
    try:
        # Validate the whole timestamp. Never convert the written day to UTC.
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def shifted_offset(key, site, raw):
    n = int.from_bytes(fingerprint(key, site, b"shift", raw)[:8], "big")
    return timedelta(days=(1 + n % 365) * (1 if n % 2 else -1))


def parents(folder, db, site, key, shift):
    by_id = defaultdict(list)
    report = reporter.get()
    for i, line, row in read(folder, "patients"):
        by_id[row[0] if row else ""].append((i, line, row))
    metadata = {}
    output = {}
    for raw, group in by_id.items():
        i, line, row = group[0]
        if not raw.strip():
            report.warn(
                "patients",
                line,
                "Id",
                "supply a unique patient key and check the column count",
            )
            for pos, _, _ in group:
                output[pos] = ("aside", "identity", "missing patient key")
            continue
        birthdates = {calendar(entry[1]) for _, _, entry in group}
        birth = birthdates.pop() if len(birthdates) == 1 else None
        deaths = {calendar(entry[2]) for _, _, entry in group}
        death = deaths.pop() if len(deaths) == 1 else None
        sexes = {entry[14].strip().upper() for _, _, entry in group}
        sex = sexes.pop() if len(sexes) == 1 else None
        if sex not in {"M", "F", "O", "U"}:
            if any(entry[14] for _, _, entry in group):
                report.warn(
                    "patients",
                    line,
                    "GENDER",
                    "verify the recorded sex before filtering",
                )
            sex = None
        if death and birth and death < birth:
            death = None
        if not birth:
            report.warn(
                "patients",
                line,
                "BIRTHDATE",
                "correct or reconcile birth dates before using age",
            )
        if not death and any(entry[2] for _, _, entry in group):
            report.warn(
                "patients", line, "DEATHDATE", "check death date, omitted from lifespan"
            )
        offset = shifted_offset(key, site, raw) if shift else timedelta()
        metadata[raw] = (birth, death, offset)
        result = ("kept", "patient", "linked patient")
        if not birth:
            result = (
                "aside",
                "date",
                "birth unavailable, age-dependent queries excluded",
            )
        elif row[2] and not death:
            result = ("kept", "death", "invalid death date omitted")
        try:
            output[i] = (
                *result,
                None,
                birth + offset if birth else None,
                death + offset if death else None,
                0 if birth else None,
                None,
                None,
                None,
                None,
                None,
                sex,
            )
        except OverflowError:
            raise InputIssue(
                location(
                    "patients",
                    line,
                    "BIRTHDATE/DEATHDATE",
                    "check dates outside shiftable range",
                )
            ) from None
        for pos, _, other in group[1:]:
            output[pos] = (
                ("removed", "duplicate", "exact repeated row")
                if row == other
                else ("aside", "identity", "conflicting parent fields withheld")
            )
    if not metadata:
        raise InputIssue(
            location("patients", 2, "Id", "supply at least one valid parent key")
        )
    ids = link(db, site, key, metadata)
    for raw, patient in ids.items():
        pos = by_id[raw][0][0]
        original = output[pos]
        output[pos] = (*original[:3], patient, *original[4:])
    return output, {raw: (str(ids[raw]), *data) for raw, data in metadata.items()}


LAB_CODE = re.compile(r"[0-9]{1,8}-[0-9]|29303009|417181009")


def lab(row, site, key):
    stamp, raw, encounter, code, _, value, unit, kind = row
    unit = unit.strip()
    panel = None
    if code in PANELS and encounter.strip():
        token = json.dumps([raw, encounter, stamp])
        panel = UUID(bytes=fingerprint(key, site, b"panel", token)[:16])
    if code not in UNITS or kind.strip().lower() not in {"numeric", ""}:
        return (
            "aside",
            "vocabulary",
            "text or unsupported observation",
            code if code in UNITS or LAB_CODE.fullmatch(code) else None,
            None,
            None,
            None,
            panel,
        )
    n = numeric(value)
    if n is None:
        return (
            "aside",
            "number",
            "missing or invalid measurement",
            code,
            None,
            None,
            None,
            panel,
        )
    if (code == "10834-0" and unit == "g/L" and n < 10) or (
        code == "2885-2" and unit == "g/dL" and n >= 60
    ):
        return (
            "aside",
            "protein",
            "possible scale mismatch pending review",
            code,
            None,
            n,
            unit,
            panel,
        )
    if code == "33914-3" and unit == "mL/min":
        return (
            "aside",
            "index",
            "missing filtration surface index",
            code,
            None,
            n,
            unit,
            panel,
        )
    target = UNITS[code]
    number = n if unit == target else convert(code, n, unit, target)
    if number is None:
        return (
            "aside",
            "unit",
            "missing or incompatible unit",
            code,
            None,
            None,
            None,
            panel,
        )
    details = (code, None, number, target, panel)
    low, high = BOUNDS[code]
    if not low <= number <= high:
        return ("aside", "range", "measurement scale and unit", *details)
    if code in {"46240-8", "85343-2", "85344-0", "85352-3"} and number != int(number):
        return ("aside", "count", "fractional discrete count", *details)
    if unit == "[iU]/L":
        return ("kept", "enzyme", "activity alias to U/L", *details)
    if unit != target:
        return ("kept", "converted", "converted to canonical unit", *details)
    return ("kept", "numeric", "validated numeric unit", *details)


# Only recognized terms become ingredients. Never copy arbitrary text.
METFORMIN = re.compile(
    r"\b(?:metformin|glucophage|glumetza|fortamet|riomet|glucovance)\b", re.IGNORECASE
)
PARTNERS = {
    "glyburide",
    "glibenclamide",
    "sitagliptin",
    "empagliflozin",
    "dapagliflozin",
    "canagliflozin",
    "pioglitazone",
    "linagliptin",
    "saxagliptin",
    "alogliptin",
    "glipizide",
    "vildagliptin",
    "rosiglitazone",
    "repaglinide",
    "ertugliflozin",
}
CODE = re.compile(r"[0-9]{1,18}")
INSULINS = {
    "insulin",
    "insulin glargine",
    "insulin lispro",
    "insulin aspart",
    "insulin detemir",
    "insulin glulisine",
    "insulin degludec",
    "regular human insulin",
    "isophane human insulin",
}


@lru_cache(maxsize=1)
def label_vocabulary():
    # Reuse only the reviewed public names. A group name is compatible
    # with any of its members, a named combination requires every member.
    from .catalog import BRANDS, GROUPS, INGREDIENTS

    terms = {name: [{name}] for name in INGREDIENTS}
    terms.update({name: [set(group)] for name, group in GROUPS.items()})
    for code, brand in BRANDS.items():
        terms[brand.lower()] = [{x} for x in DRUGS[code].split("+")]
    for name in ("glumetza", "fortamet", "riomet"):
        terms[name] = [{"metformin"}]
    terms["glucovance"] = [{"metformin"}, {"glyburide"}]
    pattern = "|".join(map(re.escape, sorted(terms, key=len, reverse=True)))
    return re.compile(r"\b(?:" + pattern + r")\b"), terms


@lru_cache(maxsize=2048)
def conflicts(code, label):
    # A known code cannot turn an allergy, negation or supply into use.
    # A prefilled syringe with an actual drug is a formulation.
    if re.search(
        r"\b(?:no|never|not|without|refused|allergy|allergic|allergies|denied|declined)\b",
        label,
        re.IGNORECASE,
    ) or re.search(
        r"\b(?:pumps?|needles?|strips?|devices?|antibod(?:y|ies)|insulin syringes?)\b",
        label,
        re.IGNORECASE,
    ):
        return True
    if code not in DRUGS:
        return False
    ingredients = set(DRUGS[code].split("+"))
    pattern, terms = label_vocabulary()
    return any(
        group.isdisjoint(ingredients)
        for name in pattern.findall(" ".join(label.lower().split()))
        for group in terms[name]
    )


@lru_cache(maxsize=2048)
def product(code, label):
    label = label.lower()
    known = DRUGS.get(code)
    if conflicts(code, label):
        return (
            "aside",
            "conflict",
            "conflicting product or non-prescription wording",
            code,
        )
    if code in REVIEW_PRODUCTS and not METFORMIN.search(label):
        return ("kept", "brand", "sourced product mapping", code, known)
    if not known and METFORMIN.search(label):
        partners = set(re.findall(r"[a-z]+", label)) & PARTNERS
        if re.search(r"\bglucovance\b", label):
            partners.add("glyburide")
        ingredients = "+".join([*sorted(partners), "metformin"])
        return ("kept", "generic", "metformin ingredient evidence", code, ingredients)
    if known:
        return ("kept", "generic", "mapped product to ingredients", code, known)
    if re.search(r"\binsulin\b", label) and not re.search(r"\bsyringes?\b", label):
        forms = [
            term
            for term in sorted(INSULINS - {"insulin"})
            if re.search(r"\b" + term + r"\b", label)
        ]
        return (
            "kept",
            "generic",
            "insulin ingredient evidence",
            code,
            "+".join(forms) or "insulin",
        )
    return ("aside", "drug", "ingredient unresolved, review product", code)


def events(folder, source, people, site, key):
    seen = set()
    observation = source == "observations"
    condition = source == "conditions"
    report = reporter.get()
    for i, line, row in read(folder, source):
        if not row:
            report.warn(source, line, "record", "restore missing or extra CSV columns")
            yield i, ("aside", "columns", "wrong field count")
            continue
        # NUL cannot occur in valid PostgreSQL text. Fall back to an unambiguous
        # tuple representation for damaged inputs containing that separator.
        packed = "\x00".join(row)
        if packed.count("\x00") != len(row) - 1:
            packed = "\x00" + repr(row)
        digest = blake2b(packed.encode(), digest_size=20).digest()
        if digest in seen:
            yield i, ("removed", "duplicate", "exact repeated row")
            continue
        seen.add(digest)
        index = 3 if observation else 4 if condition else 5
        code = row[index].strip()
        if code != row[index]:
            report.warn(source, line, "CODE", "trimmed surrounding whitespace")
            row = (*row[:index], code, *row[index + 1 :])
        person = people.get(row[1 if observation else 2])
        if not person:
            report.warn(source, line, "PATIENT", "supply a matching parent")
            yield (
                i,
                (
                    "aside",
                    "parent",
                    "unknown patient",
                    None,
                    None,
                    None,
                    None,
                    code
                    if observation and (code in UNITS or LAB_CODE.fullmatch(code))
                    else None,
                ),
            )
            continue
        patient, birth, death, offset = person
        day = calendar(row[0])
        stop = calendar(row[1]) if not observation and row[1] else None
        broken_stop = not observation and row[1] and (not stop or (day and stop < day))
        if broken_stop:
            stop = None
            report.warn(source, line, "STOP", "correct end date, valid start retained")
        if day is None:
            report.warn(
                source,
                line,
                "DATE" if observation else "START",
                "supply a valid calendar day",
            )
        age = None
        if birth and day and day >= birth:
            age = (
                day.year
                - birth.year
                - ((day.month, day.day) < (birth.month, birth.day))
            )
        try:
            fields = (
                patient,
                day + offset if day else None,
                stop + offset if stop else None,
                age,
            )
        except OverflowError:
            raise InputIssue(
                location(
                    source,
                    line,
                    "DATE" if observation else "START/STOP",
                    "check dates outside shiftable range",
                )
            ) from None
        if observation:
            result = lab(row, site, key)
            if not day:
                result = ("aside", "date", "missing test day", *result[3:])
            elif (birth and day < birth) or (death and day > death):
                rule = "protein_chronology" if result[1] == "protein" else "chronology"
                result = ("aside", rule, "test date outside lifespan", *result[3:])
        elif condition:
            result = (
                ("kept", "diagnosis", "diagnosis code retained", code)
                if CODE.fullmatch(code)
                else ("aside", "code", "invalid diagnosis code")
            )
        else:
            if not CODE.fullmatch(code):
                report.warn(
                    source,
                    line,
                    "CODE",
                    "missing or invalid product code, checking ingredient evidence",
                )
            result = product(code if CODE.fullmatch(code) else None, row[6])
        # Apply this before the STOP warning and before a code-only product
        # can become eligible. Neither can rescue an impossible start.
        if (
            not observation
            and day
            and ((birth and day < birth) or (death and day > death))
        ):
            result = ("aside", "chronology", "start outside lifespan", *result[3:4])
        elif not observation and result[0] == "kept":
            if not day:
                result = (
                    "kept",
                    "start",
                    "start unknown, undated use only",
                    *result[3:],
                )
            elif broken_stop:
                result = ("kept", "stop", "invalid end omitted", *result[3:])
        if result[0] == "aside":
            column = {
                "unit": "UNITS",
                "index": "UNITS",
                "range": "VALUE/UNITS",
                "drug": "CODE/DESCRIPTION",
                "code": "CODE",
                "vocabulary": "TYPE/CODE",
                "chronology": "DATE" if observation else "START",
                "conflict": "CODE/DESCRIPTION",
                "date": "DATE",
            }.get(result[1], "VALUE")
            report.warn(source, line, column, "check " + result[2])
        yield i, (*result[:3], *fields, *result[3:])
