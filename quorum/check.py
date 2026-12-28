"""Independent file calculation and source-position verification."""

import csv
import re
from datetime import date, datetime
from decimal import Decimal, localcontext

from .clean import STAMP, conflicts
from .diagnostic import InputIssue, location
from .measure import numeric


def rows(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        for row in reader:
            if len(row) == len(header):
                yield row


def written(value):
    try:
        value = value.strip()
        if not STAMP.fullmatch(value):
            return None
        if len(value) > 10:
            datetime.fromisoformat(value)
        token = re.split("[T ]", value, maxsplit=1)[0]
        day = date.fromisoformat(token)
        return day if day.isoformat() == token else None
    except ValueError:
        return None


def file_cohorts(folder):
    # Preserve the literal question separately from validated eligibility.
    births, deaths = {}, {}
    for r in rows(folder, "patients"):
        if r[0].strip():
            births.setdefault(r[0], set()).add(written(r[1]))
            deaths.setdefault(r[0], set()).add(written(r[2]))
    born = {
        k: next(iter(ds)) for k, ds in births.items() if len(ds) == 1 and None not in ds
    }
    died = {
        k: next(iter(ds))
        for k, ds in deaths.items()
        if len(ds) == 1 and None not in ds and k in born and next(iter(ds)) >= born[k]
    }

    def plausible(key, day):
        return not day or born[key] <= day <= died.get(key, date.max)

    diagnosed, valid = set(), set()
    for r in rows(folder, "conditions"):
        if r[4].strip() == "44054006" and r[2] in born:
            diagnosed.add(r[2])
            if plausible(r[2], written(r[0])):
                valid.add(r[2])
    first, clean = {}, {}
    for r in rows(folder, "medications"):
        key = r[2]
        if key not in diagnosed:
            continue
        names = set(re.findall(r"\w+", r[6].lower()))
        code = r[5].strip()
        if code not in {
            "860975",
            "861004",
            "861007",
            "861010",
            "860981",
            "861753",
        } and not names.intersection(
            {"metformin", "glucophage", "glumetza", "fortamet", "riomet", "glucovance"}
        ):
            continue
        start = written(r[0])
        if start:
            first[key] = min(start, first.get(key, date.max))
            if key in valid and plausible(key, start) and not conflicts(code, r[6]):
                clean[key] = min(start, clean.get(key, date.max))

    def adult(starts):
        return {
            k: d
            for k, d in starts.items()
            if (d.year, d.month, d.day)
            >= (born[k].year + 18, born[k].month, born[k].day)
        }

    eligible, validated = adult(first), adult(clean)
    # Independently evaluate the written predicate, then account for
    # measurement-quality exclusions. A held result cannot cancel another high.
    literal = set()
    matches = set()
    for r in rows(folder, "observations"):
        if r[3].strip() != "4548-4" or r[1] not in eligible and r[1] not in validated:
            continue
        day = written(r[0])
        key = r[1]
        if not day:
            continue
        n = numeric(r[5])
        if n is None:
            continue
        unit = r[6].strip()
        # Literal research predicate. No STOP, TYPE, death, range or catalog filter.
        if day > eligible.get(key, date.max) and unit == "%" and n > Decimal("5.7"):
            literal.add(key)
        if unit == "mmol/mol":
            # Compare IFCC directly with the inverse NGSP limits.
            with localcontext() as ctx:
                ctx.prec = 256
                high = Decimal("3.548") < n * Decimal("0.09148") <= Decimal("22.848")
        else:
            high = unit == "%" and Decimal("5.7") < n <= 25
        if (
            high
            and r[7].strip().casefold() in ("numeric", "")
            and day > validated.get(key, date.max)
            and plausible(key, day)
        ):
            matches.add(key)
    return literal, matches


def reference(folder):
    """Return the direct answer, distinguishing explicit quality adjustments."""
    from .diagnostic import reporter

    literal, matches = file_cohorts(folder)
    run = reporter.get()
    if run is not None:
        run.literal = literal
        run.matches = matches
    return len(matches)


class DateCheck:
    """Check retained dates against the file before byte-for-byte database verification."""

    def __init__(self, enabled):
        self.enabled = enabled
        self.shifted = set()
        self.files = set()
        self.ages_checked = 0
        self.ages_changed = 0

    def compare(self, source, row, fields, person):
        patient, birth, death, offset = person
        if source == "patients":
            # Conflicting or invalid parent fields may have been withheld.
            day = written(row[1]) if birth else None
            end = written(row[2]) if death else None
        else:
            day = written(row[0])
            end = written(row[1]) if source != "observations" and row[1] else None
            if end and day and end < day:
                end = None
        for original, stored in ((day, fields[7]), (end, fields[8])):
            if original is None and stored == rb"\N":
                continue
            if original is None or stored == rb"\N":
                raise ValueError("date coverage mismatch")
            delta = date.fromisoformat(stored.decode()) - original
            if delta != offset or bool(delta) != self.enabled:
                raise ValueError("date shift mismatch")
            self.files.add(source)
            if delta:
                self.shifted.add(patient)

        age = None
        if day and birth and day >= birth:
            age = (
                day.year
                - birth.year
                - ((day.month, day.day) < (birth.month, birth.day))
            )
            if source != "patients":
                self.ages_checked += 1
        if age != (None if fields[9] == rb"\N" else int(fields[9])):
            self.ages_changed += 1

    def summary(self):
        if self.ages_changed:
            raise ValueError("age verification failed")
        return {
            "enabled": self.enabled,
            "patients": len(self.shifted),
            "files": len(self.files),
            "agesChecked": self.ages_checked,
            "agesChanged": self.ages_changed,
        }


def check_source(folder, source, expected, people, dates):
    """Independently bind projected measurements to the original CSV positions."""
    from .measure import convert

    with (folder / (source + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        key = header.index("Id" if source == "patients" else "PATIENT")
        for i, row in enumerate(reader, 1):
            fields = expected.readline().rstrip(b"\n").split(b"\t")
            if len(fields) != 16 or fields[1].decode() != source or int(fields[2]) != i:
                raise InputIssue(
                    location(
                        source,
                        reader.line_num,
                        "record",
                        "source position mismatch, reload unchanged files",
                    )
                )
            if fields[6] != rb"\N" and (
                len(row) != len(header)
                or row[key] not in people
                or fields[6].decode() != people[row[key]][0]
            ):
                raise InputIssue(
                    location(
                        source,
                        reader.line_num,
                        header[key],
                        "source person mismatch, check linkage",
                    )
                )
            if fields[6] != rb"\N":
                dates.compare(source, row, fields, people[row[key]])
            if source == "observations" and fields[12] != rb"\N":
                target = fields[13].decode()
                source_unit = row[6].strip()
                value = Decimal(row[5])
                if target != source_unit:
                    value = convert(row[3].strip(), value, source_unit, target)
                if row[3].strip() != fields[10].decode() or value != Decimal(
                    fields[12].decode()
                ):
                    raise InputIssue(
                        location(
                            source,
                            reader.line_num,
                            "VALUE/UNITS",
                            "source measurement mismatch, check conversion and row order",
                        )
                    )
