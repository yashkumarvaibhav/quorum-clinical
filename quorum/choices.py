"""Local, explicit definitions for broad terms. No fuzzy matching or network I/O."""

import re

from .evidence import MENTION
from .language import unknown_spans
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


def definitions(question):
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
