"""Exercise the real CSV rules and release decision without publishing test data."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from psycopg.types.json import Jsonb

from .clean import HEADERS, events, parents, read
from .diagnostic import InputIssue, reporter
from .plan import Plan


class Quiet:
    def warn(self, *args):
        # Do not mix fixture locations into operator diagnostics.
        pass


def checks(db, key):
    state = reporter.set(Quiet())
    try:
        with TemporaryDirectory() as temp, db.transaction(force_rollback=True):
            return exercise(db, Path(temp), key)
    finally:
        reporter.reset(state)


def exercise(db, folder, key):
    site = uuid4()
    db.execute(
        "INSERT INTO quorum_private.sites(hospital,key_tag,snapshot_digest) VALUES (%s,sha256(''),sha256(''))",
        (site,),
    )
    lab = {
        "PATIENT": "fixture",
        "DATE": "2024-03-01",
        "CODE": "4548-4",
        "TYPE": "numeric",
        "VALUE": "6",
        "UNITS": "%",
    }
    cases = {
        "patients": [{"Id": "fixture", "BIRTHDATE": "2000-01-01"}],
        "medications": [
            {
                "PATIENT": "fixture",
                "CODE": "860975",
                "DESCRIPTION": "Metformin",
                "START": "2024-02-30",
            }
        ],
        "conditions": [
            {"PATIENT": "unlinked", "CODE": "44054006", "START": "2024-03-01"}
        ],
        "observations": [dict(lab, UNITS="kg"), lab, lab, dict(lab, DATE="2024-02-30")],
    }
    labels = {
        ("observations", 1): "HbA1c reported in kg",
        ("observations", 3): "The same lab row sent twice",
        ("observations", 4): "A test on 30 February",
        ("medications", 1): "A prescription starting on 30 February",
        ("conditions", 1): "A diagnosis without a matching patient",
    }
    for source, rows in cases.items():
        with (folder / (source + ".csv")).open(
            "w", encoding="utf-8", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=HEADERS[source].split())
            writer.writeheader()
            writer.writerows(rows)
    patients, people = parents(folder, db, site, key, True)
    results = []
    with db.cursor().copy("COPY quorum_private.records FROM STDIN") as copy:
        for source in cases:
            entries = (
                patients.items()
                if source == "patients"
                else events(folder, source, people, site, key)
            )
            for pos, values in entries:
                row = (site, source, pos, *values)
                copy.write_row(row + (None,) * (16 - len(row)))
                if label := labels.get((source, pos)):
                    outcome, rule, reason = values[:3]
                    results.append(
                        {
                            "file": source + ".csv",
                            "input": label,
                            "outcome": outcome,
                            "rule": rule,
                            "reason": reason,
                        }
                    )

    (folder / "patients.csv").write_text("Id\n")
    try:
        list(read(folder, "patients"))
    except InputIssue:
        results.append(
            {
                "file": "patients.csv",
                "input": "A required column is missing",
                "outcome": "Load stopped",
                "rule": "Header",
                "reason": "The reader rejected the file before publication.",
            }
        )
    else:
        raise ValueError("missing header accepted")

    db.execute("SELECT quorum_private.project(%s)", (site,))
    plan = Plan.parse(
        {"all": [{"lab": "4548-4", "op": "=", "value": "6", "unit": "%"}]}
    )
    decision = db.execute(
        "SELECT quorum_private.decide(%s,%s,'check',%s::uuid[])",
        (site, Jsonb(plan.payload()), [people["fixture"][0]]),
    ).fetchone()[0]
    if decision["status"] != "refused" or db.execute(
        "SELECT reason FROM quorum_private.decisions WHERE hospital=%s", (site,)
    ).fetchone() != ("below_minimum",):
        raise ValueError("privacy check failed")
    results.append(
        {
            "file": "Research question",
            "input": "Who had an HbA1c of exactly 6% in a one-person fixture?",
            "outcome": "Refused",
            "rule": "Minimum group size",
            "reason": decision["reason"],
        }
    )
    return results
