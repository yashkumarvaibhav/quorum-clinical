"""One atomic, verified snapshot per hospital."""

from collections import Counter
from hashlib import sha256
from tempfile import TemporaryFile

from .check import check_source, reference
from .clean import SOURCES, events, parents
from .diagnostic import Reporter, progress, reporter
from .store import connect, initialize, secret

ANSWER = """
WITH candidates AS (
    SELECT patient,
           source='medications' AND 'metformin'=ANY(string_to_array(ingredients,'+')) AS drug,
           source='conditions' AND code='44054006' AS diagnosis,
           source='observations' AND code='4548-4' AND unit='%%' AND measurement>5.7 AS high,
           day, age
    FROM quorum_private.records
    WHERE hospital=%(site)s AND disposition='kept'
      AND (source='medications' OR code IN ('44054006','4548-4'))
)
SELECT count(*),array_agg(patient) FROM (
    SELECT patient FROM candidates
    GROUP BY patient
    HAVING bool_or(diagnosis)
       AND min(age) FILTER (WHERE drug) >= 18
       AND NOT bool_or(drug AND day IS NOT NULL AND age IS NULL)
       AND max(day) FILTER (WHERE high) > min(day) FILTER (WHERE drug)
) eligible
"""


def encode(values):
    # Only static vocabulary, checked numbers, UUIDs and calendar fields reach here.
    # The only decimal column is measurement. PostgreSQL prints it in fixed
    # notation, including trailing zeros. Other fields are closed vocabularies.
    if values[12] is not None and not isinstance(values[12], str):
        values = (*values[:12], format(values[12], "f"), *values[13:])
    return ("\t".join(r"\N" if v is None else str(v) for v in values) + "\n").encode()


def stage(db, folder, site, key, shift, expected):
    progress("Checking patients.csv and linking private identities")
    patients, people = parents(folder, db, site, key, shift)
    counts = Counter()
    digest = sha256()
    with db.cursor().copy("COPY pg_temp.stage FROM STDIN") as copy:
        for name in sorted(SOURCES):
            progress(f"Staging {name}.csv")
            prefix = str(site)
            buffer = bytearray()
            records = (
                sorted(patients.items())
                if name == "patients"
                else events(folder, name, people, site, key)
            )
            for position, values in records:
                row = (prefix, name, position, *values)
                line = encode(row + (None,) * (16 - len(row)))
                buffer.extend(line)
                if len(buffer) >= 262144:
                    digest.update(buffer)
                    expected.write(buffer)
                    copy.write(bytes(buffer))
                    buffer.clear()
                counts[name] += 1
                if position % 200000 == 0:
                    progress(f"  {name}.csv: {position:,} records staged")
            if buffer:
                digest.update(buffer)
                expected.write(buffer)
                copy.write(bytes(buffer))
    expected.seek(0)
    for source in sorted(SOURCES):
        progress(f"Checking source positions in {source}.csv")
        check_source(folder, source, expected, people)
    if expected.read(1):
        raise ValueError("source length mismatch")
    return counts, people, digest.digest()


def verify(db, site, expected):
    """Compare every projected field in source-position order, including exceptions."""
    expected.seek(0)
    for name in sorted(SOURCES):
        with db.cursor().copy(
            """
            COPY (SELECT * FROM quorum_private.records
                  WHERE hospital=%s AND source=%s ORDER BY position) TO STDOUT
        """,
            (site, name),
        ) as stream:
            for actual in stream:
                if bytes(actual) != expected.readline():
                    raise ValueError("row verification failed")
    if expected.read(1):
        raise ValueError("missing projected row")


def publish(db, site):
    db.execute("DELETE FROM quorum_private.records WHERE hospital=%s", (site,))
    db.execute("INSERT INTO quorum_private.records SELECT * FROM pg_temp.stage")


def load(folder, site, shift=True):
    token = reporter.set(Reporter())
    try:
        return run(folder, site, shift)
    finally:
        reporter.reset(token)


class Report(list):
    held: int
    held_by_test: dict
    literal_difference: bool


def run(folder, site, shift):
    key = secret()
    with connect() as db, TemporaryFile() as expected:
        initialize(db, site, key)
        counts, people, digest = stage(db, folder, site, key, shift, expected)
        report = db.execute("""
            SELECT source,disposition,rule,reason,count(*)
            FROM pg_temp.stage GROUP BY 1,2,3,4 ORDER BY 1,2,3
        """).fetchall()
        for name in SOURCES:
            if sum(r[-1] for r in report if r[0] == name) != counts[name]:
                raise ValueError("unbalanced ledger")
        report = Report(report)
        report.held_by_test = dict(
            db.execute("""
            SELECT code,count(*) FROM pg_temp.stage
            WHERE source='observations' AND code IS NOT NULL AND disposition='aside'
            GROUP BY code
        """)
        )
        report.held = report.held_by_test.get("4548-4", 0)
        progress("Recounting the research cohort from CSV files")
        independent = reference(folder)
        saved = db.execute(
            "SELECT snapshot_digest FROM quorum_private.sites WHERE hospital=%s",
            (site,),
        ).fetchone()[0]
        if saved != digest:
            progress("Publishing staged records inside transaction")
            publish(db, site)
            db.execute(
                "UPDATE quorum_private.sites SET snapshot_digest=%s WHERE hospital=%s",
                (digest, site),
            )
        else:
            progress(
                "Unchanged projection. Skipping replacement and checking every stored row"
            )

        progress("Verifying database rows and cohort before commit")
        verify(db, site, expected)
        answer, members = db.execute(ANSWER, {"site": site}).fetchone()
        audit = reporter.get()
        if independent != answer or {people[raw][0] for raw in audit.matches} != {
            str(person) for person in members or ()
        }:
            raise ValueError("cohort disagreement")
        report.literal_difference = audit.literal != audit.matches
    return report, answer
