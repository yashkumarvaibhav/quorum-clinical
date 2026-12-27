"""Invented source rows only. Exercise both lists, including groups below ten."""

from uuid import uuid4

import pytest
from psycopg.types.json import Jsonb

from quorum import load
from quorum.clean import product
from quorum.plan import Plan
from quorum.store import connect
from tests.generate import generate
from tests.test_questions import save


@pytest.fixture(scope="module")
def group(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        folder = tmp_path_factory.mktemp("invented")
        mp.setenv("QUORUM_HOME", str(folder / "home"))
        for key in ("DATABASE_URL", "QUORUM_KEY_FILE", "QUORUM_API_DATABASE_URL"):
            mp.delenv(key, raising=False)
        site = uuid4()
        data = generate(folder, 40)
        for source in ("observations", "conditions", "medications"):
            for row in data[source]:
                row["DESCRIPTION"] = "PrivateCanary Name"
        # Every mixture has two insulin ingredients but is one prescription.
        for i in range(30):
            code = ["106892", "865098", "999998"][i // 10]
            label = (
                "Insulin glargine PrivateCanary Name"
                if i >= 20
                else "PrivateCanary Name"
            )
            data["medications"].append(
                dict(data["medications"][i], CODE=code, DESCRIPTION=label)
            )
            row = dict(
                data["observations"][i], CODE="2339-0", UNITS="mg/dL", VALUE="150"
            )
            for stamp, value in [
                ("2024-02-29", "150"),
                ("2024-05-29" if i < 10 else "2024-05-30", "120"),
                ("2024-05-30" if i < 20 else "2024-05-31", "80" if i < 20 else "200"),
            ]:
                data["observations"].append(dict(row, DATE=stamp, VALUE=value))
            # Duplicate is removed before counting. Last record is in a bad unit.
            data["observations"].append(dict(row, DATE=stamp, VALUE=value))
            data["observations"].append(
                dict(row, DATE="2024-06-01", UNITS="PrivateCanary")
            )
        save(folder, data)
        load.load(folder, site)
        yield site


def both(site, plan, want):
    payload = Jsonb(Plan.parse(plan).payload())
    with connect() as db:
        people = dict(
            db.execute(
                "SELECT position,patient FROM quorum_private.records WHERE hospital=%s AND source='patients'",
                (site,),
            )
        )
        a, b = db.execute(
            "SELECT quorum_private.cohort(%s,%s),quorum_private.recount(%s,%s)",
            (site, payload, site, payload),
        ).fetchone()
        assert a == b == sorted(people[i + 1] for i in want)


INS = {"drug": "insulin"}
GLU = {"lab": "2339-0", "op": ">", "value": "100", "unit": "mg/dL"}
MET = {"drug": "metformin"}


def test_family_and_exclusion(group):
    both(group, {"all": [INS]}, range(30))
    both(group, {"all": [dict(INS, min_count=2)]}, [])
    both(group, {"all": [{"drug": "insulin lispro"}]}, range(10, 20))
    both(group, {"all": [{"drug": "human insulin"}]}, range(10))
    both(group, {"all": [{"drug": "insulin glargine"}]}, range(20, 30))
    both(group, {"all": [dict(INS, exclude=True)]}, range(30, 45))
    both(group, {"all": [dict(MET, exclude=True)]}, [44])
    both(group, {"any": [MET, INS]}, range(44))
    both(
        group,
        {
            "any": [{"product": "106892"}, {"product": "865098"}],
            "all": [dict(GLU, latest=True, exclude=True)],
        },
        range(20),
    )
    assert product("999999", "Insulin pump supplies")[0] == "aside"
    assert product("999999", "Noninsulin")[0] == "aside"


def test_day_count_and_latest(group):
    def timed(**options):
        return {"anchor": MET, "all": [dict(GLU, when="after", **options)]}

    both(group, timed(within_days=90), range(10))
    both(group, timed(within_days=89), [])
    both(group, timed(within_days=91), range(30))
    both(group, timed(min_count=2), range(20, 30))
    both(group, timed(min_count=3), [])
    both(group, timed(latest=True), range(20, 30))
    both(group, timed(latest=True, within_days=90), range(10))
    both(
        group,
        {
            "anchor": {"lab": "2339-0", "latest": True},
            "all": [dict(MET, when="before", within_days=92)],
        },
        [],
    )
    both(
        group, {"anchor": {"lab": "2339-0"}, "all": [dict(MET, when="same")]}, range(30)
    )


@pytest.mark.parametrize(
    "event",
    [
        dict(GLU, min_count=0),
        dict(GLU, min_count=True),
        dict(GLU, latest=True, min_count=2),
        dict(GLU, within_days=90),
        dict(GLU, when="after", within_days=-1),
        dict(INS, exclude="yes"),
        dict(INS, exclude=True, min_count=3),
        dict(INS, latest=True),
    ],
)
def test_invalid_extensions(event):
    with pytest.raises(ValueError):
        Plan.parse({"anchor": MET, "all": [event]})
