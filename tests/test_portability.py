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
        with (folder / (name + ".csv")).open("w", newline="") as f:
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
    path.write_text(path.read_text().replace("STOP", "SecretMarker"))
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
