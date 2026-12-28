"""Use only invented inputs, including for HTTP and database permission tests."""

import csv
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
from threading import Barrier, Thread
from uuid import uuid4

import psycopg
import pytest

from quorum import cli, load
from quorum.access import login, provision, reader, reader_url
from quorum.api import Server
from quorum.clean import HEADERS
from quorum.landing import examples
from quorum.plan import BRIEF
from quorum.store import connect
from tests.generate import generate as base_records


@pytest.fixture(scope="module", autouse=True)
def isolated(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("QUORUM_HOME", str(tmp_path_factory.mktemp("query") / "home"))
        for key in ("DATABASE_URL", "QUORUM_KEY_FILE", "QUORUM_API_DATABASE_URL"):
            mp.delenv(key, raising=False)
        yield


def save(folder, data):
    for name, rows in data.items():
        with (folder / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=HEADERS[name].split())
            writer.writeheader()
            writer.writerows(rows)


def generate(folder, adults):
    # Keep every published denominator at least ten away from the brief.
    data = base_records(folder, adults)
    for i in range(10):
        key = f"Extra-{i}"
        data["patients"].append(dict(data["patients"][0], Id=key))
        for source in ("conditions", "medications", "observations"):
            row = dict(data[source][0], PATIENT=key)
            if source == "observations":
                row["VALUE"] = "4"
            data[source].append(row)
    save(folder, data)
    return data


def condition(code):
    return {"all": [{"diagnosis": code}]}


@pytest.fixture
def site(tmp_path):
    return create_site(tmp_path)


def create_site(tmp_path, with_sex=False):
    hospital = uuid4()
    data = generate(tmp_path, 40)
    for i in range(40):
        if with_sex:
            data["patients"][i]["GENDER"] = "F" if i < 10 else "M"
        for code, subset in [
            ("100", range(10)),
            ("101", range(11)),
            ("102", range(1, 11)),
            ("103", range(9)),
            ("104", range(10, 20)),
            ("105", range(20)),
            ("106", range(39)),
            ("107", range(19)),
            ("108", range(5, 15)),
        ]:
            if i in subset:
                data["conditions"].append(dict(data["conditions"][i], CODE=code))
        if i < 10:
            data["medications"].append(
                dict(
                    data["medications"][i], CODE="999888", DESCRIPTION="UnmappedMarker"
                )
            )
            data["observations"].append(dict(data["observations"][i], CODE="987654-3"))
    save(tmp_path, data)
    load.load(tmp_path, hospital)
    provision(hospital)
    return hospital


@contextmanager
def serving(site):
    with Server(site, 0, demo=True) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def demo_cookie(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request(
            "POST",
            "/demo",
            json.dumps({"role": "researcher"}),
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        assert response.status == 200
        return response.getheader("Set-Cookie").split(";")[0]
    finally:
        conn.close()


def post(port, body, status=200):
    conn = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request(
            "POST",
            "/questions",
            body if type(body) is bytes else json.dumps(body),
            {"Content-Type": "application/json", "Cookie": demo_cookie(port)},
        )
        response = conn.getresponse()
        assert response.status == status
        assert response.getheader("Cache-Control") == "no-store"
        return json.loads(response.read())
    finally:
        conn.close()


def history(site):
    """Load and request decisions only. Page reservations have their own tests."""
    with connect() as db:
        return db.execute(
            "SELECT source,reason,difference FROM quorum_private.decisions WHERE hospital=%s AND source <> 'example' ORDER BY decided_at",
            (site,),
        ).fetchall()


def test_seed_and_refusals(site):
    with serving(site) as port:
        refusals = [post(port, condition(c)) for c in ("999", "103", "106")]
        assert refusals[0] == refusals[1]
        assert refusals[2] == {
            "status": "refused",
            "reason": "Too close to another group.",
        }
        assert (
            set(refusals[0]) == {"status", "reason"}
            and refusals[0]["status"] == "refused"
        )
        assert history(site) == [
            ("load", "released", None),
            ("api", "below_minimum", None),
            ("api", "below_minimum", None),
            ("api", "small_difference", 1),
        ]
        assert post(port, BRIEF)["count"] == 40
        assert post(port, condition("100"))["count"] == 10
        assert post(port, condition("102")) == refusals[2]  # a swap, same size
        assert history(site)[-1][-1] == 2
        assert post(port, condition("107")) == refusals[2]  # nine different
        assert post(port, condition("105"))["count"] == 20  # ten different
        assert post(port, condition("104"))["count"] == 10  # disjoint
        assert post(port, condition("108"))["count"] == 10  # symmetric difference ten


@contextmanager
def new_process(site):
    # Independent HTTP servers, one shared test cluster. No loader credentials.
    with subprocess.Popen(
        [
            sys.executable,
            "-c",
            "from quorum.api import main; raise SystemExit(main())",
            "--demo",
            "--no-browser",
            "--port",
            "0",
            "--hospital",
            str(site),
        ],
        env={**os.environ, "QUORUM_API_DATABASE_URL": reader_url()},
        stdout=subprocess.PIPE,
        text=True,
    ) as server:
        try:
            line = server.stdout.readline()
            assert line.startswith("Local synthetic question API")
            yield int(line.split()[-1])
        finally:
            server.terminate()
            server.wait(timeout=10)


def test_simultaneous_and_restart(site):
    gate = Barrier(2)

    def request(port, code):
        gate.wait(timeout=10)
        return post(port, condition(code))

    for iteration in range(2):
        with (
            new_process(site) as a,
            new_process(site) as b,
            ThreadPoolExecutor(max_workers=2) as workers,
        ):
            answers = list(workers.map(request, [a, b], ["100", "101"]))
            assert sorted(a["status"] for a in answers) == ["refused", "released"]
            if iteration == 0:
                first = answers
            else:
                assert answers == first
    with connect() as db:
        assert db.execute(
            "select count(*) from quorum_private.releases where hospital=%s", (site,)
        ).fetchone() == (2,)


def test_coverage_and_novel_plan(tmp_path):
    site = create_site(tmp_path, with_sex=True)
    with serving(site) as port:
        for event, notice in [
            ({"product": "999888"}, "ingredient"),
            ({"lab": "987654-3"}, "occurrence"),
        ]:
            answer = post(port, {"all": [event]})
            assert answer["count"] == 10 and notice in str(answer["limitations"])
        assert "UnmappedMarker" not in str(answer)
        novel = {
            "anchor": {"diagnosis": "44054006"},
            "min_age": 18,
            "max_age": 18,
            "sex": "F",
            "all": [
                {"drug": "metformin", "when": "before"},
                {
                    "lab": "4548-4",
                    "unit": "%",
                    "op": ">=",
                    "value": 6.1,
                    "when": "before",
                },
            ],
        }
        answer = post(port, novel)
        assert answer["count"] == 10 and answer["verified"]
        assert answer["held_tests"] == ["4548-4"]
        assert "units" in str(answer["limitations"])
        assert post(port, {"sex": "M"})["count"] == 30
        assert (
            post(
                port,
                {"all": [{"lab": "987654-3", "op": ">", "value": 0, "unit": "%"}]},
                422,
            )["status"]
            == "invalid plan"
        )


def test_isolation(site, tmp_path):
    other = uuid4()
    generate(tmp_path, 9)
    load.load(tmp_path, other)
    provision(other)
    with serving(site) as a, serving(other) as b:
        assert post(a, BRIEF)["count"] == 40
        assert post(b, BRIEF)["status"] == "refused"
        assert (
            post(b, {**BRIEF, "hospital": str(site)}, 422)["status"] == "invalid plan"
        )
    for table in ("identities", "records", "releases", "decisions", "sites", "readers"):
        with reader(reader_url(), site) as db:
            assert db.execute("select session_user,current_user").fetchone() == (
                login(site),
                login(site),
            )
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.execute("select * from quorum_private." + table)
    assert history(other) == [
        ("load", "below_minimum", None),
        ("api", "below_minimum", None),
    ]


def test_reload_and_cli(tmp_path, monkeypatch, capsys):
    hospital = uuid4()
    monkeypatch.setattr(
        sys, "argv", ["quorum", "--data", str(tmp_path), "--hospital", str(hospital)]
    )
    generate(tmp_path, 12)
    for _ in range(2):
        assert cli.main() == 0
        assert "Research answer: 12" in capsys.readouterr().out
        provision(hospital)
        with serving(hospital) as port:
            assert post(port, BRIEF)["count"] == 12
    generate(tmp_path, 13)
    assert cli.main() == 0
    out = capsys.readouterr().out
    assert (
        out.index("Verified answer: 13 patients")
        < out.index("Researchers cannot see")
        < out.index("patients.csv")
        and "Research answer: 13" not in out
    )
    with serving(hospital) as port:
        assert post(port, BRIEF)["status"] == "refused"
    assert history(hospital)[-2:] == [
        ("load", "small_difference", 1),
        ("api", "small_difference", 1),
    ]
    generate(tmp_path, 9)
    assert cli.main() == 0
    assert "Research answer: suppressed" in capsys.readouterr().out
    with serving(hospital) as port:
        assert post(port, BRIEF)["status"] == "refused"
    data = generate(tmp_path, 13)
    for name, rows in data.items():
        for row in rows:
            key = "Id" if name == "patients" else "PATIENT"
            row[key] = "New-" + row[key]
    save(tmp_path, data)
    assert cli.main() == 0
    assert "Research answer: 13" in capsys.readouterr().out
    with serving(hospital) as port:
        assert post(port, BRIEF)["count"] == 13
    generate(tmp_path, 13)
    assert cli.main() == 0
    assert "Verified answer: 13 patients" in capsys.readouterr().out


def test_verifier_disagrees_same_size(site, request):
    # Corrupt the verifier after reserving the page, as in a running demo.
    examples(site)
    with connect() as db:
        before = db.execute(
            "SELECT count(*) FROM quorum_private.releases WHERE hospital=%s", (site,)
        ).fetchone()
    # Ordinary loads no longer reinstall functions in this shared test cluster.
    with connect() as db:
        original = db.execute(
            "SELECT pg_get_functiondef('quorum_private.recount(uuid,jsonb)'::regprocedure)"
        ).fetchone()[0]

    def restore():
        with connect() as db:
            db.execute(original)

    request.addfinalizer(restore)
    with connect() as db:
        db.execute("""CREATE OR REPLACE FUNCTION quorum_private.recount(site uuid,p jsonb)
        RETURNS uuid[] LANGUAGE sql STABLE AS $$
        SELECT array_agg(patient ORDER BY patient) FROM
            (SELECT patient FROM quorum_private.records WHERE hospital=site AND source='patients'
            ORDER BY position DESC LIMIT 10) other $$""")
    with serving(site) as port:
        answer = post(port, condition("100"), 503)
        assert "count" not in answer and answer["status"] == "unavailable"
    assert history(site)[-1][1] == "membership_mismatch"
    with connect() as db:
        assert (
            db.execute(
                "select count(*) from quorum_private.releases where hospital=%s",
                (site,),
            ).fetchone()
            == before
        )


def test_relative_days_and_boundaries(tmp_path):
    site = uuid4()
    data = generate(tmp_path, 24)
    # Add a same-day test AND a later one for every matching person.
    for i in range(10):
        for day in ("2024-02-29", "2024-03-02"):
            data["observations"].append(
                dict(
                    data["observations"][i],
                    CODE="2339-0",
                    UNITS="mg/dL",
                    VALUE="95.0",
                    DATE=day,
                )
            )
    # An unrelated unsupported observation must not change the answer's coverage.
    data["observations"].append(dict(data["observations"][0], CODE="SecretMarker"))
    save(tmp_path, data)
    load.load(tmp_path, site)
    provision(site)
    with serving(site) as port:
        for when, op, value, want in [
            ("same", "=", 95, 10),
            ("before", "<=", 95, None),
            ("on_or_before", "<", 96, 10),
            ("on_or_after", ">", 95, None),
            ("after", ">=", 95, 10),
            ("any", "<", 95, None),
        ]:
            answer = post(
                port,
                {
                    "anchor": {"product": "860975"},
                    "all": [
                        {
                            "lab": "2339-0",
                            "when": when,
                            "unit": "mg/dL",
                            "op": op,
                            "value": value,
                        }
                    ],
                },
            )
            assert answer.get("count") == want
            if want:
                assert answer["limitations"] == []
            else:
                assert answer["status"] == "refused"


def test_snapshot_and_release_rollback(tmp_path, monkeypatch):
    site = uuid4()
    generate(tmp_path, 12)
    load.load(tmp_path, site)
    provision(site)
    generate(tmp_path, 30)
    seed = load.seed

    def abort(*args):
        assert seed(*args)
        raise RuntimeError("simulated interruption")

    monkeypatch.setattr(load, "seed", abort)
    with pytest.raises(RuntimeError, match="interruption"):
        load.load(tmp_path, site)
    assert history(site) == [("load", "released", None)]
    with serving(site) as port:
        assert post(port, BRIEF)["count"] == 12
    with connect() as db:
        assert db.execute(
            "select count(*) from quorum_private.releases where hospital=%s", (site,)
        ).fetchone() == (1,)


def test_first_exclusion_and_known_groups(tmp_path):
    hospital = uuid4()
    data = generate(tmp_path, 40)
    for row in data["patients"][:20]:
        row["GENDER"] = "F"
    data["conditions"].append(dict(data["conditions"][0], CODE="999"))
    save(tmp_path, data)
    never = {"all": [{"diagnosis": "999", "exclude": True}]}
    for _ in range(2):
        load.load(tmp_path, hospital)
        with serving(hospital) as port:
            assert post(port, never)["status"] == "refused"
            assert post(port, dict(never, sex="F"))["status"] == "refused"
            # 20 + 35 (other sex group) - 54 (linked prescriptions) = 1.
            assert post(port, {"sex": "F"})["status"] == "refused"
            assert history(hospital)[-1][1] == "small_combination"
    with connect() as db:
        assert db.execute(
            "SELECT count(*)=count(DISTINCT members) FROM quorum_private.background WHERE hospital=%s",
            (hospital,),
        ).fetchone()[0]


def test_brief_too_close_to_population(tmp_path):
    hospital = uuid4()
    base_records(tmp_path, 40)
    report, count = load.load(tmp_path, hospital)
    assert count == 40 and not report.released


def test_old_population_survives_replacement(tmp_path):
    hospital = uuid4()
    data = generate(tmp_path, 40)
    # Keep all the published event groups far away from both populations.
    for i in range(30):
        data["patients"].append(dict(data["patients"][0], Id=f"WithoutEvents-{i}"))
    save(tmp_path, data)
    load.load(tmp_path, hospital)
    # A replacement brings in a new group. The next candidate is far from
    # today's population but one person away from the earlier population.
    data["conditions"].append(dict(data["conditions"][0], CODE="999"))
    for i in range(15):
        key = f"Arrival-{i}"
        data["patients"].append(dict(data["patients"][0], Id=key))
        data["conditions"].append(dict(data["conditions"][0], PATIENT=key, CODE="999"))
    save(tmp_path, data)
    load.load(tmp_path, hospital)
    with serving(hospital) as port:
        assert (
            post(port, {"all": [{"diagnosis": "999", "exclude": True}]})["status"]
            == "refused"
        )
        assert history(hospital)[-1] == ("api", "small_difference", 1)


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 0, 1), (1, 2, 0)])
@pytest.mark.parametrize("overlap", [False, True])
def test_three_way_subtraction(tmp_path, order, overlap):
    # Two groups of twelve. The third is either their union minus one,
    # or their union when the two groups share one member.
    hospital = uuid4()
    data = generate(tmp_path, 60)
    for j, group in enumerate(
        [range(12), range(11 if overlap else 12, 23 if overlap else 24), range(23)]
    ):
        for i in group:
            data["conditions"].append(dict(data["conditions"][i], CODE=str(500 + j)))
    save(tmp_path, data)
    load.load(tmp_path, hospital)
    for index in order[:2]:
        with serving(hospital) as port:
            assert post(port, condition(str(500 + index)))["status"] == "released"
    load.load(tmp_path, hospital)
    with serving(hospital) as port:
        assert post(port, condition(str(500 + order[-1]))) == {
            "status": "refused",
            "reason": "Too close to another group.",
        }
        assert post(port, condition("999")) == {
            "status": "refused",
            "reason": "Privacy rules prevent release.",
        }
    assert history(hospital)[-2][1] == "small_combination"


def test_reject_stale_count_rules(site):
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.sites SET count_revision=NULL WHERE hospital=%s",
            (site,),
        )
    with serving(site) as port:
        assert post(port, BRIEF, 503)["status"] == "unavailable"
    assert history(site) == [("load", "released", None)]
