"""Regression cases with exact, hand-derived answers for unfamiliar folders."""

import csv
import sys
from decimal import Decimal
from uuid import uuid4

import pytest

from quorum import check, clean, cli, load
from quorum.store import connect
from tests.generate import generate


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("QUORUM_HOME", str(tmp_path_factory.mktemp("portable") / "home"))
        mp.delenv("DATABASE_URL", raising=False)
        mp.delenv("QUORUM_KEY_FILE", raising=False)
        yield


@pytest.fixture
def example(home, tmp_path, monkeypatch):
    site = uuid4()
    monkeypatch.setattr(
        sys, "argv", ["quorum", "--data", str(tmp_path), "--hospital", str(site)]
    )
    return tmp_path, site, generate(tmp_path)


def save(example):
    folder, _, data = example
    for name, items in data.items():
        with (folder / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=clean.HEADERS[name].split())
            writer.writeheader()
            writer.writerows(items)


@pytest.mark.parametrize(
    "source,index,change,want",
    [
        ("medications", 1, {"STOP": "2021-01-01T00:00:00Z"}, 12),
        ("medications", 12, {"STOP": "bad"}, 12),
        ("conditions", 1, {"START": "bad"}, 12),
        ("conditions", 1, {"STOP": "bad"}, 12),
        ("patients", 1, {"DEATHDATE": "bad"}, 12),
        ("medications", 1, {"DESCRIPTION": ""}, 12),
        ("medications", 1, {"CODE": "999992", "DESCRIPTION": "MetFORMIN 850 MG"}, 12),
        (
            "medications",
            1,
            {"CODE": "999991", "DESCRIPTION": "Glyburide 5 MG / metformin HCl 500 MG"},
            12,
        ),
        ("observations", 14, {"VALUE": "48"}, 12),
        ("observations", 1, {"VALUE": "48", "UNITS": "mmol/mol"}, 12),
        ("observations", 1, {"DATE": "2024-03-01T01:00:00+05:30"}, 12),
        ("observations", 1, {"VALUE": "6.1e0"}, 12),
        ("observations", 1, {"TYPE": ""}, 12),
        ("observations", 1, {"DATE": "2024-03-01"}, 12),
    ],
)
def test_recount(example, source, index, change, want):
    folder, site, data = example
    data[source][index].update(change)
    save(example)
    assert load.load(folder, site)[1] == want
    assert check.reference(folder) == want


def test_code_and_sex(example):
    folder, site, data = example
    data["patients"][0]["GENDER"] = "F"
    data["conditions"].append(dict(data["conditions"][0], CODE="123456789"))
    data["medications"].append(
        dict(data["medications"][0], CODE="999991", DESCRIPTION="Glyburide / Metformin")
    )
    save(example)
    load.load(folder, site)
    with connect() as db:
        assert db.execute(
            "select count(*) from quorum_private.records where hospital=%s and code='123456789' and disposition='kept'",
            (site,),
        ).fetchone() == (1,)
        assert db.execute(
            "select ingredients from quorum_private.records where hospital=%s and code='999991'",
            (site,),
        ).fetchone() == ("glyburide+metformin",)
        assert db.execute(
            "select sex from quorum_private.records where hospital=%s and source='patients' and position=1",
            (site,),
        ).fetchone() == ("F",)


def test_brand(example):
    folder, site, data = example
    data["medications"].append(
        dict(data["medications"][0], CODE="748962", DESCRIPTION="Camila 28 Day Pack")
    )
    save(example)
    load.load(folder, site)
    with connect() as db:
        assert db.execute(
            "select ingredients from quorum_private.records where hospital=%s and rule='brand' and disposition='kept'",
            (site,),
        ).fetchone() == ("norethindrone",)


def test_reference_does_not_follow_broken_mapping(example, monkeypatch):
    folder, site, data = example
    data["medications"][1].update(CODE="999991", DESCRIPTION="Metformin 500 MG")
    save(example)
    assert check.reference(folder) == 12
    original = load.events

    def broken(*args):
        for i, record in original(*args):
            if args[1] == "medications" and i == 2:
                record = ("aside", "drug", "bad mapping")
            yield i, record

    monkeypatch.setattr(load, "events", broken)
    with pytest.raises(ValueError, match="cohort disagreement"):
        load.load(folder, site)


def test_missing_header(example, capsys):
    folder, _, _ = example
    path = folder / "conditions.csv"
    path.write_text(
        path.read_text(encoding="utf-8").replace("STOP", "SecretMarker"),
        encoding="utf-8",
    )
    assert cli.main() == 1
    err = capsys.readouterr().err
    assert all(x in err for x in ["conditions.csv", "line 1", "column STOP", "restore"])
    assert "SecretMarker" not in err


def test_progress(example, capsys, monkeypatch):
    seen = []

    def fail(*args, **kwargs):
        seen.append(capsys.readouterr().err)
        raise ValueError

    monkeypatch.setattr(cli, "load", fail)
    assert cli.main() == 1
    assert "Starting" in seen[0]


def test_held(example, capsys):
    assert cli.main() == 0
    output = capsys.readouterr()
    assert "HbA1c results held: 5" in output.out
    assert "observations.csv" in output.err and "column UNITS" in output.err
    assert "FictionCanary" not in output.err


def test_range_and_conversion(example):
    folder, site, data = example
    for code, value, unit in [
        ("2339-0", "5", "mmol/L"),
        ("29463-7", "-4", "kg"),
        ("8310-5", "98.6", "[degF]"),
    ]:
        data["observations"].append(
            dict(data["observations"][1], CODE=code, VALUE=value, UNITS=unit)
        )
    save(example)
    load.load(folder, site)
    with connect() as db:
        result = dict(
            db.execute(
                "select code, measurement from quorum_private.records where hospital=%s and disposition='kept' and code in ('2339-0','29463-7','8310-5')",
                (site,),
            )
        )
        assert (
            result["8310-5"] == 37
            and abs(result["2339-0"] - Decimal(90)) < 1
            and "29463-7" not in result
        )


def test_bounds_for_every_test():
    assert set(clean.UNITS) == set(clean.BOUNDS)


def test_literal_cohort_is_separate(example):
    folder, site, data = example
    data["observations"][14]["VALUE"] = "48"
    save(example)
    literal, validated = check.file_cohorts(folder)
    assert len(literal) == 13 and len(validated) == 12
    report, answer = load.load(folder, site)
    assert report.literal_difference and answer == 12


def test_same_count_wrong_members(example, monkeypatch):
    folder, site, _ = example
    original = check.file_cohorts

    def wrong(folder):
        literal, members = original(folder)
        members.pop()
        members.add("InventedPerson-13")
        return literal, members

    monkeypatch.setattr(check, "file_cohorts", wrong)
    with pytest.raises(ValueError, match="cohort disagreement"):
        load.load(folder, site)


@pytest.mark.parametrize("code", ["861004", "861007", "861010", "860981", "861753"])
def test_code_only_products(example, code):
    folder, site, data = example
    data["medications"][1].update(CODE=code, DESCRIPTION="")
    save(example)
    assert load.load(folder, site)[1] == 12


def test_unmapped_product_is_accounted_for(example, capsys):
    folder, site, data = example
    data["medications"].append(
        dict(data["medications"][1], CODE="88888888", DESCRIPTION="SecretMarker")
    )
    save(example)
    report, answer = load.load(folder, site)
    assert answer == 12
    assert any(r[1:3] == ("aside", "drug") for r in report)
    assert "SecretMarker" not in capsys.readouterr().err
    with connect() as db:
        assert db.execute(
            "select code,ingredients from quorum_private.records where hospital=%s and rule='drug'",
            (site,),
        ).fetchone() == ("88888888", None)


@pytest.mark.parametrize(("value", "answer"), [("38", 11), ("39", 12)])
def test_ifcc_boundary(example, value, answer):
    folder, site, data = example
    data["observations"][1].update(VALUE=value, UNITS="mmol/mol")
    save(example)
    assert load.load(folder, site)[1] == answer
    with connect() as db:
        actual = db.execute(
            "select measurement,unit from quorum_private.records where hospital=%s and source='observations' and position=2",
            (site,),
        ).fetchone()
        assert actual == (Decimal(value) * Decimal("0.09148") + Decimal("2.152"), "%")


def test_unchanged_replay_still_verifies(example, monkeypatch):
    folder, site, _ = example
    load.load(folder, site)

    def unexpected(*args):
        pytest.fail("identical input rewritten")

    monkeypatch.setattr(load, "publish", unexpected)
    assert load.load(folder, site)[1] == 12
    with connect() as db:
        db.execute(
            "UPDATE quorum_private.records SET measurement=8 WHERE hospital=%s AND source='observations' AND position=1",
            (site,),
        )
    with pytest.raises(ValueError, match="row verification"):
        load.load(folder, site)


def test_invalid_csv_location(example, capsys):
    folder, _, _ = example
    with (folder / "medications.csv").open("a", encoding="utf-8") as f:
        f.write('"SecretMarker')
    assert cli.main() == 1
    err = capsys.readouterr().err
    assert "medications.csv, line 20, column record" in err
    assert "SecretMarker" not in err


@pytest.mark.parametrize(
    ("value", "want"),
    [
        ("5.700000000000000000000000000000000000000001", 12),
        ("5.699999999999999999999999999999999999999999", 11),
        ("6_0e-1", 11),
        ("6" + "0" * 180 + "e-180", 11),
        ("1e9999999", 11),
        ("-0.0000000000000000", 11),
        ("19.8", 12),
        ("25", 12),
        ("48", 11),
    ],
)
def test_precision(example, value, want):
    folder, site, data = example
    data["observations"][1]["VALUE"] = value
    save(example)
    assert load.load(folder, site)[1] == want


def test_trim_codes(example, capsys):
    folder, site, data = example
    for source in ("conditions", "observations", "medications"):
        row = data[source][1]
        row["CODE"] = "  " + row["CODE"] + "\t"
        row["DESCRIPTION"] = ""
    save(example)
    assert load.load(folder, site)[1] == 12
    assert capsys.readouterr().err.count("trimmed") == 3


def test_unfamiliar_lab_and_extremes(example):
    folder, site, data = example
    for code, val, unit in [
        ("998877-1", "3", "UnknownMarker"),
        ("Marker", "4", "%"),
        ("2160-0", "17", "mg/dL"),
        ("38483-4", "12", "mg/dL"),
        ("2339-0", "2400", "mg/dL"),
        ("4548-4", "180", "mmol/mol"),
    ]:
        data["observations"].append(
            dict(data["observations"][1], CODE=code, VALUE=val, UNITS=unit)
        )
    save(example)
    assert load.load(folder, site)[1] == 12
    with connect() as db:
        rows = db.execute(
            "select code, disposition, measurement, unit from quorum_private.records where hospital=%s and source='observations' order by position desc limit 6",
            (site,),
        ).fetchall()
    assert [r[1] for r in rows[:4]] == ["kept"] * 4
    assert rows[-1] == ("998877-1", "aside", None, None)
    assert "Marker" not in str(rows)


@pytest.mark.parametrize(
    "code,label",
    [
        ("860975", "Lisinopril 5 mg"),
        ("314076", "Glucophage"),
        ("860975", "metformin / sitagliptin"),
        ("314077", "Humalog"),
        ("106892", "insulin glargine"),
        ("860975", "glucovance"),
    ],
)
def test_contradictory_product(code, label):
    assert clean.product(code, label)[:2] == ("aside", "conflict")


def test_impossible_starts_and_conflicts(example):
    from tests.test_engine import both

    folder, site, data = example
    meds = data["medications"]
    meds[1].update(DESCRIPTION="Aspirin")
    meds[2].update(CODE="314076", DESCRIPTION="Metformin")
    # A pre-birth start must not displace a later valid first use.
    meds.append(dict(meds[3], START="2000-01-01"))
    for code, label in (("314077", "lisinopril"), ("99999", "unknown")):
        meds.append(
            dict(meds[4], CODE=code, DESCRIPTION=label, START="2024-03-03", STOP="bad")
        )
    data["patients"][4]["DEATHDATE"] = "2024-03-02"
    data["conditions"][5].update(START="2000-01-01")
    data["patients"][6]["DEATHDATE"] = "2024-04-01"
    save(example)
    report, count = load.load(folder, site)
    assert count == 8
    assert report.literal_difference
    assert (
        sum(
            n
            for src, _, rule, _, n in report
            if src == "medications" and rule == "chronology"
        )
        == 3
    )
    for rule in [
        {"drug": "lisinopril"},
        {"product": "314076"},
        {"product": "314077"},
        {"product": "99999"},
        {"drug": "aspirin"},
    ]:
        both(site, {"all": [rule]}, [])
    from quorum.plan import BRIEF

    both(site, BRIEF, [0, 3, 6, 7, 8, 9, 10, 11])


@pytest.mark.parametrize(
    "stamp",
    [
        "2024-03-01T25:00:00Z",
        "2024-03-01Tinvalid",
        "2024-03-01 11:60",
        "2024-03-01T10:15:00+05:77",
        "2024-W09-5",
    ],
)
def test_whole_timestamp(stamp):
    assert clean.calendar(stamp) is check.written(stamp) is None
    for parse in (clean.calendar, check.written):
        assert parse("2024-03-01T00:01:02.34+05:30") == parse("2024-03-01")


def test_nonprescription_labels(example):
    folder, site, data = example
    for index, label in enumerate(
        ("no metformin", "allergic to metformin", "Metformin refused"), 1
    ):
        data["medications"][index].update(DESCRIPTION=label)
    data["observations"][4]["DATE"] = "2024-03-01T33:00:00"
    save(example)
    assert load.load(folder, site)[1] == 8
    assert clean.product("106892", "Insulin pump")[1] == "conflict"
    assert clean.product("999999", "Insulin pen needle")[1] == "conflict"
    assert clean.product("860975", "Metformin hydrochloride")[0] == "kept"
