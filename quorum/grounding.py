"""Compare what was asked with what the plan says, independently of the model."""

import itertools
import re
from collections import Counter
from decimal import Decimal

from .catalog import BRANDS, entries

# These are selector meanings, never a gate on the words allowed in a question.
TERMS = {}
for item in entries():
    if item["kind"] != "product":
        label = item["name"].lower().split(" [")[0]
        TERMS.setdefault(label, item["term"])
TERMS.update({brand.lower(): code for code, brand in BRANDS.items()})
TERMS.update(
    {
        "diabetes": "44054006",
        "diabetics": "44054006",
        "diabetic": "44054006",
        "type ii diabetes": "44054006",
        "type 2 diabetics": "44054006",
        "type 2 diabetic": "44054006",
        "asthmatics": "195967001",
        "asthmatic": "195967001",
        "hypertensive": "59621000",
        "high blood pressure": "59621000",
        "heart attack": "22298006",
        "heart attacks": "22298006",
        "smokes": "449868002",
        "smoke": "449868002",
        "smokers": "449868002",
        "smoker": "449868002",
        "smoking status": "72166-2",
        "daily smoking": "449868002",
        "hba1c": "4548-4",
        "a1c": "4548-4",
        "hemoglobin a1c": "4548-4",
        "glycated hemoglobin": "4548-4",
        "hemoglobin": "718-7",
        "haemoglobin": "718-7",
        "hgb": "718-7",
        "bmi": "39156-5",
        "ldl": "18262-6",
        "hdl": "2085-9",
        "egfr": "33914-3",
        "weight": "29463-7",
        "height": "8302-2",
        "cholesterol": "2093-3",
        "systolic": "8480-6",
        "diastolic": "8462-4",
        "systolic bp": "8480-6",
        "diastolic bp": "8462-4",
        "blood glucose": "2339-0",
        "blood sugar": "2339-0",
        "glucose": "2339-0",
        "creatinine": "38483-4",
        "total protein": "2885-2",
    }
)
SELECTOR = re.compile(
    r"\b(?:" + "|".join(map(re.escape, sorted(TERMS, key=len, reverse=True))) + r")\b"
)
OPS = {
    "at least": ">=",
    "at or over": ">=",
    "greater than or equal to": ">=",
    "less than or equal to": "<=",
    "more than or equal to": ">=",
    "at or under": "<=",
    "up to": "<=",
    "younger than": "<",
    "no less than": ">=",
    "at or above": ">=",
    "at most": "<=",
    "at or below": "<=",
    "no more than": "<=",
    "over": ">",
    "older than": ">",
    "more than": ">",
    "above": ">",
    "exceeded": ">",
    "exceeds": ">",
    "higher than": ">",
    "lower than": "<",
    "greater than": ">",
    "under": "<",
    "below": "<",
    "less than": "<",
    "exactly": "=",
    "equal to": "=",
    ">=": ">=",
    "<=": "<=",
    "<": "<",
    ">": ">",
    "=": "=",
}
NUMBER = re.compile(
    r"(?<![a-z])(?:(?P<op>"
    + "|".join(map(re.escape, OPS))
    + r")\s*)?(?:the )?(?:age(?: of)?\s+)?(?P<n>\d+(?:\.\d+)?)\s*(?P<suffix>\+|(?:years? )?or (?:more|less|older|younger|higher|lower|above|below|over|under))?"
)
DIRECTIONS = {
    "on_or_after": r"on or after|same day or later",
    "on_or_before": r"on or before|same day or earlier",
    "same": r"(?:on )?the same day|same day",
    "before": r"before|prior to|earlier than|preceding",
    "after": r"after(?:wards)?|following|later (?:day|than)|subsequent to|days later",
}


def age_bounds(op, n):
    if op in (">", ">="):
        return {"min_age": n + (op == ">")}
    if op in ("<", "<="):
        return {"max_age": n - (op == "<")}
    return {"min_age": n, "max_age": n}


def numbers(text, mentions):
    """Consume each number once. Positions let us bind a value to its own lab."""
    ages = {}
    limits = []
    counts = []
    windows = []
    if re.search(r"\badults?\b", text):
        ages["min_age"] = 18
    for m in re.finditer(
        r"\b(?:aged? |ages |between |from )?(\d{1,3})\s*(?:-|to|through|and)\s*(\d{1,3})\b",
        text,
    ):
        if "and" in m[0] and "between" not in m[0]:
            continue
        ages.update(min_age=int(m[1]), max_age=int(m[2]))
        text = text[: m.start()] + " " * len(m[0]) + text[m.end() :]
    for m in NUMBER.finditer(text):
        n = Decimal(m["n"])
        op = OPS.get(m["op"])
        if m["suffix"]:
            op = (
                "<="
                if re.search("less|younger|lower|below|under", m["suffix"])
                else ">="
            )
        before = text[: m.start()].rstrip()
        after = text[m.end() :].lstrip()
        nearby = [t for pos, t in mentions if pos < m.start()]
        previous = nearby[-1] if nearby else None
        following = next((t for pos, t in mentions if pos >= m.end()), None)
        if re.match(r"(?:calendar )?(days?|weeks?)\b", after):
            if op or not re.search(r"within(?: the (?:first|next|last))?$", before):
                raise ValueError(
                    "Clarify an inclusive within-days window. Exact offsets are unsupported."
                )
            windows.append(n * (7 if after.startswith("week") else 1))
        elif re.match(
            r"(?:times?|visits?|readings?|tests?|prescriptions?|results?|records?|measurements?|doses?)\b",
            after,
        ) or (
            op in (None, ">=", ">")
            and re.match(
                r"@\s*(?:tests?|readings?|prescriptions?|results?|measurements?|values?)\b",
                after,
            )
        ):
            if op not in (None, ">=", ">"):
                raise ValueError("Only a minimum record count is supported.")
            if n + (op == ">") > 1:
                term = (
                    following
                    if after.startswith("@") or re.match(r"\w+ (?:of|for) @", after)
                    else previous
                )
                counts.append((term or following, n + (op == ">")))
        elif (
            (
                re.search(
                    r"\b(?:age|aged|ages|turned|turning|younger|older|under|over)\b",
                    m[0] + " " + (m["suffix"] or ""),
                )
                and (
                    previous not in LABS
                    or re.search(r"age|older|younger", m[0])
                    or before.endswith(
                        ("and", "who", "patients", "people", "men", "women")
                    )
                )
            )
            or (
                re.search(
                    r"\b(?:aged?|ages|patients|people|women|men|adults|children|was|were)$",
                    before,
                )
                and not after.startswith("%")
            )
            or re.match(
                r"(?:years? old|years? of age|at (?:first|the first)|when|years? when|men|women|patients|adults)\b",
                after,
            )
        ):
            for field, value in age_bounds(op, n).items():
                if field in ages and ages[field] != value:
                    if field == "min_age" and ages[field] == 18 and value > 18:
                        ages[field] = value
                    else:
                        raise ValueError(
                            "Conflicting age boundaries. Ask which ages to use."
                        )
                ages[field] = value
        elif op or after.startswith("%"):
            lab = next(
                (t for pos, t in reversed(mentions) if pos < m.start() and t in LABS),
                None,
            )
            unit = re.match(
                r"(%|percent|mg/dl|g/dl|mmol/l|mmhg|kg/m2|kg|ug/l|ng/ml)", after
            )
            if unit and lab:
                stated = {"percent": "%", "mmhg": "mm[hg]"}.get(unit[0], unit[0])
                if stated != (LABS[lab] or "").lower():
                    raise ValueError(f"Ask for a value in the reviewed unit for {lab}")
            if op is None:
                raise ValueError("Ask whether the cutoff is strict or inclusive.")
            limits.append((lab, op, n))
        else:
            raise ValueError("An explicit number has no clear role. Ask what it means.")
    return ages, limits, counts, windows


LABS = {i["term"]: i.get("unit") for i in entries() if i["kind"] == "lab"}


def validate(question, plan):
    text = (
        question.lower()
        .replace("type-2", "type 2")
        .replace("type 2 diabetes mellitus", "type 2 diabetes")
    )
    text = re.sub(
        r"(\d+(?:\.\d+)?)% (or (?:higher|lower|above|below))", r"\1 \2 %", text
    )
    text = re.sub(r"(\d+)-(days?|weeks?|years?)\b", r"\1 \2", text)
    text = re.sub(r"\b(?:twice|two times)\b", "2 times", text)
    text = re.sub(r"\bthrice\b", "3 times", text)
    for i, word in enumerate(
        ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"),
        1,
    ):
        text = re.sub(r"\b" + word + r"\b", str(i), text)
    text = re.sub(
        r"\b(?:at least )?1 (?=(?:@|[a-z]+ (?:above|below|over|under)))", "", text
    )
    mentions = []

    def mark(m):
        mentions.append((m.start(), TERMS[m[0]]))
        return "@" + " " * (len(m[0]) - 1)

    text = SELECTOR.sub(mark, text)
    text = re.sub(
        r"\b(?:at least )?1 (?=@)|\btype 2\b", lambda m: " " * len(m[0]), text
    )
    events = plan.all + plan.any + ([plan.anchor] if plan.anchor else [])
    supplied = {term for _, term in mentions}
    proposed = {e.term for e in events}
    errors = []
    if "449868002" in proposed and not re.search(
        r"\b(daily|every day)\b", question.lower()
    ):
        errors.append(
            "Ask whether daily tobacco use is intended. Smoking status alone cannot establish smoking."
        )
    # A second, unrecognized condition must not disappear behind a valid one.
    for clause in re.split(r"\b(?:and|or|but|with|without)\b", text):
        if "@" in clause or re.search(r"\d", clause):
            continue
        if re.search(
            r"\b(?:disease|syndrome|disorder|allergy|allergies|infection|pain|cancer|arthritis|copd|anxiety|depression|migraines?)\b",
            clause,
        ):
            errors.append(
                "Unresolved clinical condition. Ask for its exact supported name."
            )
    if supplied - proposed:
        errors.append(
            "Missing requested selectors " + ", ".join(sorted(supplied - proposed))
        )
    if proposed - supplied:
        errors.append(
            "Selectors without support in the question must be removed or clarified"
        )
    if len(proposed) != len(events) and len(mentions) < len(events):
        errors.append("Repeated selector without separate criteria")
    female = bool(re.search(r"\b(woman|women|female|females|girls?)\b", text))
    male = bool(re.search(r"\b(man|men|male|males|boys?)\b", text))
    sex = ("F" if female else "M") if female != male else None
    if female and male:
        errors.append(
            "Multiple requested sex groups cannot be represented by one sex filter"
        )
    if plan.sex != sex:
        errors.append(f"sex must be {sex or 'omitted'}")
    ages, limits, counts, windows = numbers(text, mentions)
    for key in ("min_age", "max_age"):
        if getattr(plan, key) != ages.get(key):
            errors.append(
                f"{key} must be {ages.get(key, 'omitted')}. Age needs a dated anchor"
            )

    def compare(name, expected, actual):
        if Counter(expected) != Counter(actual):
            errors.append(f"{name} must match {expected or 'no such filter'}")

    compare(
        "min_count", counts, [(e.term, e.min_count) for e in events if e.min_count > 1]
    )
    compare("within_days", windows, [e.within_days for e in events if e.within_days])
    tests = [(e.term, e.op, Decimal(e.value)) for e in events if e.op]
    for lab, op, n in limits:
        matches = [
            test
            for test in tests
            if test[2] == n
            and (not lab or lab == test[0])
            and (not op or op == test[1])
        ]
        if matches:
            tests.remove(matches[0])
        else:
            errors.append(f"Missing lab comparison {lab or ''} {op or ''} {n}")
    if tests:
        errors.append("Remove invented lab limits or correct their operators")
    if re.search(r"\b(?:high|low|poor|good|elevated|abnormal)\b", text) and not limits:
        errors.append("Ask for the missing lab limit")
    if re.search(r"\b(?:older|younger|elderly|seniors?)\b", text) and not ages:
        errors.append("Ask for the missing age")
    for attr, pattern in (
        (
            "exclude",
            r"\b(?:no(?! more| less)|never|without|excluding|not|neither|didn't|haven't)\b",
        ),
        ("latest", r"\b(?:latest|most recent|last|newest)\b"),
    ):
        expected = []
        for match in re.finditer(pattern, text):
            term = next((t for pos, t in mentions if pos > match.start()), None)
            if not term and mentions:
                term = mentions[-1][1]
            if term:
                expected.append(term)
        compare(attr, expected, [e.term for e in events if getattr(e, attr)])
    direction = None
    for key, pattern in DIRECTIONS.items():
        match = re.search(r"\b(?:" + pattern + r")\b", text)
        if not match:
            continue
        direction = key
        before = [t for pos, t in mentions if pos < match.start()]
        after = [t for pos, t in mentions if pos > match.end()]
        if after:
            anchor = after[0]
            target = before[-1] if before else after[-1]
        elif before:
            anchor, target = before[0], before[-1]
        else:
            errors.append("Ask which two events the timing connects")
            break
        if not plan.anchor or plan.anchor.term != anchor:
            errors.append(f"Timing needs anchor {anchor}")
        compare(
            "relative timing",
            [(target, key)],
            [(e.term, e.when) for e in events if e.when != "any"],
        )
        break
    if not direction and any(e.when != "any" for e in events):
        errors.append("Remove unrequested relative timing")
    if ages and plan.anchor:
        origin = re.search(
            r"\b(?:first|starting|started|when they (?:took|received))\b[^@]*@", text
        )
        if origin:
            term = next((t for pos, t in mentions if pos == origin.end() - 1), None)
            if term and term != plan.anchor.term:
                errors.append(f"Age must use the first {term} as anchor")
    if not direction and not ages and plan.anchor and not re.search(r"\bfirst\b", text):
        errors.append("Remove the unrequested date anchor")
    alternatives = set()
    for (a, left), (b, right) in itertools.pairwise(mentions):
        if re.search(
            r"\bor\b(?! after| before| later| earlier| older| younger| higher| lower| over| under| above| below| more| less| equal)",
            text[a:b],
        ):
            alternatives.update((left, right))
    if alternatives != {e.term for e in plan.any} or len(plan.any) == 1:
        errors.append(
            "Use any only for requested alternatives and all for requirements"
        )
    return errors
