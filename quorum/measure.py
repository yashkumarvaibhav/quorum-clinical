"""Source-specific screening limits, never diagnostic reference intervals."""

import re
from decimal import Decimal, localcontext
from functools import lru_cache

D = Decimal

# Inclusive bounds in the canonical unit. Group tests with the same scale.
LIMITS = [
    (20, 200, "30428-7 787-2"),
    (
        0,
        100,
        "10230-1 19926-5 20570-8 2502-3 2708-6 30385-9 4544-3 59576-9 66519-0 66524-0 66529-9 66534-9 77606-2 788-0",
    ),
    (2, 25, "4548-4"),
    (0, 10, "10834-0 1751-7 72514-3"),
    (0, 100, "19123-9 38483-4 2160-0"),
    (0, 20, "2885-2 17861-6 49765-1 3024-7 26453-1 789-8 32623-1"),
    (
        0,
        20000,
        "14959-1 1742-6 1920-8 6768-6 2276-4 2857-1 2571-8 57905-2 5792-7 5804-0",
    ),
    (0, 1500, "3094-0 6299-2 18262-6 2093-3 2498-4 2500-7 3016-3 6690-2 26464-8"),
    (0, 300, "2085-9 33914-3 33728-7 8462-4 9279-1 9843-4"),
    (
        0,
        100,
        "1975-2 2028-9 20505-4 20565-8 21000-5 33037-3 46240-8 74006-8 785-6 85343-2 85344-0 85352-3 71970-8 71972-4",
    ),
    (40, 180, "2069-3 2075-0"),
    (0, 5000, "2339-0 2345-7"),
    (0, 3000, "26515-7 777-3"),
    (0, 20, "2823-3 6298-4"),
    (0.2, 700, "29463-7"),
    (40, 300, "2947-0 2951-2"),
    (0, 50, "32207-3 786-4 718-7"),
    (0, 3000, "33756-8 5797-6"),
    (0, 1000000, "33762-6 89579-7"),
    (-10, 10, "38265-5"),
    (1, 300, "39156-5"),
    (0, 60, "42719-5"),
    (3, 10, "5803-2"),
    (1, 1.1, "5811-5"),
    (
        0,
        1000,
        "6075-6 6082-2 6085-5 6095-4 6106-9 6158-0 6189-5 6206-7 6246-3 6248-9 6273-7 6276-0 6833-8 6844-5 7258-7",
    ),
    (0, 30, "72106-8"),
    (0, 1, "75443-2 84215-3 QOLS"),
    (10, 280, "8302-2"),
    (10, 50, "8310-5"),
    (10, 350, "8480-6 8867-4"),
    (0, 150, "DALY QALY"),
]
BOUNDS = {
    code: (D(str(low)), D(str(high)))
    for low, high, codes in LIMITS
    for code in codes.split()
}

# Multipliers from conventional to SI units (CDC NHANES).
SI = {
    "2339-0": "0.0555",
    "2345-7": "0.0555",
    "18262-6": "0.0259",
    "2085-9": "0.0259",
    "2093-3": "0.0259",
    "2571-8": "0.0113",
    "17861-6": "0.250",
    "49765-1": "0.250",
    "3094-0": "0.357",
    "6299-2": "0.357",
}
ENZYMES = {"1742-6", "1920-8", "6768-6"}


# Bound expansion before Decimal or fixed-point COPY. Both file readers use
# this lexical contract, but evaluate membership independently.
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]{1,2})?")


@lru_cache(maxsize=16384)
def numeric(text):
    text = text.strip()
    if len(text) > 128 or not NUMBER.fullmatch(text):
        return None
    value = D(text)
    return value if value else value.copy_abs()


def convert(code, n, unit, target):
    # Leave room for the full exponent range and additive constants.
    with localcontext() as ctx:
        ctx.prec = 256
        return _convert(code, n, unit, target)


def _convert(code, n, unit, target):
    if unit == target:
        return n
    if unit == "[iU]/L" and code in ENZYMES:
        return n
    if code == "4548-4" and unit == "mmol/mol" and n >= 0:
        return n * D("0.09148") + D("2.152")
    if code in SI and unit == "mmol/L":
        return n / D(SI[code])
    if code in {"2160-0", "38483-4"} and unit in {"umol/L", "µmol/L", "μmol/L"}:
        return n / D("88.4")
    if code == "8310-5" and unit in {"[degF]", "degF", "°F"}:
        return (n - 32) * 5 / 9
    if code == "8310-5" and unit in {"degC", "°C"}:
        return n
    if code == "29463-7" and unit in {"[lb_av]", "lb", "lbs"}:
        return n * D("0.45359237")
    if code == "8302-2" and unit in {"in", "[in_i]"}:
        return n * D("2.54")
    if target == "g/dL" and unit == "g/L":
        return n / 10
    if target == "mg/dL" and unit == "mg/L":
        return n / 10
    if target == "cm" and unit == "m":
        return n * 100
    if target == "kg" and unit == "g":
        return n / 1000
    if target == "mm" and unit == "cm":
        return n * 10
    if target == "cm" and unit == "mm":
        return n / 10
    return None
