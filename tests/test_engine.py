"""Invented source rows only. Exercise both lists, including groups below ten."""

import json
from contextlib import closing
from http.client import HTTPConnection
from uuid import uuid4

import pytest
from psycopg.types.json import Jsonb

from quorum import load
from quorum.clean import product
from quorum.plan import Plan
from quorum.store import connect
from tests.generate import generate
from tests.test_questions import demo_cookie, post, save, serving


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


def test_docs_search_and_guardrails(group):
    # No separate provision command in this fixture.
    with serving(group) as port:

        def get(path):
            with closing(HTTPConnection("127.0.0.1", port)) as c:
                c.request("GET", path, headers={"Cookie": demo_cookie(port)})
                response = c.getresponse()
                assert response.status == 200
                assert response.getheader("Cache-Control") == "no-store"
                return response.read()

        assert b"swagger-ui-bundle.js" in get("/docs")
        assert b"SwaggerUIBundle" in get("/docs/swagger-ui-bundle.js")
        assert b"swagger-ui" in get("/docs/swagger-ui.css")
        schema = json.loads(get("/openapi.json"))
        assert "Plan" in schema["components"]["schemas"]
        assert "within_days" in schema["components"]["schemas"]["Event"]["properties"]
        assert json.loads(get("/search?q=PrivateCanary")) == []
        for term in ("diabetes", "insulin", "4548-4", "HbA1c", "860975"):
            output = get("/search?q=" + term)
            assert json.loads(output) and b"PrivateCanary" not in output
        assert post(port, {"all": [INS]})["count"] == 30
        # 30 + 15 - 44 with the known prescription group isolates one person.
        assert post(port, {"all": [dict(INS, exclude=True)]})["status"] == "refused"
        assert "no matching event" in str(
            post(port, {"all": [{"drug": "insulin lispro", "exclude": True}]})[
                "limitations"
            ]
        )
        # The HTTP parser must retain the exact decimal rather than rounding to 150.
        body = b'{"all":[{"lab":"2339-0","op":"=","unit":"mg/dL","value":150.00000000000000000001}]}'
        assert post(port, body)["status"] == "refused"
        assert (
            post(port, body.replace(b"150.00000000000000000001", b"150"))["count"] == 30
        )
        for body in [
            b'{"sex":"F","sex":"M"}',
            b'{"all":[{"drug":"PrivateCanary"}]}',
            b'{"sex":null}',
            b'{"sex":NaN}',
        ]:
            assert "PrivateCanary" not in str(post(port, body, 422))
        with closing(HTTPConnection("127.0.0.1", port)) as c:
            c.request(
                "POST",
                "/questions",
                b'{"sex":"F"}',
                {
                    "Content-Type": "application/json",
                    "Origin": "https://outside.invalid",
                },
            )
            assert c.getresponse().status == 400
        assert post(port, b" " * 8193, 400)["status"] == "invalid request"


def test_compression_only_for_public_files(group):
    import gzip
    import re

    with serving(group) as port:

        def get(path):
            with closing(HTTPConnection("127.0.0.1", port)) as c:
                c.request("GET", path, headers={"Accept-Encoding": "gzip"})
                response = c.getresponse()
                return response.getheader("Content-Encoding"), response.read()

        encoding, body = get("/")
        assert encoding == "gzip"
        html = gzip.decompress(body).decode()
        paths = re.findall(r'"/assets/([^"]+\.(?:js|css))"', html)
        assert len(paths) >= 2
        for path in paths:
            encoding, body = get("/assets/" + path)
            assert encoding == "gzip" and gzip.decompress(body)
        assert get("/session")[0] is None


def test_hemoglobin_is_not_glycated_hemoglobin():
    from quorum.catalog import search

    for name in ("hemoglobin", "haemoglobin", "hgb"):
        matches = search(name)
        assert matches[0]["term"] == "718-7" and matches[0]["unit"] == "g/dL"
        assert all(row["term"] != "4548-4" for row in matches)
    for name in ("a1c", "HbA1c", "hemoglobin A1c"):
        assert search(name)[0]["term"] == "4548-4"
    assert search("smokers")[0]["term"] == "449868002"


@pytest.mark.parametrize(
    "options",
    [
        {"first": True, "latest": True},
        {"first": True, "min_count": 2},
        {"upper_op": "<="},
        {"upper_value": 130},
        {"upper_op": "<", "upper_value": 100},
        {"upper_op": "<=", "upper_value": 150, "op": "<"},
        {"distinct_days": True},
        {"upper_value": False, "upper_op": "<"},
    ],
)
def test_invalid_selection(options):
    with pytest.raises(ValueError):
        Plan.parse({"all": [dict(GLU, **options)]})


def test_one_witness():
    with pytest.raises(ValueError):
        Plan.parse({"all": [GLU, dict(GLU, op="<", value=130)]})
    with pytest.raises(ValueError):
        Plan.parse({"anchor": dict(GLU, first=True)})


def test_ordered_measurements_and_day_counts(tmp_path, monkeypatch):
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    for key in ("DATABASE_URL", "QUORUM_KEY_FILE", "QUORUM_API_DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    data = generate(tmp_path, 12)
    site = uuid4()
    for i, days in enumerate(
        [
            [[80], [160]],
            [[100], [130]],
            [[110, 150], [120]],
            [[115, 125]],
            [[120], [150, 115]],
            [[150], [110]],
            [[110], [125]],
        ]
    ):
        row = dict(data["observations"][i], CODE="2339-0", UNITS="mg/dL")
        for day, values in enumerate(days, 2):
            for hour, value in enumerate(values, 8):
                data["observations"].append(
                    dict(row, DATE=f"2024-03-0{day}T{hour:02}:00:00Z", VALUE=str(value))
                )
        data["observations"].extend(
            [dict(row, DATE=d, UNITS="wrong") for d in ("2024-03-01", "2024-04-01")]
        )
    data["observations"].append(data["observations"][-4])
    band = dict(GLU, op=">=", upper_op="<=", upper_value="130")
    for shift in (True, False):
        save(tmp_path, data)
        load.load(tmp_path, site, shift)

        def check(want, **options):
            both(
                site,
                {"anchor": MET, "all": [dict(band, when="after", **options)]},
                want,
            )

        check([1, 2, 3, 4, 5, 6])
        check([2, 3, 4, 5, 6], op=">", upper_op="<")
        check([1, 3, 4, 6], first=True)
        check([1, 2, 3, 5, 6], latest=True)
        check([1, 3, 4, 6], latest=True, within_days=2)
        check([1, 2, 3, 4, 6], min_count=2)
        check([1, 2, 4, 6], min_count=2, distinct_days=True)
        check([0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15], first=True, exclude=True)
        both(
            site,
            {"anchor": band, "all": [dict(MET, when="before", within_days=2)]},
            [1, 2, 3, 4, 6],
        )
        both(
            site,
            {"any": [dict(band, first=True), dict(band, latest=True)]},
            [1, 2, 3, 4, 5, 6],
        )
        for rows in data.values():
            rows.reverse()
        # Keep both()'s fixture position mapping constant.
        data["patients"].reverse()


def test_first_recount_bypasses_projection(group):
    # Damage only the primary lifetime index. A recount that used the
    # same index would silently authorize the wrong answer.
    with connect() as db, db.transaction(force_rollback=True):
        db.execute(
            "DELETE FROM quorum_private.events WHERE hospital=%s AND kind='first_lab' AND term='2339-0'",
            (group,),
        )
        p = Jsonb(Plan.parse({"all": [dict(GLU, first=True)]}).payload())
        assert db.execute(
            "SELECT quorum_private.decide(%s,%s,'check')", (group, p)
        ).fetchone()[0] == {"status": "unavailable"}


def test_identical_clauses_are_idempotent(group):
    assert len(Plan.parse({"any": [INS] * 8}).payload()["any"]) == 1
    both(group, {"any": [INS] * 8}, range(30))
    both(group, {"all": [INS], "any": [INS, MET]}, range(30))


def test_compact_occurrences_match_detailed_events(group):
    """Every shortcut must preserve membership, including ties and nested rules."""
    plans = [
        {"all": [INS]},
        {"any": [INS, MET], "sex": "F"},
        {"all": [dict(INS, exclude=True)]},
        {"all": [dict(INS, min_count=2)]},
        {"anchor": MET, "all": [dict(GLU, when="after")]},
        {"all": [dict(GLU, upper_op="<=", upper_value="120")]},
        {"all": [{"lab": "2339-0", "min_count": 2, "distinct_days": True}]},
        {"anchor": MET, "all": [dict(GLU, when="after", first=True)]},
        {"anchor": MET, "all": [dict(GLU, when="after", latest=True, within_days=90)]},
        *[
            {"all": [dict(GLU, value="150", op=op)]}
            for op in (">", ">=", "<", "<=", "=")
        ],
    ]
    with connect() as db:
        for plan in plans:
            payload = Jsonb(Plan.parse(plan).payload())
            results = []
            for enabled in (False, True):
                db.execute(
                    "UPDATE quorum_private.sites SET compact=%s WHERE hospital=%s",
                    (enabled, group),
                )
                results.extend(
                    db.execute(
                        "SELECT quorum_private.cohort(%s,%s),quorum_private.recount(%s,%s)",
                        (group, payload, group, payload),
                    ).fetchone()
                )
            assert all(ids == results[0] for ids in results)
        db.rollback()
