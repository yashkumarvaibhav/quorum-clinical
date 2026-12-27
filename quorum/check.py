"""Independent file-based cohort. Never reads staging or calls the cleaning functions."""

import csv
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def rows(folder, source):
    with (folder / (source + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, strict=True):
            if None not in row and None not in row.values():
                yield row


def valid_event(person, start, stop="", timestamp=True):
    try:
        pattern = "%Y-%m-%dT%H:%M:%SZ" if timestamp else "%Y-%m-%d"
        first = datetime.strptime(start, pattern)
        if first.strftime(pattern) != start:
            return None
        if stop:
            last = datetime.strptime(stop, pattern)
            if last < first or last.strftime(pattern) != stop:
                return None
        if person and person[0] <= first.date() <= person[1]:
            return first.date()
    except ValueError:
        pass
    return None


def reference(folder):
    entries = defaultdict(set)
    for row in rows(folder, "patients"):
        entries[row["Id"]].add(tuple(row.values()))
    people = {}
    for raw, group in entries.items():
        if not raw.strip() or len(group) != 1:
            continue
        _, born, died, *_ = group.pop()
        try:
            birth = date.fromisoformat(born)
            death = date.fromisoformat(died) if died else date.max
            if (
                born == str(birth)
                and (not died or str(death) == died)
                and birth <= death
            ):
                people[raw] = (birth, death)
        except ValueError:
            continue
    diagnosed = set()
    for row in rows(folder, "conditions"):
        raw = row["PATIENT"]
        if row["CODE"] == "44054006" and valid_event(
            people.get(raw), row["START"], row["STOP"], False
        ):
            diagnosed.add(raw)
    first = {}
    for row in rows(folder, "medications"):
        raw = row["PATIENT"]
        if (
            raw not in diagnosed
            or "metformin" not in row["DESCRIPTION"].casefold()
            or row["CODE"] != "860975"
        ):
            continue
        day = valid_event(people[raw], row["START"], row["STOP"])
        if day:
            first[raw] = min(day, first.get(raw, date.max))
    adult = {}
    for raw, day in first.items():
        born = people[raw][0]
        if (day.year, day.month, day.day) >= (born.year + 18, born.month, born.day):
            adult[raw] = day
    matches = set()
    for row in rows(folder, "observations"):
        if row["CODE"] != "4548-4" or row["TYPE"] != "numeric" or row["UNITS"] != "%":
            continue
        raw = row["PATIENT"]
        if raw not in adult or not re.fullmatch(
            r"[+-]?\d{1,12}(?:\.\d{1,12})?", row["VALUE"]
        ):
            continue
        try:
            if not Decimal("5.7") < Decimal(row["VALUE"]) <= 100:
                continue
        except InvalidOperation:
            continue
        day = valid_event(people[raw], row["DATE"])
        if day and day > adult[raw]:
            matches.add(raw)
    return len(matches)


def check_source(folder, source, expected, people):
    """Independently bind projected measurements to their original CSV positions."""
    with (folder / (source + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        key = header.index("Id" if source == "patients" else "PATIENT")
        for i, row in enumerate(reader, 1):
            fields = expected.readline().rstrip(b"\n").split(b"\t")
            if len(fields) != 15 or fields[1].decode() != source or int(fields[2]) != i:
                raise ValueError("source position mismatch")
            if fields[6] != rb"\N" and (
                len(row) != len(header)
                or row[key] not in people
                or fields[6].decode() != people[row[key]][0]
            ):
                raise ValueError("source person mismatch")
            if source == "observations" and fields[12] != rb"\N":
                unit = (
                    "U/L"
                    if row[3] in {"1742-6", "1920-8", "6768-6"} and row[6] == "[iU]/L"
                    else row[6]
                )
                if (
                    row[3] != fields[10].decode()
                    or unit != fields[13].decode()
                    or Decimal(row[5]) != Decimal(fields[12].decode())
                ):
                    raise ValueError("source measurement mismatch")
