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
        assert "no matching event" in str(
            post(port, {"all": [dict(INS, exclude=True)]})["limitations"]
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
