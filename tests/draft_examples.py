"""Simulated completions for the existing evaluation. No model or answer key in the product."""

from copy import deepcopy

from quorum.evidence import BY_ID, KINDS

# In anchor, required, alternative order. Age and sex are separate excerpts.
EXCERPTS = [
    ["asthma"],
    ["received albuterol"],
    ["smoking status on file"],
    ["smoke tobacco daily"],
    ["anemia"],
    ["hypertension", "asthma"],
    ["insulin", "lisinopril"],
    ["asthmatics", "never received albuterol"],
    ["hemoglobin below 11 g/dL"],
    ["hemoglobin A1c at least 7.2%"],
    ["latest BMI exceeded 28"],
    ["LDL above 130 mg/dL"],
    ["at least three hemoglobin tests"],
    ["insulin prescribed twice or more"],
    ["first insulin prescription"],
    ["first diagnosis of hypertension"],
    ["first took metformin"],
    ["first metformin use", "anemia"],
    ["first insulin prescription", "asthma before their first insulin prescription"],
    ["first metformin", "BMI test on the same day as first metformin"],
    ["starting insulin", "hemoglobin below 12 within 14 days after starting insulin"],
    ["starting metformin", "insulin on or after starting metformin"],
    [
        "first metformin use",
        "at least two HbA1c readings above 7% within 60 days after starting metformin",
    ],
    ["hemoglobin below 12", "HbA1c above 6.8%"],
    [["dangerously low hemoglobin", "Below 9 g/dL"]],
    ["daily tobacco smoking"],
    ["first lisinopril use"],
]


def plain(plan, excerpts, age=None, sex=None):
    raw = deepcopy(plan)
    events = (
        ([raw["anchor"]] if "anchor" in raw else [])
        + raw.get("all", [])
        + raw.get("any", [])
    )
    for e, words in zip(events, excerpts, strict=True):
        k = next(iter(KINDS & e.keys()))
        e[k] = BY_ID[k, e[k]]["name"]
        e.pop("unit", None)
        e["words"] = words
    if "sex" in raw:
        raw["sex_words"] = sex
    if "min_age" in raw or "max_age" in raw:
        raw["age_words"] = age
    return raw


def example(case):
    from scripts.planner_eval import CASES

    i = CASES.index(case)
    age = {
        14: "under 40",
        15: "aged 45 to 60",
        16: "older than 65",
        17: "adults",
        22: "under 40",
        26: "Age 70 or older",
    }.get(i)
    return plain(
        case.expected,
        EXCERPTS[i],
        age,
        "women" if case.expected.get("sex") == "F" else "men",
    )


def intent(plan):
    """Express a compact fixture in the provider's source-intent schema."""

    def words(value):
        return [value] if isinstance(value, str) else value or []

    events = []
    for group in ("anchor", "all", "any"):
        clauses = plan.get(group, [])
        for e in [clauses] if isinstance(clauses, dict) else clauses:
            kind = next(iter(KINDS & e.keys()))
            events.append(
                {
                    "group": group,
                    "kind": kind,
                    "name": e[kind],
                    "words": words(e.get("words")),
                    "comparison": {
                        "op": e["op"],
                        "number": str(e["value"]),
                        "unit": e.get("source_unit"),
                    }
                    if e.get("op")
                    else None,
                    "minimum_records": e.get("min_count"),
                    "first": e.get("first", False),
                    "distinct_days": e.get("distinct_days", False),
                    "upper": {
                        "op": e["upper_op"],
                        "number": str(e["upper_value"]),
                        "unit": e.get("upper_unit"),
                    }
                    if "upper_op" in e
                    else None,
                    "latest": e.get("latest", False),
                    "exclude": e.get("exclude", False),
                    "when": e.get("when"),
                    "window": {"amount": e["within_days"], "scale": "day"}
                    if "within_days" in e
                    else None,
                }
            )
    return {
        "events": events,
        "sex": plan.get("sex"),
        "sex_words": words(plan.get("sex_words")),
        "min_age": plan.get("min_age"),
        "max_age": plan.get("max_age"),
        "age_words": words(plan.get("age_words")),
    }
