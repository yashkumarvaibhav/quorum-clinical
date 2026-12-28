import sys
from uuid import uuid4

import pytest

from quorum import cli, load
from quorum.store import connect, home, local_database
from tests.generate import generate


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("QUORUM_KEY_FILE", raising=False)
    folder = tmp_path / "synthetic"
    return folder, uuid4(), generate(folder)


def snapshot(site):
    with connect() as db:
        return db.execute(
            "select * from quorum_private.records where hospital=%s order by source,position",
            (site,),
        ).fetchall()


def test_load(sample):
    folder, site, data = sample
    report, answer = load.load(folder, site)
    assert answer == 12
    first = snapshot(site)
    for source, rows in data.items():
        assert sum(n for name, *_, n in report if name == source) == len(rows)
        assert [r[2] for r in first if r[1] == source] == list(range(1, len(rows) + 1))
    assert all(r[4] and r[5] for r in first)
    assert {r[4] for r in first if r[3] == "aside"} == {
        "parent",
        "unit",
        "number",
        "date",
        "protein",
    }
    assert sum(r[3] == "removed" for r in first) == 1
    held = [r for r in first if r[4] == "protein"]
    assert len(held) == 2
    panel = [r for r in first if r[14] == held[0][14]]
    assert {(r[10], str(r[12]), r[13]) for r in panel} == {
        ("2885-2", "72.0", "g/dL"),
        ("10834-0", "2.9", "g/L"),
        ("1751-7", "4.3", "g/dL"),
    }
    assert load.load(folder, site) == (report, answer)
    assert snapshot(site) == first
    assert load.load(folder, site, False) == (report, answer)
    plain = snapshot(site)
    for a, b in zip(first, plain, strict=True):
        assert a[6] == b[6] and a[9] == b[9]
        if a[7]:
            assert a[7] != b[7]
    for patient in {r[6] for r in first if r[6] and r[7]}:
        assert (
            len(
                {
                    (a[7] - b[7]).days
                    for a, b in zip(first, plain, strict=True)
                    if a[6] == patient and a[7]
                }
            )
            == 1
        )


@pytest.mark.parametrize("fault", ["swap", "interrupted", "oracle"])
def test_replacement_is_atomic(sample, monkeypatch, fault):
    folder, site, _ = sample
    load.load(folder, site)
    before = snapshot(site)
    generate(folder, adults=14)
    original = load.publish

    def corrupt(db, site):
        if fault == "interrupted":
            db.execute("DELETE FROM quorum_private.records WHERE hospital=%s", (site,))
            raise ValueError("interrupted")
        original(db, site)
        db.execute(
            """UPDATE quorum_private.records SET measurement=CASE measurement WHEN 6.1 THEN 6.5 ELSE 6.1 END
        WHERE hospital=%s AND source='observations' AND disposition='kept'
        AND patient=(SELECT patient FROM quorum_private.records WHERE hospital=%s AND source='observations' AND position=1)
        AND code='4548-4'""",
            (site, site),
        )

    if fault == "oracle":
        monkeypatch.setattr(load, "reference", lambda folder: -1)
    else:
        monkeypatch.setattr(load, "publish", corrupt)
    with pytest.raises(
        ValueError,
        match={
            "swap": "row verification",
            "interrupted": "interrupted",
            "oracle": "cohort disagreement",
        }[fault],
    ):
        load.load(folder, site)
    assert snapshot(site) == before
    with connect() as db:
        assert db.execute("select count(*) from quorum_private.identities").fetchone()[
            0
        ] == len({r[6] for r in before if r[6]})


def test_cli_privacy_and_sites(sample, monkeypatch, capsys):
    folder, site, _ = sample
    generate(folder, adults=9)
    monkeypatch.setattr(
        sys, "argv", ["quorum", "--data", str(folder), "--hospital", str(site)]
    )
    assert cli.main() == 0
    output = capsys.readouterr()
    assert "Research answer: suppressed" in output.out
    with connect() as db:
        tables = [
            list(db.execute("select * from quorum_private." + name))
            for name in ("sites", "identities", "records")
        ]
    for marker in [
        "InventedPerson",
        "UnparseableMarker",
        "MissingPatientMarker",
        "FictionCanary",
        "SampleSurname",
        "999-88-4321",
        "987 Example Plaza",
        "PayerMarker",
        "VisitMarker",
        "SecretDriverXYZ",
        "NeverPersistABC",
        "Pretendville",
        "12.34567891",
    ]:
        assert marker not in str(tables) + str(output)
    original = snapshot(site)
    second = uuid4()
    generate(folder, adults=10)
    # Connection.info.dsn deliberately strips even an empty password.
    monkeypatch.setenv("DATABASE_URL", local_database(home()))
    assert load.load(folder, second)[1] == 10
    assert original == snapshot(site)
    assert not {r[6] for r in original if r[6]} & {r[6] for r in snapshot(second)}
    (folder / "observations.csv").write_text("FictionCanary")
    assert cli.main() == 1
    assert "FictionCanary" not in str(capsys.readouterr())
    assert original == snapshot(site)


def test_swapped_before_copy(sample, monkeypatch):
    folder, site, _ = sample
    original = load.events

    def swapped(*args):
        for i, record in original(*args):
            if args[1] == "observations" and i in (1, 18):
                record = (*record[:9], "6.5" if i == 1 else "6.1", *record[10:])
            yield i, record

    monkeypatch.setattr(load, "events", swapped)
    with pytest.raises(ValueError, match="source measurement"):
        load.load(folder, site)


@pytest.mark.parametrize("field", [4, 5, 6])
def test_date_check_rejects_bad_projection(sample, monkeypatch, field):
    from datetime import timedelta

    folder, site, _ = sample
    original = load.events

    def corrupt(*args):
        for i, record in original(*args):
            if args[1] == "conditions" and i == 1:
                values = list(record)
                values[field] = 99 if field == 6 else values[4] + timedelta(days=1)
                record = tuple(values)
            yield i, record

    monkeypatch.setattr(load, "events", corrupt)
    with pytest.raises(ValueError, match="date shift|date coverage|age verification"):
        load.load(folder, site)
    assert not snapshot(site)


def test_birthday_and_rules(sample, monkeypatch):
    import csv
    from datetime import timedelta

    from quorum import clean

    folder, site, data = sample
    # On 1 March 2023 someone born on 1 March 2004 is 19. Moving
    # both dates one day back yields 29 February 2004 and 28 February 2023.
    monkeypatch.setattr(clean, "shifted_offset", lambda *args: timedelta(days=-1))
    data["patients"][0]["BIRTHDATE"] = "2004-03-01"
    data["conditions"][0]["START"] = "2023-03-01"
    data["medications"].append(
        dict(data["medications"][0], CODE="748962", DESCRIPTION="Camila")
    )
    data["observations"].append(
        dict(data["observations"][0], CODE="1742-6", UNITS="[iU]/L")
    )
    data["observations"].append(
        dict(data["observations"][0], CODE="33914-3", UNITS="mL/min")
    )
    for source, rows in data.items():
        with (folder / (source + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=clean.HEADERS[source].split())
            writer.writeheader()
            writer.writerows(rows)
    report, _ = load.load(folder, site)
    assert {"brand", "enzyme", "index"} <= {r[2] for r in report}
    with connect() as db:
        day, age = db.execute(
            "SELECT day,age FROM quorum_private.records WHERE source='conditions' AND position=1"
        ).fetchone()
        assert str(day) == "2023-02-28" and age == 19
        assert db.execute(
            "select recorded_gap>proposed_gap from quorum_private.protein_evidence"
        ).fetchone() == (True,)


def test_panel_after_death_keeps_evidence(sample):
    import csv

    from quorum.clean import HEADERS

    folder, site, data = sample
    patients = data["patients"]
    patients[0]["DEATHDATE"] = "2024-02-29"
    with (folder / "patients.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS["patients"].split())
        writer.writeheader()
        writer.writerows(patients)
    report, answer = load.load(folder, site)
    assert answer == 11
    assert sum(r[-1] for r in report if r[2] == "protein_chronology") == 2
    with connect() as db:
        assert db.execute(
            "select count(*) from quorum_private.protein_evidence"
        ).fetchone() == (1,)
        assert db.execute(
            "select count(*) from quorum_private.records where panel is not null and disposition='kept'"
        ).fetchone() == (0,)
