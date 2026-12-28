"""Deterministic generated histories and a small direct calendar-day oracle."""

from datetime import date, timedelta
from random import Random
from uuid import uuid4

import pytest
from psycopg.types.json import Jsonb

from quorum import load
from quorum.plan import Plan
from quorum.store import connect
from tests.generate import generate
from tests.test_questions import save


def matches(history, rule):
    eligible = []
    for day, value in history:
        if value is None:
            continue
        if not {
            "any": True,
            "before": day < 0,
            "on_or_before": day <= 0,
            "after": day > 0,
            "on_or_after": day >= 0,
            "same": day == 0,
        }[rule["when"]]:
            continue
        if abs(day) <= rule.get("within_days", 999):
            eligible.append((day, value))

    def accepted(value):
        lower = value >= 100 if rule["op"] == ">=" else value > 100
        upper = value <= 130 if rule["upper_op"] == "<=" else value < 130
        return lower and upper

    if rule.get("first") or rule.get("latest"):
        edge = (min if rule.get("first") else max)(
            (d for d, _ in eligible), default=None
        )
        answer = edge is not None and all(accepted(v) for d, v in eligible if d == edge)
    else:
        hits = [d for d, v in eligible if accepted(v)]
        answer = len(set(hits) if rule.get("distinct_days") else hits) >= rule.get(
            "min_count", 1
        )
    return answer != rule.get("exclude", False)


@pytest.mark.parametrize("seed", [11, 29])
def test_generated_histories(tmp_path, monkeypatch, seed):
    rng = Random(seed)
    for key in ("DATABASE_URL", "QUORUM_KEY_FILE", "QUORUM_API_DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    site = uuid4()
    data = generate(tmp_path, 30)
    histories = []
    for i in range(30):
        history = []
        for j in range(rng.randrange(13)):
            day = rng.randint(-3, 3)
            value = rng.choice([None, 80, 100, 115, 130, 155])
            history.append((day, value))
            row = dict(
                data["observations"][i],
                DATE=(date(2024, 2, 29) + timedelta(days=day)).isoformat(),
                CODE="2339-0",
                UNITS="mg/dL",
                VALUE=value,
                ENCOUNTER=f"visit-{j}",
            )
            data["observations"].extend([row, row])
        histories.append(history)
    rng.shuffle(data["observations"])
    save(tmp_path, data)
    load.load(tmp_path, site, shift=seed == 11)
    with connect() as db:
        patients = [
            row[0]
            for row in db.execute(
                "SELECT patient FROM quorum_private.records WHERE hospital=%s AND source='patients' ORDER BY position",
                (site,),
            )
        ]
        for _ in range(40):

            def clause():
                when = rng.choice(
                    ["before", "after", "on_or_before", "on_or_after", "same", "any"]
                )
                rule = {
                    "lab": "2339-0",
                    "op": rng.choice([">=", ">"]),
                    "value": 100,
                    "upper_op": rng.choice(["<=", "<"]),
                    "upper_value": 130,
                    "unit": "mg/dL",
                    "when": when,
                }
                if when not in ("any", "same") and rng.randrange(2):
                    rule["within_days"] = rng.randrange(1, 4)
                selection = rng.choice(["first", "latest", "any", "repeat"])
                if selection == "repeat":
                    rule.update(
                        min_count=2,
                        distinct_days=when != "same" and bool(rng.randrange(2)),
                    )
                else:
                    rule["exclude"] = bool(rng.randrange(2))
                    if selection != "any":
                        rule[selection] = True
                return rule

            required = clause()
            options = [clause(), clause()]
            plan = {"anchor": {"drug": "metformin"}, "all": [required], "any": options}
            # Only the generated block has glucose history. Other linked
            # metformin users still qualify for a true exclusion.
            expected = sorted(
                patients[i]
                for i, h in enumerate(histories + [[]] * 4)
                if matches(h, required) and any(matches(h, o) for o in options)
            )
            p = Jsonb(Plan.parse(plan).payload())
            a, b = db.execute(
                "SELECT quorum_private.cohort(%s,%s),quorum_private.recount(%s,%s)",
                (site, p, site, p),
            ).fetchone()
            assert a == b == expected, plan
