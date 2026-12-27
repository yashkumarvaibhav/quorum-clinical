"""Check quoted evidence against the screened text. Only resolved filters reach Plan."""

import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from difflib import get_close_matches

from pydantic import ValidationError

from .catalog import BRANDS, entries, key, search
from .plan import Event, Plan

KINDS = {"diagnosis", "drug", "product", "lab"}
REVIEWED = [
    {k: row[k] for k in ("kind", "name", "term", "unit") if row.get(k)}
    for row in entries()
]
BY_ID = {(row["kind"], row["term"]): row for row in REVIEWED}
# Unambiguous short names. Do not silently take the first fuzzy search result.
ALIASES = {
    "type 2 diabetes mellitus": "44054006",
    "heart attack": "22298006",
    "heart attacks": "22298006",
    "ldl cholesterol": "18262-6",
    "hdl cholesterol": "2085-9",
    "systolic bp": "8480-6",
    "diastolic bp": "8462-4",
    "diabetes": "44054006",
    "diabetic": "44054006",
    "diabetics": "44054006",
    "type ii diabetes": "44054006",
    "asthmatics": "195967001",
    "asthmatic": "195967001",
    "hypertensive": "59621000",
    "high blood pressure": "59621000",
    "smoking status": "72166-2",
    "daily tobacco smoking": "449868002",
    "daily tobacco smoker": "449868002",
    "smoke tobacco daily": "449868002",
    "daily smoking": "449868002",
    "daily tobacco use": "449868002",
    "hemoglobin": "718-7",
    "haemoglobin": "718-7",
    "hgb": "718-7",
    "hba1c": "4548-4",
    "a1c": "4548-4",
    "hemoglobin a1c": "4548-4",
    "glycated hemoglobin": "4548-4",
    "egfr": "33914-3",
    "bmi": "39156-5",
    "ldl": "18262-6",
    "hdl": "2085-9",
    "weight": "29463-7",
    "height": "8302-2",
    "systolic": "8480-6",
    "diastolic": "8462-4",
    "blood glucose": "2339-0",
    "blood sugar": "2339-0",
    "total protein": "2885-2",
    **{name.lower(): code for code, name in BRANDS.items()},
}
NAMES = {r["name"].lower(): r["term"] for r in REVIEWED if r["kind"] != "product"}
NAMES.update(ALIASES)
MENTION = re.compile(
    r"\b(?:" + "|".join(map(re.escape, sorted(NAMES, key=len, reverse=True))) + r")\b",
    re.IGNORECASE,
)
SHORT = {key(n): code for n, code in ALIASES.items()}


def resolve(kind, name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 180:
        raise ValueError(f"provide a plain {kind} name")
    needle = key(name)
    rows = search(name, kind)
    if (kind, SHORT.get(needle)) in BY_ID:
        return BY_ID[kind, SHORT[needle]]
    exact = [r for r in rows if key(r["name"]) == needle]
    if len(exact) == 1:
        return BY_ID[kind, exact[0]["term"]]
    if (
        len(rows) == 1
        and len(needle) >= 3
        and re.search(
            r"\b" + re.escape(name.strip()) + r"\b", rows[0]["name"], re.IGNORECASE
        )
    ):
        return BY_ID[kind, rows[0]["term"]]
    names = [r["name"] for r in REVIEWED if r["kind"] == kind]
    near = [r["name"] for r in rows[:4]] or get_close_matches(
        name.lower(), [n.lower() for n in names], n=4, cutoff=0.48
    )
    reason = "ambiguous" if rows else "unknown"
    raise ValueError(
        f"{reason} {kind}. Similar names: "
        + (", ".join(near) or "none. Ask for a different name")
    )


def quotes(question, words):
    parts = words if isinstance(words, list) else [words]
    if not 1 <= len(parts) <= 5:
        raise ValueError("copy the exact words for this filter")
    spans = []
    for piece in parts:
        if not isinstance(piece, str) or not piece.strip() or piece not in question:
            raise ValueError("copy exact words from the question or reply")
        match = re.search(r"(?<!\w)" + re.escape(piece) + r"(?!\w)", question)
        if not match:
            raise ValueError("copy complete words from the question")
        start = match.start()
        spans.append([start, start + len(piece)])
    return " ".join(parts).lower(), spans


SMALL = dict(
    zip(
        ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"],
        range(1, 11),
    )
) | {"once": 1, "twice": 2, "thrice": 3}
NUMBER = re.compile(r"(?<![a-z\d.])(?:-?\d+(?:\.\d+)?|" + "|".join(SMALL) + r"\b)")
DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}


def numbers(text):
    text = re.sub(r"\b(?:typ[e]?[ -]?2|kg/m2|mm\[hg\])\b", " ", text)
    for m in NUMBER.finditer(text):
        n = m[0]
        yield Decimal(SMALL.get(n, n))


def age_ok(field, age, text):
    if type(age) is not int or not 0 <= age <= 150:
        return False
    if (
        field == "min_age"
        and age == 18
        and re.search(r"\b(?:adults?|grown[- ]ups?)\b", text)
    ):
        return True
    for n in numbers(text):
        if n != int(n):
            continue
        prefix = text.split(str(int(n)), 1)[0]
        if re.search(r"(?:under|younger than|less than|below|(?<!<)<)\s*$", prefix):
            if field == "max_age" and age == n - 1:
                return True
        elif re.search(r"(?:over|older than|more than|above|>)\s*$", prefix):
            if field == "min_age" and age == n + 1:
                return True
        elif age == n:
            return True
    return False


def sex(text):
    female = re.search(r"\b(wom[ae]n|females?|girls?|ladies)\b", text)
    male = re.search(r"\b(m[ae]n|males?|boys?)\b", text)
    if bool(female) != bool(male):
        return "F" if female else "M"


NEGATIVE = re.compile(
    r"\b(?:no(?! more| less| fewer| later| earlier)|never|without|not|exclude[ds]?|excluding|none|neither|absence|free of)\b|n't\b"
)
LATEST = re.compile(r"\b(latest|last|most recent|newest|final)\b")
COMPARISONS = {
    ">=": r">=|at least|no less than|greater than or equal to",
    "<=": r"<=|at most|no more than|less than or equal to",
    ">": r">|above|over|greater than|more than|exceeded|higher than",
    "<": r"<|below|under|less than|lower than",
    "=": r"=|exactly|equal to",
}


def window(text):
    for m in re.finditer(r"\b(\d+|[a-z]+)[ -](day|week|month|year)s?\b", text):
        n = m[1]
        count = int(n) if n.isdigit() else SMALL.get(n, 1 if n in ("a", "an") else None)
        if count:
            yield count * DAYS[m[2]]


def check_event(event, text, row):
    """Look for direct contradictions in this filter's own excerpts."""
    mentioned = {NAMES[m[0].lower()] for m in MENTION.finditer(text)}
    if row["term"] not in mentioned:
        tokens = set(re.findall(r"[a-z0-9]{3,}", row["name"].lower()))
        if mentioned or not tokens.intersection(re.findall(r"[a-z0-9]+", text)):
            raise ValueError("quote the words identifying " + row["name"])
    if len(mentioned) > 1:
        # A broad quote must not borrow a number from another named clause.
        relevant = []
        for part in re.split(r"\s+(?:and|or)\s+", text):
            terms = {NAMES[m[0]] for m in MENTION.finditer(part)}
            if not terms or row["term"] in terms:
                relevant.append(part)
        text = " ".join(relevant)
    nums = list(numbers(text))
    if event.op:
        value = Decimal(event.value)
        if value not in nums:
            raise ValueError("lab limit is missing from its words")
        nums.remove(value)
        for op, pattern in COMPARISONS.items():
            if re.search(
                r"(?:" + pattern + r")\s*" + re.escape(str(value)) + r"(?:\.0+)?(?!\d)",
                text,
            ):
                if event.op != op:
                    raise ValueError(f"comparison should be {op}")
                break
        for unit in re.findall(
            r"\d\s*(%|percent\b|[a-z]+/[a-z]+\d*|mmhg|kg\b|lbs?\b|cm\b)", text
        ):
            if unit.replace("percent", "%") != event.unit.lower().replace(
                "[", ""
            ).replace("]", ""):
                raise ValueError("incompatible unit. Ask for a value in " + event.unit)
    if (
        event.min_count > 1
        and event.min_count not in nums
        and not (event.min_count - 1 in nums and re.search(r"more than|over|>", text))
    ):
        raise ValueError("min_count is missing from its words")
    if event.within_days and event.within_days not in window(text):
        raise ValueError("within_days must match the quoted interval")
    if event.exclude and not NEGATIVE.search(text):
        raise ValueError("quote the exclusion or remove exclude")
    if event.latest and not LATEST.search(text):
        raise ValueError("quote latest or remove latest")
    if event.when != "any":
        if not re.search(
            r"\b(?:after|before|prior|since|following|followed|same|on|subsequent|later|earlier|post|pre|then|preceded|from|within|during)\b",
            text,
        ):
            raise ValueError("include the relative time in words or remove when")
        if re.search(r"\bon or (after|before)\b", text) and not event.when.startswith(
            "on_or_"
        ):
            raise ValueError("use inclusive timing")
        if re.search(r"\b(after|before)\b", text) and event.when not in text.replace(
            " ", "_"
        ):
            raise ValueError("check timing direction and inclusivity")


@dataclass
class Checked:
    plan: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    labels: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def event(self, question, path, raw):
        if not isinstance(raw, dict) or len(KINDS & raw.keys()) != 1:
            raise ValueError("use one diagnosis, drug, product or lab")
        e = raw.copy()
        kind = next(iter(KINDS & e.keys()))
        row = resolve(kind, e[kind])
        text, spans = quotes(question, e.pop("words", None))
        e[kind] = row["term"]
        if path == "anchor" and e.keys() & {
            "when",
            "min_count",
            "within_days",
            "exclude",
        }:
            raise ValueError("remove timing, repetitions and exclusions from anchor")
        if path != "anchor" and "when" in e and "anchor" not in self.plan:
            raise ValueError("when needs a resolved anchor")
        if "within_days" in e and e.get("when", "any") in ("any", "same"):
            raise ValueError("within_days needs before or after timing")
        if kind == "lab" and e.keys() & {"op", "value", "unit"}:
            unit = row.get("unit")
            if not unit or not {"op", "value"} <= e.keys():
                raise ValueError("a lab comparison needs a numeric lab, op and value")
            if "unit" in e and e["unit"] != unit:
                raise ValueError("incompatible unit. Expected " + unit)
            e["unit"] = unit
            for start, end in spans:
                if re.search(r"\d$", question[start:end]) and re.match(
                    r"\s*(?:[a-z]+/[a-z]+|kg\b|lbs?\b|mmhg)",
                    question[end:],
                    re.IGNORECASE,
                ):
                    raise ValueError("include the stated unit in words")
        if e.get("latest") and kind != "lab":
            raise ValueError("latest only applies to labs")
        if (e.get("latest") or e.get("exclude")) and e.get("min_count", 1) != 1:
            raise ValueError("a repeated event cannot use latest or exclude")
        if e.keys() - Event.model_fields.keys():
            raise ValueError("remove unknown event fields")
        try:
            event = Event.model_validate(e)
        except ValidationError as exc:
            issue = exc.errors(
                include_input=False, include_url=False, include_context=False
            )[0]
            field_name = next(iter(issue["loc"]), "event")
            detail = (
                issue["msg"] if issue["loc"] else "check numeric value and selector"
            )
            raise ValueError(f"{field_name}: {detail}") from None
        if path == "anchor" and event.latest and event.op:
            raise ValueError("a latest anchor cannot filter by value")
        check_event(event, text, row)
        self.sources[path] = spans
        self.labels.append(row)
        return event.model_dump(mode="json", exclude_unset=True)


def check_draft(question, raw):
    result = Checked()
    p, errors = result.plan, result.errors
    if not isinstance(raw, dict):
        errors.append("plan must be an object")
        return result
    if raw.keys() - Plan.model_fields.keys() - {"age_words", "sex_words"}:
        errors.append("remove unknown plan fields")
    if "anchor" in raw:
        try:
            p["anchor"] = result.event(question, "anchor", raw["anchor"])
        except ValueError as exc:
            errors.append(f"anchor: {exc}")
    for group in ("all", "any"):
        rows = raw.get(group, [])
        if not isinstance(rows, list) or group == "any" and group in raw and not rows:
            errors.append(group + " needs an event array")
            continue
        accepted = []
        for i, e in enumerate(rows):
            if i >= 8 or len(accepted) + len(p.get("all", [])) >= 8:
                errors.append("at most eight combined events")
                break
            try:
                accepted.append(result.event(question, f"{group}.{len(accepted)}", e))
            except ValueError as exc:
                errors.append(f"{group}[{i}]: {exc}")
        if accepted:
            p[group] = accepted
    text = question.lower()
    for k in ("sex", "min_age", "max_age"):
        if k not in raw:
            continue
        try:
            words, spans = quotes(
                question, raw.get("sex_words" if k == "sex" else "age_words")
            )
            if k == "sex":
                if (
                    raw[k] not in ("M", "F")
                    or sex(words) != raw[k]
                    or sex(text) != raw[k]
                ):
                    raise ValueError("sex must match the quoted words")
            else:
                if "anchor" not in p:
                    raise ValueError("age needs a dated anchor")
                if not age_ok(k, raw[k], words):
                    raise ValueError(
                        "use inclusive completed years supported by age_words"
                    )
                if k == "max_age" and raw[k] < p.get("min_age", 0):
                    raise ValueError("maximum age below minimum")
            p[k] = raw[k]
            result.sources[k] = spans
        except ValueError as exc:
            errors.append(f"{k}: {exc}")
    if p:
        result.plan = Plan.parse(p).model_dump(mode="json", exclude_unset=True)
    else:
        errors.append("provide at least one supported filter")
    errors.extend(omissions(text, p, result.labels))
    return result


def omissions(text, p, labels):
    """Account for explicit facts even if the model left them out of its excerpts."""
    events = (
        ([p["anchor"]] if "anchor" in p else []) + p.get("all", []) + p.get("any", [])
    )
    terms = {row["term"] for row in labels}
    matches = list(MENTION.finditer(text))
    for m in matches:
        if NAMES[m[0]] not in terms:
            yield "missing selector for " + m[0]
        tail = text[m.end() :]
        pair = re.match(r" (?:and|or) ([a-z]+)[?.!]*$", tail)
        if (
            pair
            and pair[1] not in NAMES
            and pair[1]
            not in [
                "more",
                "older",
                "younger",
                "less",
                "above",
                "below",
                "over",
                "under",
            ]
        ):
            yield "check the second term or ask for clarification"
    if sex(text) != p.get("sex"):
        yield "missing or incorrect sex filter"
    said = Counter(numbers(text))
    used = Counter()
    if "min_age" in p:
        used[p["min_age"] if p["min_age"] in said else p["min_age"] - 1] += 1
    if "max_age" in p:
        used[p["max_age"] if p["max_age"] in said else p["max_age"] + 1] += 1
    if re.search(r"\badults?\b", text) and "min_age" not in p:
        yield "missing adult age bound"
    for e in events:
        if "value" in e:
            used[Decimal(e["value"])] += 1
        if "min_count" in e:
            count = e["min_count"]
            used[count - 1 if count not in said and "more than" in text else count] += 1
        if "within_days" in e:
            for unit, scale in DAYS.items():
                amount = Decimal(e["within_days"]) / scale
                if unit in text and amount in said:
                    used[amount] += 1
                    break
    for n in said - used:
        # One event is the default. A lab value of one still needs a comparison.
        if n != 1 or re.search(
            r"(?:[<>]=?|above|below|over|under|exactly|equal to)\s*(?:1|one)\b", text
        ):
            yield f"missing number {n}"
    if len(p.get("any", [])) > 1 and not re.search(
        r"\b(?:or|either|any|one of|alternativ\w*)\b|/", text
    ):
        yield "alternatives need support in the question"
    if NEGATIVE.search(text) and not any(e.get("exclude") for e in events):
        yield "missing exclusion"
    if LATEST.search(text) and not any(e.get("latest") for e in events):
        yield "missing latest lab"
    if re.search(r"\b(?:before|after|same day)\b", text) and not any(
        e.get("when", "any") != "any" for e in events
    ):
        yield "missing relative timing"
    if (
        len(terms) > 1
        and not p.get("any")
        and re.search(
            r"\bor (?!more|less|before|after|above|below|over|under|equal|older|younger|higher|lower|later|earlier)[a-z]",
            text,
        )
    ):
        yield "check alternatives in any"
    if (
        "anchor" in p
        and not p.keys() & {"min_age", "max_age"}
        and not any(e.get("when") for e in events)
    ):
        yield "anchor needs an age or relative time"
    # A direct 'X after Y' with the names reversed is unsafe even with valid quotes.
    if (
        "anchor" in p
        and len(events) == 2
        and len(terms) == 2
        and len(matches) == 2
        and re.fullmatch(
            r"\s+(?:after|before)\s+", text[matches[0].end() : matches[1].start()]
        )
        and labels[0]["term"] == NAMES[matches[0][0]]
    ):
        yield "check anchor and event order"
