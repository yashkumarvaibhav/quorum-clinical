"""Check quoted evidence against the screened text. Only resolved filters reach Plan."""

import itertools
import re
from dataclasses import dataclass, field
from decimal import Decimal
from difflib import get_close_matches

from pydantic import ValidationError

from .catalog import BRANDS, SPOKEN, entries, key, search
from .plan import Event, Plan
from .quantities import canonical, read_unit

KINDS = {"diagnosis", "drug", "product", "lab"}
REVIEWED = [
    {k: row[k] for k in ("kind", "name", "term", "unit") if row.get(k)}
    for row in entries()
]
# The provider receives formulation labels, never name-like brands.
for row in REVIEWED:
    if row["kind"] == "product":
        row["name"] = SPOKEN.get(("product", row["term"]), row["name"])
BY_ID = {(row["kind"], row["term"]): row for row in REVIEWED}
# Unambiguous short names. Do not silently take the first fuzzy search result.
ALIASES = {
    "obesity diagnosis": "162864005",
    "severe obesity diagnosis": "408512008",
    "heavier": "29463-7",
    "weighing": "29463-7",
    "stand": "8302-2",
    "tall": "8302-2",
    "alzheimer's": "26929004",
    "neoplasm of the prostate": "126906006",
    "afib": "49436004",
    "a-fib": "49436004",
    "chf": "88805009",
    "congestive heart failure": "88805009",
    "plavix": "clopidogrel",
    "psa": "2857-1",
    "gicht": "90560007",
    "metformina": "metformin",
    "insulina": "insulin",
    "insuline": "insulin",
    "hipertensión": "59621000",
    "cerebrovascular accident": "230690007",
    "t2dm": "44054006",
    "aspirina": "aspirin",
    "aspirine": "aspirin",
    "anémie": "271737000",
    "anämie": "271737000",
    "anemia": "271737000",
    "pneumonie": "233604007",
    "neumonía": "233604007",
    "hipertension": "59621000",
    "diabete": "44054006",
    "gota": "90560007",
    "asthme": "195967001",
    "diabète": "44054006",
    "diabéticos": "44054006",
    "diabète de type 2": "44054006",
    "bluthochdruck": "59621000",
    "hipertensão": "59621000",
    "insulin": "insulin",
    "goutte": "90560007",
    "hypertensives": "59621000",
    "prostate specific antigen": "2857-1",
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
    "taller": "8302-2",
    "shorter": "8302-2",
    "platelet mean volume": "32623-1",
    "asma": "195967001",
    "metformine": "metformin",
    "weighed": "29463-7",
    "temperature": "8310-5",
    "weight": "29463-7",
    "height": "8302-2",
    "systolic blood pressure": "8480-6",
    "diastolic blood pressure": "8462-4",
    "systolic": "8480-6",
    "diastolic": "8462-4",
    "blood glucose": "2339-0",
    "blood sugar": "2339-0",
    "total protein": "2885-2",
    **{name.lower(): code for code, name in BRANDS.items()},
}
NAMES = {r["name"].lower(): r["term"] for r in REVIEWED if r["kind"] != "product"}
for (_, term), phrase in SPOKEN.items():
    ALIASES.setdefault(phrase.lower(), term)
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
    if not needle:
        raise ValueError("empty clinical term")
    if (kind, SHORT.get(needle)) in BY_ID:
        return BY_ID[kind, SHORT[needle]]
    rows = search(name, kind)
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
        if not isinstance(piece, str) or not piece.strip():
            raise ValueError("copy exact words from the question or reply")
        match = re.search(r"(?<!\w)" + re.escape(piece) + r"(?!\w)", question)
        if not match:
            # Resolve a capitalization difference back to the actual source.
            match = re.search(
                r"(?<!\w)" + re.escape(piece) + r"(?!\w)", question, re.IGNORECASE
            )
        if not match:
            # Shared verbs in coordinated phrases can yield non-contiguous
            # excerpts. Require every token in order and retain real offsets.
            cursor = 0
            pieces = re.findall(r"\S+", piece)
            if len(pieces) < 2:
                raise ValueError("copy complete words from the question")
            for token in pieces:
                found = re.compile(
                    r"(?<!\w)" + re.escape(token) + r"(?!\w)", re.IGNORECASE
                ).search(question, cursor)
                if not found:
                    raise ValueError("copy complete words from the question")
                spans.append([found.start(), found.end()])
                cursor = found.end()
            continue
        start = match.start()
        spans.append([start, start + len(piece)])
    return " ".join(question[a:b] for a, b in spans).lower(), spans


SMALL = dict(
    zip(
        ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"],
        range(1, 11),
    )
) | {"once": 1, "twice": 2, "thrice": 3}
NUMBER = re.compile(r"(?<![a-z\d.])(?:-?\d+(?:\.\d+)?|(?:" + "|".join(SMALL) + r")\b)")
DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}


def quantities(text, spans=None):
    # Mask embedded digits without changing source coordinates. A quotation
    # cannot turn the 6 in 6.5 into a cutoff or hide a neighboring unit.
    masked = MENTION.sub(
        lambda m: " " * len(m[0]) if any(c.isdigit() for c in m[0]) else m[0], text
    )
    masked = re.sub(
        r"\b(?:typ[e]?[ -]?2|kg/m2|mm\[hg\])\b", lambda m: " " * len(m[0]), masked
    )
    for m in NUMBER.finditer(masked):
        if spans is None or any(a <= m.start() and m.end() <= b for a, b in spans):
            yield Decimal(SMALL.get(m[0], m[0])), m


def numbers(text):
    return (n for n, _ in quantities(text))


AGE_BAND = re.compile(r"\bbetween (\d{1,3}) and (\d{1,3})\b(?!\.\d|%)")


def age_bands(text):
    """Distinguish age language from numeric tests and time intervals."""
    for band in AGE_BAND.finditer(text):
        before, after = text[: band.start()], text[band.end() :]
        if re.match(r" (?:days?|weeks?|months?|tests?|records?)\b", after):
            continue
        if (
            not before
            or re.search(
                r"\b(?:age|aged|ages|women|men|patients|people|adults|those|anyone|everyone|how many)(?: (?:who )?(?:was|were|are))? $",
                before,
            )
            or re.match(r" years? old\b", after)
        ):
            yield band


def ranges_supported(text, raw, events):
    """Each 'between' needs its own evidence, including mixed age/lab questions."""
    intervals = len(re.findall(r"\bbetween\b", text))
    lab_ranges = sum("upper_op" in e for e in events)
    bands = list(age_bands(text))
    if not bands:
        return intervals == lab_ranges
    if len(bands) != 1 or intervals != lab_ranges + 1:
        return False
    band = bands[0]
    if (int(band[1]), int(band[2])) != (raw.get("min_age"), raw.get("max_age")):
        return False
    try:
        _, spans = quotes(text, raw.get("age_words"))
    except ValueError:
        return False
    return all(
        any(a <= band.start(i) and band.end(i) <= b for a, b in spans) for i in (1, 2)
    )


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
        if re.search(
            r"(?:before (?:they turned|turning|(?:the )?age(?: of)?)|under(?: age)?|younger than|less than|below|(?<!<)<)\s*$",
            prefix,
        ):
            if field == "max_age" and age == n - 1:
                return n
        elif re.search(r"(?:over|(?<!no )older than|more than|above|>)\s*$", prefix):
            if field == "min_age" and age == n + 1:
                return n
        elif re.search(r"(?:at least|>=)\s*$", prefix) or re.match(
            r"\s+(?:years? )?or (?:older|over|more)\b", source[match.end() :]
        ):
            if field == "min_age" and age == n:
                return n
        elif re.search(r"(?:no older than|at most|<=)\s*$", prefix) or re.match(
            r"\s+(?:years? )?or (?:younger|under|less)\b", source[match.end() :]
        ):
            if field == "max_age" and age == n:
                return n
        elif re.match(r"\s*\+", source[match.end() :]) or re.search(
            r"already turned\s*$", prefix
        ):
            if field == "min_age" and age == n:
                return n
        elif age == n:
            return n
    raise ValueError("use inclusive completed years supported by age_words")


def sex(text):
    female = re.search(
        r"\b(auraton|aurat|mahilaon|mahilayein|mahila|mulheres|femmes?|frauen|mujeres|mujer|wom[ae]n|females?|girls?|ladies)\b",
        text,
    )
    male = re.search(
        r"\b(purushon|purush|aadmiyon|aadmi|hommes?|hombres?|männer|homens|m[ae]n|males?|boys?)\b",
        text,
    )
    if bool(female) != bool(male):
        return "F" if female else "M"


NEGATIVE = re.compile(
    r"\b(?:sin|ohne|sans|sem|bina|lack|no(?! older| more| less| fewer| later| earlier| higher| lower)|never|without|not(?! (?:above|below|over|under|greater than|less than|more than) \d)|exclude[ds]?|excluding|none|neither|absence|free of)\b|n't\b"
)
LATEST = re.compile(r"\b(latest|last|most recent|newest|final)\b")
COMPARISONS = {
    ">=": r"not below|not under|not less than|no lower than|reached or exceeded|at or above|equal to or above|>=|at least|no less than|greater than or equal to",
    "<=": r"not above|not over|not more than|not greater than|no higher than|at or below|equal to or below|<=|at most|no more than|less than or equal to",
    ">": r">|above|over|greater than|more than|exceeded|in excess of|heavier than|higher than|taller than",
    "<": r"<|below|under|less than|lower than|shorter than",
    "=": r"=|exactly|equal to",
}


INTERVAL = re.compile(r"\b(\d+|[a-z]+)[ -](day|week|month|year)s?\b")


def window(text):
    if re.search(r"\bthe day (?:after|before)\b", text):
        yield 1
    for m in INTERVAL.finditer(text):
        n = m[1]
        count = int(n) if n.isdigit() else SMALL.get(n, 1 if n in ("a", "an") else None)
        if count:
            yield count * DAYS[m[2]]


def check_limit(
    event, text, question, spans, claimed_unit, used, hints, unit_reply, proposal
):
    source = question.lower()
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
    candidates = []
    for match in occurrences:
        suffix = question[match.end() :].split("\n", 1)[0]
        unit = read_unit(suffix) or unit_reply
        if claimed_unit is not None and (
            not isinstance(claimed_unit, str)
            or re.sub(r"\s+", "", claimed_unit) != unit
        ):
            raise ValueError("copy the exact original unit beside the value")
        op = next(
            (
                o
                for o, pattern in COMPARISONS.items()
                if re.search(r"(?:" + pattern + r")\s*$", source[: match.start()])
            ),
            None,
        )
        tail = re.search(
            r"\bor (more|higher|above|less|lower|below)\b", suffix[:24], re.IGNORECASE
        )
        if not op and tail:
            op = ">=" if tail[1].lower() in ("more", "higher", "above") else "<="
        if op and event.op != op and not proposal:
            raise ValueError(f"comparison should be {op}")
        if not op:
            hints.append("Comparison interpreted from the original wording.")
        candidates.append((match, unit))
    if len(candidates) != 1:
        raise ValueError("identify the specific measurement and its cutoff")
    match, unit = candidates[0]
    used.append(match.start())
    if not unit:
        if event.term in ("8302-2", "29463-7", "8310-5"):
            raise ValueError("missing measurement unit for " + event.term)
        hints.append(f"No unit was given. Using {event.unit}.")
        return
    converted = canonical(event.term, value, unit)
    if unit != event.unit:
        hints.append(
            f"{match[0]} {unit} converts to {format(converted, 'f')} {event.unit}."
        )
    event.value = str(converted)


def check_band(event, question, spans, claims, used, hints):
    """Bind both quoted values, comparison signs and unit to one interval."""
    source = question.lower()
    values = list(quantities(source, spans))
    matches = [
        (a, b)
        for (_, a), (_, b) in itertools.pairwise(values)
        if re.search(r"\bbetween\s+$", source[: a.start()])
        and re.fullmatch(r"\s*(?:[^\s]+\s+)?and\s+", source[a.end() : b.start()])
    ]
    if len(matches) != 1:
        raise ValueError("quote one range")
    lower, upper = matches[0]
    if any(band.start(1) == lower.start() for band in age_bands(source)):
        raise ValueError("age bounds cannot supply a lab range")
    strict = re.search(r"\bstrictly between\s+$", source[: lower.start()])
    if re.search(
        r"\bor (?:above|below|higher|lower|more|less)\b|\b(?:excluding|exclusive|except|outside|not between)\b",
        source,
    ):
        raise ValueError("unsupported range qualification")
    if (event.op, event.upper_op) != ((">", "<") if strict else (">=", "<=")):
        raise ValueError("check both range comparisons")
    units = set()
    for m, raw, claim in zip(
        (lower, upper), (event.value, event.upper_value), claims, strict=True
    ):
        if not m[0][0].isdigit() or Decimal(raw) != Decimal(m[0]):
            raise ValueError("range endpoints disagree")
        unit = read_unit(question[m.end() :].split("\n", 1)[0])
        if claim and unit != claim:
            raise ValueError("range unit disagrees")
        if unit:
            units.add(unit)
        used.append(m.start())
    if len(units) > 1 or (not units and event.term in ("8302-2", "29463-7", "8310-5")):
        raise ValueError("specify one common measurement unit")
    if units:
        unit = units.pop()
        event.value = str(canonical(event.term, Decimal(event.value), unit))
        event.upper_value = str(canonical(event.term, Decimal(event.upper_value), unit))
    endpoints = "excluding" if strict else "including"
    hints.append(
        f"One reading from {event.value} to {event.upper_value} {event.unit}, {endpoints} both endpoints."
    )


def logic(text):
    """Protect clinical names like migraine without aura from logical operators."""
    return MENTION.sub(lambda m: " " * len(m[0]), text)


def check_event(
    event, text, row, question, spans, hints, claimed_unit, used, unit_reply, proposal
):
    """Look for direct contradictions in this filter's own excerpts."""
    source = question.lower()
    mentioned = {NAMES[m[0].lower()] for m in MENTION.finditer(text)}
    if row["term"] not in mentioned:
        if mentioned:
            raise ValueError("quote the words identifying " + row["name"])
        if len(key(row["name"])) < 3 or key(row["name"]) not in key(text):
            raise ValueError("confirm the clinical term for " + row["name"])
    if "weighed" in text and row["term"] == "29463-7":
        hints.append("‘Weighed’ means a recorded body weight.")
    if len(mentioned) > 1:
        # A broad quote must not borrow a number from another named clause.
        relevant = []
        for part in re.split(
            r"\s+(?:and|or)\s+(?!(?:more|less|higher|lower|below|above)\b)", text
        ):
            terms = {NAMES[m[0]] for m in MENTION.finditer(part)}
            if not terms or row["term"] in terms:
                relevant.append(part)
        text = " ".join(relevant)
    nums = list(numbers(text))
    if event.upper_op:
        if "between" not in text:
            raise ValueError("quote the range")
        nums.remove(Decimal(event.value))
        nums.remove(Decimal(event.upper_value))
        check_band(event, question, spans, claimed_unit, used, hints)
    elif event.op:
        original = Decimal(event.value)
        check_limit(
            event,
            text,
            question,
            spans,
            claimed_unit,
            used,
            hints,
            unit_reply,
            proposal,
        )
        nums.remove(original)
    if event.within_days and event.within_days not in window(text):
        raise ValueError("within_days must match the quoted interval")
    if event.min_count > 1:
        if re.search(
            r"\b(?:at most|exactly|only|fewer than|less than)\s+(?:twice|thrice|\d+ times)\b",
            source,
        ):
            raise ValueError("unsupported record count maximum")

        # A comparison such as "BMI over 30 twice" may not lend
        # its "over" to the repetition or its 30 to a record count.
        def repeated(n, m):
            prefix = source[: m.start()]
            if re.search(
                r"(?:at most|less than|fewer than|only|exactly|<=?)\s*$", prefix
            ):
                return False
            strict = bool(re.search(r"(?:more than|over|>)\s*$", prefix))
            return (
                m.start() not in used
                and not INTERVAL.match(source, m.start())
                and n + strict == event.min_count
                and n in nums
            )

        repeat = next((m for n, m in quantities(source, spans) if repeated(n, m)), None)
        if not repeat:
            raise ValueError("check the minimum number of records")
        # The model can quote "two" and an unrelated term separately.
        # Locate the quantified event in the original sentence instead.
        mentions = list(MENTION.finditer(source))
        following = next((m for m in mentions if m.start() >= repeat.end()), None)
        previous = next(
            (m for m in reversed(mentions) if m.end() <= repeat.start()), None
        )
        if following and re.fullmatch(
            r"\s+(?:or more )?(?:(?:prescriptions|tests|readings|cases|episodes|records|diagnoses) (?:of |for )?)?",
            source[repeat.end() : following.start()],
        ):
            owner = following
        else:
            owner = previous
        if owner and NAMES[owner[0]] != row["term"]:
            raise ValueError("check repetition for " + row["name"])
        used.append(repeat.start())
    if event.within_days:
        for m in INTERVAL.finditer(source):
            if any(
                a <= m.start() and m.end() <= b for a, b in spans
            ) and event.within_days in window(m[0]):
                used.append(m.start())
                break
    if event.distinct_days:
        days = re.search(
            r"\b(\d+|[a-z]+) (?:distinct|different|separate) (?:days|dates)\b", text
        )
        if not days:
            raise ValueError("quote the number of separate days")
        minimum = int(days[1]) if days[1].isdigit() else SMALL.get(days[1], 0)
        if re.search(r"(?:more than|over|>)\s*$", text[: days.start()]):
            minimum += 1
        if minimum != event.min_count or re.search(
            r"\b(?:at most|less than|fewer than|exactly|only)\b", source
        ):
            raise ValueError("unsupported day count")
    if event.first and not re.search(r"\b(?:first|earliest)\b", text):
        raise ValueError("quote the first reading")
    if proposal:
        return
    for enabled, cue, name in (
        (event.exclude, NEGATIVE, "exclusion"),
        (event.latest, LATEST, "latest result"),
    ):
        if enabled and not cue.search(logic(text)):
            if not cue.search(logic(source)):
                raise ValueError(f"quote the {name} or remove it")
            hints.append(f"Confirm the {name} applies to this filter.")
    if event.when != "any":
        if (re.search(r"\bprior to\b", text) and event.when != "before") or (
            re.search(r"\bfollowing\b", text) and event.when != "after"
        ):
            raise ValueError("check timing direction")
        if not re.search(
            r"\b(?:after|before|prior|since|following|followed|same|on|subsequent|later|earlier|post|pre|then|preceded|from|within|during)\b",
            text,
        ):
            if not re.search(
                r"\b(?:after|before|same|later|earlier|following|prior|within|since|then)\b",
                source,
            ):
                hints.append("Time relation interpreted from the question.")
            hints.append("Check when this happens relative to the starting event.")
        if re.search(r"\bon or (after|before)\b", text) and not event.when.startswith(
            "on_or_"
        ):
            raise ValueError("use inclusive timing")
        if re.search(r"\b(after|before)\b", text) and event.when not in text.replace(
            " ", "_"
        ):
            raise ValueError("check timing direction and inclusivity")


def bind(source, spans, value, used):
    for n, m in quantities(source, spans):
        if n == value and m.start() not in used:
            used.append(m.start())
            return
    used.append(-1)


@dataclass
class Checked:
    proposal: bool = False
    unit_reply: str | None = None
    used: list[int] = field(default_factory=list)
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
        words = e.pop("words", None)
        try:
            text, spans = quotes(question, words)
        except ValueError:
            # Translated quotes are never displayed. Recover only a unique
            # local synonym of the very same concept for simple events.
            matches = [
                m
                for m in MENTION.finditer(question)
                if NAMES[m[0].lower()] == row["term"]
            ]
            if (
                len(matches) != 1
                or set(e) != {kind}
                or not isinstance(words, list)
                or len(words) != 1
                or not isinstance(words[0], str)
                or not any(
                    NAMES[m[0].lower()] == row["term"]
                    for m in MENTION.finditer(words[0])
                )
                or (
                    key(matches[0][0]) == key(row["name"])
                    and not re.search(
                        r"\b(?:wie|combien|cu[aá]nt[oa]s|quant[oa]s|kitn[ei])\b",
                        question,
                        re.IGNORECASE,
                    )
                )
            ):
                raise
            text, spans = quotes(question, matches[0][0])
        # Some answers quote just a shared verb. Resolve its unique named
        # object without allowing the verb to supply numbers or scope.
        if set(e) == {kind} and re.fullmatch(
            r"(?:received|got|took|prescribed|diagnosed|taking)", text
        ):
            matches = [
                m
                for m in MENTION.finditer(question)
                if NAMES[m[0].lower()] == row["term"]
            ]
            if len(matches) == 1:
                text, spans = quotes(question, matches[0][0])
        e[kind] = row["term"]
        claimed_unit = e.pop("source_unit", None)
        if "upper_op" in e:
            claimed_unit = (claimed_unit, e.pop("upper_unit", None))
        if "interval" in e:
            interval = e.pop("interval")
            if (
                not isinstance(interval, dict)
                or not isinstance(interval.get("scale"), str)
                or interval["scale"] not in DAYS
                or type(interval.get("amount")) is not int
            ):
                raise ValueError("invalid interval")
            e["within_days"] = interval["amount"] * DAYS[interval["scale"]]
        if (
            e.get("when") == "same"
            and e.get("within_days") == 1
            and "same day" in question.lower()
        ):
            # A maximum of one day is redundant on an exact date match.
            del e["within_days"]
        if e.get("min_count", 1) > 1 and e["min_count"] not in numbers(text):
            # Recover an adjacent repetition qualifier omitted from the quote.
            for value, m in quantities(question.lower()):
                if value != e["min_count"]:
                    continue
                preceding = any(
                    m.end() < a
                    and re.fullmatch(
                        r"\s+(?:or more )?(?:(?:record[s]?|diagnos(?:is|es)|cases?|prescriptions?|tests?|readings?|episodes?) (?:of |for |de |d')?)?",
                        question[m.end() : a],
                        re.IGNORECASE,
                    )
                    and (
                        matched := MENTION.match(
                            question,
                            a + 2 if question[a : a + 2].lower() == "d'" else a,
                        )
                    )
                    and NAMES[matched[0].lower()] == row["term"]
                    for a, _ in spans
                )
                following = (
                    m[0] in ("twice", "thrice")
                    or re.match(
                        r"\s+(times|readings|tests|prescriptions|occasions)\b",
                        question[m.end() :],
                        re.IGNORECASE,
                    )
                ) and any(
                    0 <= m.start() - b < 20
                    and re.fullmatch(
                        r"\s*(?:(?:prescribed|recorded|diagnosed|measured|taken|given)\s+)?(?:at least\s+)?",
                        question[b : m.start()],
                        re.IGNORECASE,
                    )
                    for _, b in spans
                )
                if preceding or following:
                    spans.append([m.start(), m.end()])
                    text += " " + m[0]
                    break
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
        used = []
        check_event(
            event,
            text,
            row,
            question,
            spans,
            hints,
            claimed_unit,
            used,
            self.unit_reply,
            self.proposal,
        )
        self.used.extend(used)
        if (
            kind in ("drug", "product")
            and path != "anchor"
            and event.when == "any"
            and not event.exclude
            and event.min_count == 1
        ):
            hints.append(
                "Any recorded prescription counts, regardless of date or current use."
            )
        if event.latest or event.first:
            day = "latest" if event.latest else "first"
            hints.append(f"All usable readings on the {day} usable day must match.")
        if event.min_count > 1 and not event.distinct_days:
            hints.append("Records on the same day can count separately.")
        if row["term"] == "44054006" and not re.search(r"\btype (?:2|ii)\b", text):
            hints.append("Diabetes here means the recorded type 2 diagnosis.")
        self.hints.extend(f"{row['name']} — {hint}" for hint in hints)
        if self.unit_reply and event.op:
            spans.append([len(question) - len(self.unit_reply), len(question)])
        self.sources[path] = spans
        self.labels.append(row)
        return event.model_dump(mode="json", exclude_unset=True)


def check_draft(question, raw, unit_reply=None, *, proposal=False):
    # A proposal is never ready. All factual checks still apply, including
    # independent number binding, catalog coverage and exact unit conversion.
    result = Checked(unit_reply=unit_reply, proposal=proposal)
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
    for k in ("sex", "min_age", "max_age"):
        if k not in raw:
            continue
        try:
            try:
                words, spans = quotes(
                    question, raw.get("sex_words" if k == "sex" else "age_words")
                )
            except ValueError:
                if k != "sex" or sex(text) != raw[k]:
                    raise
                words, spans = quotes(
                    question,
                    next(
                        w
                        for w in re.findall(r"\w+", question)
                        if sex(w.lower()) == raw[k]
                    ),
                )
            if k == "sex":
                if (
                    raw[k] not in ("M", "F")
                    or not sex(text)
                    or not sex(words)
                    or (not proposal and (sex(words) != raw[k] or sex(text) != raw[k]))
                ):
                    raise ValueError("sex must match the quoted words")
            else:
                if "anchor" not in p:
                    raise ValueError("age needs a dated anchor")
                try:
                    number = age_number(k, raw[k], words, text, spans)
                except ValueError:
                    if not proposal or raw[k] not in numbers(words):
                        raise
                    number = raw[k]
                if k == "max_age" and raw[k] < p.get("min_age", 0):
                    raise ValueError("maximum age below minimum")
                if number is not None:
                    bind(text, spans, number, result.used)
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
        try:
            result.plan = Plan.parse(p).model_dump(mode="json", exclude_unset=True)
        except ValidationError:
            result.plan = {}
            errors.append("unsupported filter combination")
            return result
    else:
        errors.append("provide at least one supported filter")
    events = (
        ([p["anchor"]] if "anchor" in p else []) + p.get("all", []) + p.get("any", [])
    )
    for issue in omissions(text, p, events, result.labels, result.hints):
        if proposal and issue.startswith(
            (
                "check timing",
                "check anchor",
                "check starting",
                "check exclusion",
                "check exclude",
                "check latest",
                "check which filters",
                "check alternatives",
                "check lab limit",
                "missing exclusion",
                "missing latest",
                "alternatives need support",
            )
        ):
            continue
        if proposal and "sex" in p and issue == "missing or incorrect sex filter":
            continue
        errors.append(issue)
    check_numbers(text, p, result)
    if p.keys() & {"max_age", "min_age"} and "anchor" in p:
        result.hints.append(
            "Age means completed years on the first recorded date of the starting event."
        )
    result.hints = list(dict.fromkeys(result.hints))
    return result


DURATION = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten) (?:days?|weeks?|months?|years?)"
EQUIVALENT_WINDOW = re.compile(
    rf"\b({DURATION})\b\s*(?:,?\s*(?:so|that is|i\.e\.|equivalent to|=)\s+|\(\s*)({DURATION})\b",
    re.IGNORECASE,
)


def check_numbers(text, p, result):
    # Each independent claim spends one occurrence, never a matching number
    # from a different clause. Only the original values are checked here.
    if re.search(r"\badults?\b", text) and "min_age" not in p:
        result.errors.append("missing adult age bound")
    used = set(result.used)
    if -1 in used or len(used) != len(result.used):
        result.errors.append("use a separate quoted number for each limit")
        result.plan = {}
        result.labels = []
        result.sources = {}
        result.hints = []
        return
    # A second notation can restate a window only when the first was
    # already bound, the two are adjacent and the durations are identical.
    for alias in EQUIVALENT_WINDOW.finditer(text):
        if alias.start(1) in used or alias.start(2) in used:
            first, second = list(window(alias[1])), list(window(alias[2]))
            if (
                first
                and first == second
                and any(
                    e.get("within_days") == first[0]
                    for group in ("all", "any")
                    for e in p.get(group, [])
                )
            ):
                used.update((alias.start(1), alias.start(2)))
    for n, m in quantities(text):
        if m.start() not in used:
            if n == 1 and (
                re.search(r"\b(?:quick|this|that) $", text[: m.start()])
                or (
                    any(e.get("upper_op") for e in p.get("all", []))
                    and MENTION.match(text, m.end() + 1)
                )
                or (
                    re.search(r"\bat least $", text[: m.start()])
                    and MENTION.match(text, m.end() + 1)
                )
            ):
                continue
            if n == 1 and re.match(
                r"\s+(?:of|or|time|record|test|result|reading|prescription|measurement|dose|[a-z0-9]+\s+(?:test|above|below))\b",
                text[m.end() :],
            ):
                continue
            result.errors.append(f"missing number {n}")


def omissions(text, p, events, labels, hints):
    """Account for explicit facts even if the model left them out of its excerpts."""
    terms = {row["term"] for row in labels}
    matches = list(MENTION.finditer(text))
    # A quoted substring is not a separate criterion. For example, a model
    # could copy "epinephrine" out of "epinephrine auto injector" and
    # invent a second requirement or an exclusion. Check the whole source,
    # including proposals, rather than trusting the width of its quotes.
    if matches and terms - {NAMES[m[0]] for m in matches}:
        yield "quote the words identifying each separate clinical term"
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
    # A single-valued sex field cannot encode a request for two recorded
    # categories. Dropping the field would also count unknown categories.
    if {sex(word) for word in re.findall(r"\w+", logic(text))} >= {"M", "F"}:
        yield "multiple sex categories cannot be represented"
    if sex(text) != p.get("sex"):
        yield "missing or incorrect sex filter"
    if len(p.get("any", [])) > 1 and not re.search(
        r"\b(?:or|either|one of|alternativ\w*|o|ou|oder|ya)\b| / ", text
    ):
        yield "alternatives need support in the question"
    # Resolve a local cue to a particular source concept. A negation on
    # another filter is not evidence for this concept.
    for cue, flag in ((NEGATIVE, "exclude"), (LATEST, "latest")):
        masked = logic(text)
        for signal in cue.finditer(masked):
            following = next((m for m in matches if m.start() >= signal.end()), None)
            if (
                following is not None
                and "\n" not in text[signal.end() : following.start()]
            ):
                term = NAMES[following[0]]
                if not any(
                    e.get(flag) and row["term"] == term
                    for e, row in zip(events, labels)
                ):
                    yield (
                        "missing exclusion for "
                        if flag == "exclude"
                        else "missing latest result for "
                    ) + following[0]
            elif not any(e.get(flag) for e in events):
                yield "missing " + flag
    yield from relationships(text, p, events, labels, matches)
    for left, right in itertools.pairwise(matches):
        connector = text[left.end() : right.start()].strip()
        if re.fullmatch(r"nor(?: an?)?", connector) and not all(
            any(
                ev.get("exclude") and row["term"] == NAMES[m[0]]
                for ev, row in zip(events, labels)
            )
            for m in (left, right)
        ):
            yield "check exclusion for neither alternative"
        if connector == "or" and not all(
            any(
                ev.get("exclude") and row["term"] == NAMES[m[0]]
                for ev, row in zip(events, labels)
            )
            for m in (left, right)
        ):
            alternatives = {
                next(e[k] for k in KINDS if k in e) for e in p.get("any", [])
            }
            if not {NAMES[left[0]], NAMES[right[0]]} <= alternatives:
                yield "check which filters are alternatives"
        if connector in ("following", "prior to", "after", "before") and not (
            "anchor" in p
            and labels[0]["term"] == NAMES[left[0]]
            and re.search(r"\bfirst\b", text[: left.start()])
        ):
            direction = "after" if connector in ("following", "after") else "before"
            if not any(
                e.get("when") == direction and row["term"] == NAMES[left[0]]
                for e, row in zip(events, labels)
            ):
                yield "check timing direction for " + left[0]
    if re.search(r"\b(?:before|after|same day|prior to|following)\b", text) and not any(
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
        and not re.search(
            r"\b(?:never|without|no)\b.*\bor\b|(?:at|equal to) or (?:above|below)", text
        )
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
        and not re.search(r"\bfirst\b", text[: matches[0].start()])
    ):
        yield "check anchor and event order"


# Do not use the "or" in a comparison as evidence for a choice.
ALTERNATIVE = re.compile(
    r"\bor\b(?! (?:above|below|more|less|over|under|older|younger|higher|lower|greater|"
    r"fewer|later|earlier|equal|after|before)\b)"
)
ORDER = re.compile(
    r"\b(?:on or after|on or before|after|before|prior to|following|then|followed by)\b"
)


def check_connections(text, plan, pairs, matches, links):
    """Verify joint scope against the full question, independently of excerpts."""
    terms = [NAMES[m[0]] for m in matches]
    alternatives = plan.get("any", [])
    members = {next(e[k] for k in KINDS if k in e) for e in alternatives}
    if (
        alternatives
        and re.search(r"\bor\b", text)
        and not ALTERNATIVE.search(logic(text))
    ):
        yield "check alternatives against comparisons"
    # Permit intervening articles and verbs, but never admit another
    # criterion into the alternative group just because an OR exists.
    either = [i for i, link in enumerate(links) if ALTERNATIVE.search(link)]
    if either:
        expected = {term for i in either for term in terms[i : i + 2]}
        if not expected <= members and not all(
            e.get("exclude") for e, row in pairs if row["term"] in expected
        ):
            yield "check alternatives on both sides of or"
        if members - expected or any(
            e.get("exclude") or e.get("min_count", 1) > 1 for e in alternatives
        ):
            yield "check alternatives and required groups separately"
        if any(link == "and" for link in links):
            yield "check alternatives mixed with and"
    if not pairs or len(matches) < 2:
        return
    # In "X after a diagnosis of Y", Y is the starting event, even
    # when the model quotes the entire sentence for both events.
    relations = [
        (i, m[0]) for i, link in enumerate(links) for m in ORDER.finditer(link)
    ]
    starting = pairs[0][1]["term"] if "anchor" in plan else None
    timed = {row["term"] for e, row in pairs if e.get("when", "any") != "any"}
    prefix = text[: matches[0].start()]
    if either and timed:
        yield "check timing across alternatives"
    if not relations:
        # A leading time clause names its reference first, unlike an
        # infix relationship. Never accept the opposite anchor.
        if timed and ORDER.search(prefix) and starting != terms[0]:
            yield "check timing of introductory clause"
        return
    if len(relations) > 1:
        yield "check timing across multiple starting events"
        return
    i, cue = relations[0]
    left, right = terms[i : i + 2]
    link = links[i]
    if re.search(r"\bbefore (?:turning |they turned |age |the age of )?\d", link):
        return
    if left == right:
        return
    prefix = text[matches[i - 1].end() if i else 0 : matches[i].start()]
    first = re.search(r"\b(?:first|earliest)\b", prefix) and not any(
        e.get("first") and row["term"] == left for e, row in pairs
    )
    if first or cue in ("then", "followed by"):
        left, right = right, left
    if starting != right or timed != {left}:
        yield "check timing and starting event"
    if i + 1 < len(links) and re.match(
        r"^(?:(?:diagnosis|prescription) )?[, ]*(?:and|or)\b", links[i + 1]
    ):
        yield "check timing of the additional event"


def relationships(text, plan, events, labels, matches):
    """Check scope on the whole source independently of provider-selected excerpts."""
    masked = logic(text)
    pairs = list(zip(events, labels))
    # A quotation can contain the right words attached to the wrong event.
    # Check nearby, unambiguous operators independently of the model's spans.
    links = [text[a.end() : b.start()].strip() for a, b in itertools.pairwise(matches)]
    if (
        len(matches) == 2
        and re.search(r"\b(?:then|followed by|(?<!or )later)\b", links[0])
        and not (
            plan.get("anchor")
            and labels[0]["term"] == NAMES[matches[0][0]]
            and any(ev.get("when") == "after" for ev in events)
        )
    ):
        yield "check timing direction and starting event"
    yield from check_connections(text, plan, pairs, matches, links)
    if re.search(r"\b(?:then|followed by|since)\b", masked) and not any(
        ev.get("when") for ev in events
    ):
        yield "missing relative timing"
    if any(ev.get("when") for ev in events) and not re.search(
        r"\b(?:after|before|since|same|when|at|on|later|earlier|prior|following|followed|then|within|during|post)\b",
        masked,
    ):
        yield "unsupported timing"
    for m in matches:
        term = NAMES[m[0]]
        after = text[m.end() :]
        if re.match(
            r"\s+(?:(?:diagnosed|diagnosis) )?(?:at age )?(?:under|over) \d+\b", after
        ) and (
            ("diagnosis", term) in BY_ID
            and plan.keys() & {"min_age", "max_age"}
            and labels
            and term != labels[0]["term"]
        ):
            yield "check age at starting event"
    # A cue may cover a list, but never an unrelated earlier requirement.
    for cue, flag in ((NEGATIVE, "exclude"), (LATEST, "latest")):
        supported = set()
        for signal in cue.finditer(masked):
            previous = None
            for m in matches:
                if m.start() < signal.end():
                    continue
                if previous and not re.fullmatch(
                    r"\s*(?:,|and|or|nor|y|et|e|und|aur)\s*(?:(?:a|an|the|either)\s+)?",
                    text[previous.end() : m.start()],
                ):
                    break
                supported.add(NAMES[m[0]])
                previous = m
        for event, row in pairs:
            if event.get(flag) and row["term"] not in supported and supported:
                yield f"check {flag} scope for " + row["name"]
    if re.search(
        r"\b(?:never|without|neither|no)\b[^,.?]*\b(?:or|nor)\b", masked
    ) and any(ev.get("exclude") for ev in plan.get("any", [])):
        yield "check exclusion across alternatives"
    if re.search(r"\bthe day (after|before)\b", text) and not any(
        ev.get("within_days") == 1 for ev in events
    ):
        yield "check timing for the adjacent day"
    if "anchor" in plan:
        first = re.search(r"\b(?:first|starting|started)\b", masked)
        if first:
            named = next((m for m in matches if m.start() >= first.end()), None)
            if (
                named
                and NAMES[named[0]] != labels[0]["term"]
                and not any(
                    e.get("first") and e.get("lab") == NAMES[named[0]] for e in events
                )
                and not re.search(
                    r"[,?]|\b(?:and|or|who|had|with|when|at|before|after)\b",
                    masked[first.end() : named.start()],
                )
            ):
                yield "check starting event against first use"
        # Age phrases are not event order. For a single relationship an
        # explicit direction must agree, even if omitted from the quotation.
        rel = [ev for ev in events if ev.get("when")]
        order = re.sub(
            r"\bbefore (?:they turned|turning|(?:the )?age(?: of)?) \d+", "", masked
        )
        cues = re.findall(
            r"\b(?:on or after|on or before|after|before|prior to|following|later|same day|earlier)\b",
            order,
        )
        if len(cues) == 1 and len(rel) == 1:
            direction = {
                "prior to": "before",
                "following": "after",
                "later": "after",
                "earlier": "before",
                "same day": "same",
            }.get(cues[0], cues[0].replace(" ", "_"))
            if (
                first
                and len(matches) == 2
                and not rel[0].get("first")
                and first.start() < matches[0].start()
                and re.search(
                    r"\b(?:before|after)\b", text[matches[0].end() : matches[1].start()]
                )
                and direction in ("before", "after")
            ):
                direction = "after" if direction == "before" else "before"
            if rel[0]["when"] != direction:
                yield "check timing direction and inclusivity"
    # A quoted number must belong to the named measurement in its clause.
    for value, m in quantities(text):
        prefix = text[: m.start()]
        if not any(
            re.search(r"(?:" + pattern + r")\s*$", prefix)
            for pattern in COMPARISONS.values()
        ):
            continue
        nearest = next((x for x in reversed(matches) if x.end() <= m.start()), None)
        if not nearest:
            continue
        between = text[nearest.end() : m.start()]
        if re.search(
            r"[,;?]|\b(?:age|aged|years|within|and|or|who|first|times|prescriptions)\b",
            between,
        ):
            continue
        term = NAMES[nearest[0]]
        labs = [ev for ev, row in pairs if row["term"] == term and ev.get("op")]
        if (
            any(ev.get("lab") == term for ev in events)
            and not labs
            and not re.match(
                r"\s*(?:times|tests|readings|results|records|measurements|days|weeks|months|years|distinct|separate|different)\b",
                text[m.end() :],
            )
            and m[0] not in ("twice", "thrice", "once")
        ):
            yield "missing lab limit for " + nearest[0]
        if len(labs) == 1 and len([ev for ev in events if ev.get("op")]) > 1:
            try:
                unit = read_unit(text[m.end() :])
                expected = canonical(term, value, unit) if unit else value
            except ValueError:
                continue
            if Decimal(labs[0]["value"]) != expected:
                yield "check lab limit for " + nearest[0]
