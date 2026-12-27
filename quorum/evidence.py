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


def quantities(text, spans=None):
    # Mask embedded digits without changing source coordinates. A quotation
    # cannot turn the 6 in 6.5 into a cutoff or hide a neighboring unit.
    masked = re.sub(
        r"\b(?:typ[e]?[ -]?2|kg/m2|mm\[hg\])\b", lambda m: " " * len(m[0]), text
    )
    for m in NUMBER.finditer(masked):
        if spans is None or any(a <= m.start() and m.end() <= b for a, b in spans):
            yield Decimal(SMALL.get(m[0], m[0])), m


def numbers(text):
    return (n for n, _ in quantities(text))


def age_number(field, age, words, source, spans):
    """Return the number actually cited, or None for the adult convention."""
    if type(age) is not int or not 0 <= age <= 150:
        raise ValueError("age must be an integer from 0 to 150")
    if (
        field == "min_age"
        and age == 18
        and re.search(r"\b(?:adults?|grown[- ]ups?)\b", words)
    ):
        return None
    for n, match in quantities(source, spans):
        if n != int(n):
            continue
        prefix = source[: match.start()]
        if re.search(r"(?:under|younger than|less than|below|(?<!<)<)\s*$", prefix):
            if field == "max_age" and age == n - 1:
                return n
        elif re.search(r"(?:over|older than|more than|above|>)\s*$", prefix):
            if field == "min_age" and age == n + 1:
                return n
        elif age == n:
            return n
    raise ValueError("use inclusive completed years supported by age_words")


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


INTERVAL = re.compile(r"\b(\d+|[a-z]+)[ -](day|week|month|year)s?\b")


def window(text):
    for m in INTERVAL.finditer(text):
        n = m[1]
        count = int(n) if n.isdigit() else SMALL.get(n, 1 if n in ("a", "an") else None)
        if count:
            yield count * DAYS[m[2]]


UNIT = re.compile(
    r"\s*(%|percent\b|[a-zµμ]+(?:\[[a-z]+\])?\s*/\s*[a-zµμ]+\d*|"
    r"mm\[?hg\]?|(?:kgs?|lbs?|pounds?|cm|mm|mg|g|ml|dl|pg|fl|ng|mcg|ug|mmol|mol)\b)"
)


def check_limit(event, text, source, spans, hints):
    value = Decimal(event.value)
    occurrences = [
        m
        for n, m in quantities(source, spans)
        if n == value
        and not INTERVAL.match(source, m.start())
        and m[0] not in ("once", "twice", "thrice")
    ]
    if not occurrences or value not in numbers(text):
        raise ValueError("lab limit is missing from its words")
    expected = event.unit.lower().replace("[", "").replace("]", "")
    for match in occurrences:
        suffix = source[match.end() :]
        unit = UNIT.match(suffix)
        if unit:
            stated = (
                unit[1]
                .replace("percent", "%")
                .replace("[", "")
                .replace("]", "")
                .replace(" ", "")
            )
            if stated != expected:
                raise ValueError("incompatible unit. Ask for a value in " + event.unit)
        for op, pattern in COMPARISONS.items():
            if re.search(r"(?:" + pattern + r")\s*$", source[: match.start()]):
                if event.op != op:
                    raise ValueError(f"comparison should be {op}")
                break
        else:
            hints.append("Check the comparison for this result against your wording.")


def check_event(event, text, row, source, spans, hints):
    """Look for direct contradictions in this filter's own excerpts."""
    mentioned = {NAMES[m[0].lower()] for m in MENTION.finditer(text)}
    if row["term"] not in mentioned:
        if mentioned:
            raise ValueError("quote the words identifying " + row["name"])
        hints.append("Check that this is the clinical term you meant.")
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
        check_limit(event, text, source, spans, hints)
        nums.remove(Decimal(event.value))
    if (
        event.min_count > 1
        and event.min_count not in nums
        and not (event.min_count - 1 in nums and re.search(r"more than|over|>", text))
    ):
        raise ValueError("min_count is missing from its words")
    if event.within_days and event.within_days not in window(text):
        raise ValueError("within_days must match the quoted interval")
    for enabled, cue, name in (
        (event.exclude, NEGATIVE, "exclusion"),
        (event.latest, LATEST, "latest result"),
    ):
        if enabled and not cue.search(text):
            if not cue.search(source):
                raise ValueError(f"quote the {name} or remove it")
            hints.append(f"Confirm the {name} applies to this filter.")
    if event.when != "any":
        if not re.search(
            r"\b(?:after|before|prior|since|following|followed|same|on|subsequent|later|earlier|post|pre|then|preceded|from|within|during)\b",
            text,
        ):
            hints.append("Check when this happens relative to the starting event.")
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
    hints: list[str] = field(default_factory=list)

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
        hints = []
        check_event(event, text, row, question.lower(), spans, hints)
        self.hints.extend(f"{row['name']} — {hint}" for hint in hints)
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
                path = f"{group}.{len(accepted)}"
                event = result.event(question, path, e)
                # An identical required occurrence is already guaranteed by
                # the anchor. Never remove a distinct repeat or dated event.
                if group == "all" and event == p.get("anchor"):
                    del result.sources[path]
                    result.labels.pop()
                    continue
                accepted.append(event)
            except ValueError as exc:
                errors.append(f"{group}[{i}]: {exc}")
        if accepted:
            p[group] = accepted
    text = question.lower()
    ages = []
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
                number = age_number(k, raw[k], words, text, spans)
                if k == "max_age" and raw[k] < p.get("min_age", 0):
                    raise ValueError("maximum age below minimum")
                if number is not None:
                    ages.append(number)
            p[k] = raw[k]
            result.sources[k] = spans
        except ValueError as exc:
            errors.append(f"{k}: {exc}")
    # A one-element disjunction is a requirement. Keep its evidence attached.
    if len(p.get("any", [])) == 1 and len(raw["any"]) == 1:
        required = p.setdefault("all", [])
        result.sources[f"all.{len(required)}"] = result.sources.pop("any.0")
        required.extend(p.pop("any"))
    if p:
        result.plan = Plan.parse(p).model_dump(mode="json", exclude_unset=True)
    else:
        errors.append("provide at least one supported filter")
    events = (
        ([p["anchor"]] if "anchor" in p else []) + p.get("all", []) + p.get("any", [])
    )
    errors.extend(omissions(text, p, events, result.labels, result.hints))
    check_numbers(text, p, events, ages, result)
    result.hints = list(dict.fromkeys(result.hints))
    return result


def check_numbers(text, p, events, ages, result):
    said = Counter(numbers(text))
    used = Counter(ages)
    if re.search(r"\badults?\b", text) and "min_age" not in p:
        result.errors.append("missing adult age bound")
    for e in events:
        if "value" in e:
            used[Decimal(e["value"])] += 1
        if e.get("min_count", 1) > 1:
            count = e["min_count"]
            used[count - 1 if count not in said and "more than" in text else count] += 1
        if "within_days" in e:
            for unit, scale in DAYS.items():
                amount = Decimal(e["within_days"]) / scale
                if unit in text and amount in said:
                    used[amount] += 1
                    break
    # A single number cannot justify two independent cutoffs, even if
    # both filters cite the entire question.
    if used - said:
        # The source cannot disambiguate the competing claims. None of
        # this attempt is safe to offer as a prefilled fallback.
        result.errors.append("use a separate quoted number for each limit")
        result.plan = {}
        result.labels = []
        result.sources = {}
        result.hints = []
        return
    for n in said - used:
        # One event is the default. A lab value of one still needs a comparison.
        if n != 1 or re.search(
            r"(?:[<>]=?|above|below|over|under|exactly|equal to)\s*(?:1|one)\b", text
        ):
            result.errors.append(f"missing number {n}")


def omissions(text, p, events, labels, hints):
    """Account for explicit facts even if the model left them out of its excerpts."""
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
        if "anchor" in p and p.keys() & {"min_age", "max_age"}:
            hints.append(
                "Check whether the timing refers only to age at the starting event."
            )
        else:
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
