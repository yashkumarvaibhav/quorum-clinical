"""One closed, bounded research language for HTTP, load and the two counts."""

import json
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .catalog import DRUG_NAMES, GROUPS
from .clean import CODE, LAB_CODE, UNITS
from .measure import numeric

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


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def no_nulls(cls, data):
        if isinstance(data, dict):
            require(None not in data.values())
        return data


class Event(Strict):
    """Choose one selector. For numeric comparisons supply op, value and canonical unit."""

    diagnosis: str | None = None
    product: str | None = None
    drug: str | None = None
    lab: str | None = None
    op: Literal["<", "<=", "=", ">=", ">"] | None = None
    value: str | int | Decimal | None = None
    upper_op: Literal["<", "<="] | None = Field(
        None,
        description="Optional upper comparison on the same reading. Requires > or >= below.",
    )
    upper_value: str | int | Decimal | None = None
    unit: str | None = None
    when: Literal["any", "before", "after", "same", "on_or_before", "on_or_after"] = (
        "any"
    )
    within_days: int | None = Field(
        None,
        ge=1,
        le=36525,
        description="Maximum distance in calendar days, inclusive. Requires a direction.",
    )
    min_count: int = Field(
        1, ge=1, le=100000, description="Minimum matching nonduplicate records."
    )
    distinct_days: bool = Field(
        False,
        description="Require min_count separate written days with matching events.",
    )
    first: bool = Field(
        False,
        description="Compare all usable readings on the earliest usable day in the window.",
    )
    latest: bool = Field(
        False,
        description="Compare all usable readings on the latest usable day in the window.",
    )
    exclude: bool = Field(False, description="Require no matching event on record.")

    @property
    def kind(self):
        return next(
            k
            for k in ("diagnosis", "product", "drug", "lab")
            if getattr(self, k) is not None
        )

    @property
    def term(self):
        token = getattr(self, self.kind).strip()
        return token.lower() if self.kind == "drug" else token

    @model_validator(mode="after")
    def check(self) -> Self:
        require(
            len(self.model_fields_set & {"diagnosis", "drug", "lab", "product"}) == 1
        )
        if self.kind == "drug":
            require(self.term in DRUG_NAMES)
        elif self.kind == "lab":
            require(self.term in UNITS or LAB_CODE.fullmatch(self.term))
        else:
            require(CODE.fullmatch(self.term))
        if self.model_fields_set & {"op", "unit", "value"}:
            require(
                self.kind == "lab"
                and self.op
                and self.term in UNITS
                and self.unit == UNITS[self.term]
            )
            n = numeric(str(self.value))
            require(n is not None and n.copy_abs() <= 10**12)
            self.value = str(n)
        if self.model_fields_set & {"upper_op", "upper_value"}:
            require(
                self.op in (">", ">=")
                and self.upper_op
                and self.upper_value is not None
            )
            high = numeric(str(self.upper_value))
            require(
                high is not None
                and high.copy_abs() <= 10**12
                and Decimal(self.value) < high
            )
            self.upper_value = str(high)
        if self.distinct_days:
            require(self.min_count > 1 and self.when != "same")
        if self.first:
            require(
                self.kind == "lab"
                and self.op
                and not self.latest
                and self.min_count == 1
            )
        if self.within_days is not None:
            require(self.when not in ("any", "same"))
        if self.latest:
            require(self.kind == "lab" and self.min_count == 1)
        if self.exclude:
            require(self.min_count == 1)
        return self

    def payload(self):
        terms = (
            GROUPS.get(self.term, [self.term]) if self.kind == "drug" else [self.term]
        )
        return {
            "kind": self.kind,
            "term": self.term,
            "terms": terms,
            "op": self.op,
            "value": self.value,
            "unit": self.unit,
            "when": self.when,
            "within_days": self.within_days,
            "min_count": self.min_count,
            "latest": self.latest,
            "first": self.first,
            "distinct_days": self.distinct_days,
            "upper_op": self.upper_op,
            "upper_value": self.upper_value,
            "exclude": self.exclude,
        }


class Plan(Strict):
    """Require all clauses and at least one of any, if present. Dates are relative to the anchor."""

    model_config = ConfigDict(json_schema_extra={"examples": [BRIEF]})
    anchor: Event | None = Field(
        None, description="First dated match, before age filtering."
    )
    all: list[Event] = Field(default_factory=list, max_length=8)
    any: list[Event] = Field(default_factory=list, max_length=8)
    min_age: int | None = Field(None, ge=0, le=150)
    max_age: int | None = Field(None, ge=0, le=150)
    sex: Literal["F", "M", "O", "U"] | None = None

    @model_validator(mode="after")
    def check(self) -> Self:
        events = self.all + self.any
        require(len(events) <= 8 and (self.anchor or events or self.sex))
        require("any" not in self.model_fields_set or self.any)
        # Do not let separate witnesses masquerade as one bounded measurement.
        seen = set()
        for e in self.all:
            if e.op and not e.exclude:
                scope = (e.term, e.when, e.within_days, e.first, e.latest)
                require(scope not in seen)
                seen.add(scope)
        if self.anchor:
            require(not self.anchor.first)
            require(
                not self.anchor.model_fields_set.intersection(
                    {"when", "within_days", "exclude", "min_count"}
                )
            )
            require(not (self.anchor.latest and self.anchor.op))
        else:
            require(self.min_age is None and self.max_age is None)
            require(all("when" not in e.model_fields_set for e in events))
        if self.min_age is not None and self.max_age is not None:
            require(self.min_age <= self.max_age)
        return self

    @classmethod
    def parse(cls, obj):
        return cls.model_validate(obj)

    def payload(self):
        # Repeating an identical clause within a Boolean group changes no
        # votes. Repetition requirements belong in min_count.
        def clauses(group):
            result = []
            for event in group:
                clause = event.payload()
                if clause not in result:
                    result.append(clause)
            return result

        return {
            "anchor": self.anchor.payload() if self.anchor else None,
            "all": clauses(self.all),
            "any": clauses(self.any),
            "min_age": self.min_age,
            "max_age": self.max_age,
            "sex": self.sex,
        }


def unique(items):
    require(len(items) == len(dict(items)))
    return dict(items)


def parse_json(body):
    return json.loads(
        body.decode("utf-8"),
        parse_float=Decimal,
        parse_constant=lambda _: require(False),
        object_pairs_hook=unique,
    )


def decode(body):
    return Plan.parse(parse_json(body))
