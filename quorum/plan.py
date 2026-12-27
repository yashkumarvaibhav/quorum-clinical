"""Closed, bounded research language. No text fragments are executable."""

import json
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Literal

from .clean import CODE, DRUGS, LAB_CODE, PARTNERS, UNITS
from .measure import numeric

INGREDIENTS = PARTNERS | {
    token for value in DRUGS.values() for token in value.split("+")
}
BRIEF = {
    "anchor": {"drug": "metformin"},
    "min_age": 18,
    "all": [
        {"diagnosis": "44054006"},
        {"lab": "4548-4", "op": ">", "value": "5.7", "unit": "%", "when": "after"},
    ],
}


def require(valid):
    if not valid:
        raise ValueError("invalid plan")


@dataclass(frozen=True)
class Event:
    kind: Literal["diagnosis", "drug", "product", "lab"]
    term: str
    when: Literal["any", "before", "after", "same", "on_or_before", "on_or_after"]
    op: str | None = None
    value: str | None = None
    unit: str | None = None

    @classmethod
    def parse(cls, obj, relative):
        require(type(obj) is dict)
        kinds = {"diagnosis", "drug", "product", "lab"} & obj.keys()
        require(len(kinds) == 1)
        kind = kinds.pop()
        term = obj[kind]
        require(type(term) is str)
        term = term.strip()
        allowed = {kind}
        if relative:
            allowed.add("when")
        when = obj.get("when", "any")
        require(
            when in ("any", "before", "after", "same", "on_or_before", "on_or_after")
        )
        if kind == "drug":
            term = term.lower()
            require(term in INGREDIENTS)
        elif kind == "lab":
            require(term in UNITS or LAB_CODE.fullmatch(term))
            if obj.keys() & {"op", "value", "unit"}:
                require(term in UNITS and obj.get("unit") == UNITS[term])
                require(obj.get("op") in ("<", "<=", "=", ">=", ">"))
                v = obj.get("value")
                require(type(v) in (int, str, Decimal))
                n = numeric(str(v))
                require(n is not None and n.copy_abs() <= 10**12)
                require(obj.keys() <= allowed | {"op", "value", "unit"})
                return cls(kind, term, when, obj["op"], str(n), UNITS[term])
        else:
            require(CODE.fullmatch(term))
        require(obj.keys() <= allowed)
        return cls(kind, term, when)


@dataclass(frozen=True)
class Plan:
    anchor: Event | None
    all: tuple[Event, ...]
    min_age: int | None
    max_age: int | None
    sex: Literal["F", "M", "O", "U"] | None

    @classmethod
    def parse(cls, obj):
        require(
            type(obj) is dict
            and obj.keys() <= {"anchor", "all", "min_age", "max_age", "sex"}
        )
        anchor = Event.parse(obj["anchor"], False) if "anchor" in obj else None
        events = obj.get("all", [])
        require(type(events) is list and len(events) <= 8)
        require("sex" not in obj or obj["sex"] in ("F", "M", "O", "U"))
        require(anchor or events or "sex" in obj)
        for k in ("min_age", "max_age"):
            if k in obj:
                require(anchor and type(obj[k]) is int and 0 <= obj[k] <= 150)
        require(obj.get("min_age", 0) <= obj.get("max_age", 150))
        return cls(
            anchor,
            tuple(Event.parse(e, bool(anchor)) for e in events),
            obj.get("min_age"),
            obj.get("max_age"),
            obj.get("sex"),
        )

    def payload(self):
        return asdict(self)


def unique(items):
    require(len(items) == len(dict(items)))
    return dict(items)


def decode(body):
    return Plan.parse(
        json.loads(
            body.decode("utf-8"),
            parse_float=Decimal,
            parse_constant=lambda _: require(False),
            object_pairs_hook=unique,
        )
    )
