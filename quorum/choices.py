"""Local, explicit definitions for broad terms. No fuzzy matching or network I/O."""

import re

from .catalog import ALTERNATIVES, SPOKEN
from .evidence import BY_ID, MENTION, NAMES
from .language import unknown_spans
from .phrases import FORM, render
from .screening import screen

STAGES = [f"chronic kidney disease stage {n}" for n in (1, 2, 3)]
# Each replacement names the actual supported filter. Keep the entire rest
# of the question visible and subject to ordinary screening on resubmission.
DEFINITIONS = (
    (
        r"bp|blood pressure",
        "Which blood pressure reading do you mean?",
        ["systolic blood pressure", "diastolic blood pressure"],
    ),
    (
        r"(?:chronic )?kidney disease|ckd|renal disease",
        "Which recorded diagnosis should count? The catalog covers chronic stages 1 to 3.",
        ["(" + " or ".join(STAGES) + ")", *STAGES, "diabetic renal disease"],
    ),
    (
        r"obese|obesity",
        "Use a recorded diagnosis or a measured BMI? These can count different people.",
        ["an obesity diagnosis", "a BMI of at least 30"],
    ),
    (
        r"sugar",
        "Which measurement do you mean?",
        ["glucose", "HbA1c"],
    ),
)


BROAD = re.compile(
    r"\b(?:"
    + "|".join(map(re.escape, sorted(ALTERNATIVES, key=len, reverse=True)))
    + r")\b",
    re.IGNORECASE,
)
LABEL = {term: label for (_, term), label in SPOKEN.items()}


def broad_names(question):
    # An ambiguous word inside a longer reviewed name is already resolved.
    # e.g. "arthritis" in "arthritis of the knee" or "cancer" in "breast cancer".
    if not BROAD.search(question):
        return
    spans = [m.span() for regex in (FORM, MENTION) for m in regex.finditer(question)]
    for match in BROAD.finditer(question):
        if not any(
            a <= match.start() and match.end() <= b and (a, b) != match.span()
            for a, b in spans
        ):
            yield match


def catalog_choice(question, reply=False):
    names = list(broad_names(question))
    if not names:
        return None
    match = names[0]
    key = match[0].casefold()
    # Screen a representative version of subsequent choices without
    # rewriting them in the proposed question.
    suffix = question[match.end() :]
    for other in reversed(names[1:]):
        start = other.start() - match.end()
        suffix = (
            suffix[:start]
            + LABEL[ALTERNATIVES[other[0].casefold()][0]]
            + suffix[start + len(other[0]) :]
        )
    choices = []
    for term in ALTERNATIVES[key]:
        label = LABEL[term]
        # A high result still needs a cutoff if a measurement is chosen.
        if key.startswith("high ") and ("lab", term) in SPOKEN:
            label = "high " + label
        candidate = question[: match.start()] + label + question[match.end() :]
        probe = question[: match.start()] + label + suffix
        if len(candidate) <= 500 and screen(probe, reply=reply):
            choices.append(candidate)
    if len(choices) >= 2:
        return {
            "prompt": f"Which record do you mean by “{match[0]}”? Choose one or revise your question.",
            "choices": choices,
        }
    return {
        "prompt": "No complete match in the reviewed data catalog. Check the clinical names and use group criteria only. Nothing was sent.",
        "choices": [],
    }


# The catalog has specific observation records labelled elevated. A
# measurement with an unspecified threshold is not interchangeable.
FLAGGED = re.compile(
    r"\b(?:(?:high|elevated) (?:total )?(?P<before>bilirubin|white blood cell count|wbc)(?: test)?|"
    r"(?:total )?(?P<after>bilirubin|white blood cell count|wbc) (?:is |was )?(?:high|elevated))\b",
    re.IGNORECASE,
)


def flagged_choice(question):
    # A qualitative lipid result and a diagnosis are different filters.
    if re.search(
        r"\b(?:high|elevated) triglycerides\b(?! diagnosis)", question, re.IGNORECASE
    ) and not re.search(r"\d|[<>=]", question):
        candidate = re.sub(
            r"\b(?:high|elevated) triglycerides\b",
            "hypertriglyceridemia",
            question,
            flags=re.IGNORECASE,
        )
        if screen(candidate):
            return {
                "prompt": "Count the recorded diagnosis? For a lab comparison, specify the threshold and unit instead.",
                "choices": [candidate],
            }
    flag = FLAGGED.search(question)
    if not flag or re.search(r"\d|[<>=]", question):
        return None
    term = (
        "42719-5"
        if (flag["before"] or flag["after"]).lower() == "bilirubin"
        else "26464-8"
    )
    label = LABEL[term]
    if label in question.lower():
        return None
    suffix = re.sub(
        r"^ in (?:their |the )?(?:labs?|lab results?|blood tests?)\b",
        " on file",
        question[flag.end() :],
        flags=re.IGNORECASE,
    )
    candidate = question[: flag.start()] + label + suffix
    if screen(candidate):
        return {
            "prompt": "Use the test record labelled elevated? This checks for a record only. To compare values, specify the cutoff and unit instead.",
            "choices": [candidate],
        }
    return None


POPULATION_AGE = re.compile(
    r"(?:(?:how many|count|number of) )?(women|men|patients|people|individuals|males|females) "
    r"(?:(?:aged?|who are) )?((?:over|under|older than|younger than|at least|at most) [1-9]\d?) "
    r"(?:with|have|had|were diagnosed with|are diagnosed with|who have|who had) (.+?)[?.!]*",
    re.IGNORECASE,
)


def age_choice(question):
    """Offer a reference date, never infer today's age from a historical record."""
    match = POPULATION_AGE.fullmatch(render(question).text)
    if not match:
        return None
    group, age, phrase = match.groups()
    term = NAMES.get(phrase.lower())
    if ("diagnosis", term) not in BY_ID:
        return None
    label = BY_ID["diagnosis", term]["name"]
    candidate = (
        f"How many {group.lower()} were {age.lower()} at first diagnosis of {label}?"
    )
    if screen(candidate) and not list(broad_names(candidate)):
        return {
            "prompt": "Age needs a date. Use age at the first recorded diagnosis?",
            "choices": [candidate],
        }
    return None


def definitions(question, reply=False):
    # A qualitative glucose result with a supplied value still needs a
    # choice of specimen when neither blood nor serum is specified.
    glucose = re.search(
        r"\b(?:low|elevated|high) (glucose)\b(?=\s*[,(:]?\s*(?:[<>]|above|below|under|over))",
        question,
        re.IGNORECASE,
    )
    if not reply and glucose:
        options = [
            question[: glucose.start(1)] + label + question[glucose.end(1) :]
            for label in ("blood glucose", "serum glucose")
        ]
        if all(screen(q) for q in options):
            return {"prompt": "Which glucose record should count?", "choices": options}
    if not reply and (flagged := flagged_choice(question)):
        return flagged
    if options := catalog_choice(question, reply):
        return options
    if not reply and (age := age_choice(question)):
        return age
    spans = list(unknown_spans(question))
    if not spans:
        # "Since" does not say whether to include the starting day.
        if (
            re.search(r"\bsince\b", question, re.IGNORECASE)
            and len(list(MENTION.finditer(question))) >= 2
        ):
            choices = [
                re.sub(r"\bsince\b", word, question, count=1, flags=re.IGNORECASE)
                for word in ("after", "on or after")
            ]
            if all(screen(q) for q in choices):
                return {
                    "prompt": "Should the starting day count too?",
                    "choices": choices,
                }
        return None
    for pattern, prompt, labels in DEFINITIONS:
        for match in re.finditer(r"\b(?:" + pattern + r")\b", question, re.IGNORECASE):
            a, b = match.span()
            if not all(a <= x and y <= b for x, y in spans):
                continue
            before, after = question[:a], question[b:]
            group = re.match(
                r" (people|patients|men|women|diabetics|adults|individuals)\b",
                after,
                re.IGNORECASE,
            )
            if group:
                before += group[1] + " with "
                after = after[group.end() :]
            if match[0].lower() in {"obese", "obesity"}:
                before = re.sub(
                    r"\b(?:are|were|is|was) $", "have ", before, flags=re.IGNORECASE
                )
            if match[0].lower() in {"ckd", "chronic kidney disease"}:
                labels = labels[:-1]
            candidates = [before + label + after for label in labels]
            choices = [q for q in candidates if len(q) <= 500 and screen(q)]
            if len(choices) >= 2:
                return {"prompt": prompt, "choices": choices}
    return None
