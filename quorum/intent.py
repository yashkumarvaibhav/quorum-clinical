"""Provider-facing research intent. No executable codes or converted thresholds."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Quantity(Closed):
    op: Literal["<", "<=", "=", ">=", ">"]
    number: str
    unit: str | None


class Window(Closed):
    amount: int
    scale: Literal["day", "week", "month", "year"]


class Criterion(Closed):
    group: Literal["anchor", "all", "any"]
    kind: Literal["diagnosis", "drug", "product", "lab"]
    name: str
    words: list[str]
    comparison: Quantity | None
    minimum_records: int | None
    first: bool = False
    distinct_days: bool = False
    upper: Quantity | None = None
    latest: bool
    exclude: bool
    when: Literal["before", "after", "same", "on_or_before", "on_or_after"] | None
    window: Window | None

    def clause(self):
        out = {self.kind: self.name, "words": self.words}
        if self.comparison:
            q = self.comparison
            out.update(op=q.op, value=q.number, source_unit=q.unit)
        if self.upper:
            out.update(
                upper_op=self.upper.op,
                upper_value=self.upper.number,
                upper_unit=self.upper.unit,
            )
        if self.first:
            if self.group != "anchor":
                out["first"] = True
            elif self.latest or self.comparison or self.upper:
                # Only a plain anchor is implicitly first. Filtering a lab
                # before choosing its date could change the requested cohort.
                raise ValueError("ambiguous first anchor")
        if self.distinct_days:
            out["distinct_days"] = True
        if self.minimum_records is not None:
            out["min_count"] = self.minimum_records
        if self.window:
            out["interval"] = self.window.model_dump()
        if self.when:
            out["when"] = self.when
        if self.latest:
            out["latest"] = True
        if self.exclude:
            out["exclude"] = True
        return out


class ResearchIntent(Closed):
    events: list[Criterion]
    sex: Literal["F", "M"] | None
    sex_words: list[str]
    min_age: int | None
    max_age: int | None
    age_words: list[str]

    def clauses(self):
        out = self.model_dump(exclude={"events"}, exclude_none=True)
        for event in self.events:
            if event.group == "anchor":
                if "anchor" in out:
                    raise ValueError("only one starting event is supported")
                out["anchor"] = event.clause()
            else:
                out.setdefault(event.group, []).append(event.clause())
        return out


class Interpretation(Closed):
    action: Literal["plan", "ask", "decline"]
    topic: (
        Literal[
            "active",
            "minimum_delay",
            "overlap",
            "frequency",
            "unsupported",
            "threshold",
            "age",
            "timing",
            "relation",
            "smoking",
            "condition",
            "group",
            "unit",
        ]
        | None
    )
    intent: ResearchIntent | None


SCHEMA = Interpretation.model_json_schema()


# Old saved interpretations omit these fields. Strict provider output must
# still spell out every property, including false and null.
criterion = SCHEMA["$defs"]["Criterion"]
criterion["required"] = list(criterion["properties"])
for prop in criterion["properties"].values():
    prop.pop("default", None)
