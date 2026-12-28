"""Verify source quantities before converting them to the units used by Plan."""

import re
from decimal import Decimal, localcontext

from .clean import UNITS
from .measure import convert, numeric

# Spelling aliases, never dimensional guesses. Accept common case variants of
# litre, but do not case-fold arbitrary unit symbols or SI prefixes.
ALIASES = {
    "feet": "ft",
    "foot": "ft",
    "'": "ft",
    "inch": "in",
    "inches": "in",
    '"': "in",
    "metres": "m",
    "meters": "m",
    "meter": "m",
    "metre": "m",
    "centimeters": "cm",
    "centimetres": "cm",
    "kilograms": "kg",
    "kilogram": "kg",
    "pounds": "lb",
    "pound": "lb",
    "lbs": "lb",
    "percent": "%",
    "mmHg": "mm[Hg]",
    "°F": "degF",
    "°C": "degC",
    "Fahrenheit": "degF",
    "Celsius": "degC",
    "kg/m²": "kg/m2",
    "μg/L": "ug/L",
    "µg/L": "ug/L",
}
INPUT = (
    set(UNITS.values())
    | set(ALIASES)
    | {
        "ft",
        "in",
        "m",
        "lb",
        "g",
        "mg/L",
        "g/L",
        "mmol/mol",
        "degF",
        "degC",
        "umol/L",
        "μmol/L",
        "µmol/L",
    }
)
for spelling in list(INPUT):
    if spelling.endswith("L"):
        ALIASES.setdefault(spelling[:-1] + "l", spelling)
INPUT.update(ALIASES)
UNIT = re.compile(
    "(?:"
    + "|".join(re.escape(s) for s in sorted(INPUT, key=len, reverse=True))
    + r")(?![\w/])"
)
# Ordinary continuations of a bare number. Unknown suffixes require review.
CONTINUATION = re.compile(
    r"(?:and|or|at|on|who|with|without|within|during|before|after|following|prior|since|when|in|from|for|among|times?|twice|once|but|than|then|only|ever|recorded|within|the|while|was|were|plus)\b",
    re.IGNORECASE,
)


def read_unit(suffix):
    suffix = re.sub(r"\s*/\s*", "/", suffix.lstrip())
    if re.match(
        r"in (?:the|their|a|an|men|women|patients|people|those|adults|diabetics|asthmatics|individuals|males|females|children|subjects|cases|participants|persons)\b",
        suffix,
        re.IGNORECASE,
    ):
        return None
    match = UNIT.match(suffix)
    if match:
        return match[0]
    if re.match(r"- (?:how many|count|number of)\b", suffix, re.IGNORECASE):
        return None
    if suffix and suffix[0] not in ".,;:!?)\n" and not CONTINUATION.match(suffix):
        raise ValueError("unrecognized unit next to the cutoff")
    return None


def canonical(code, number, unit):
    target = UNITS[code]
    unit = ALIASES.get(unit, unit)
    with localcontext() as ctx:
        ctx.prec = 256
        if code == "8302-2" and unit == "ft":
            value = number * Decimal("30.48")
        else:
            value = convert(code, number, unit, target)
    if value is None or numeric(str(value)) is None:
        raise ValueError("unit needs an exact value in " + target)
    return value
