"""One atomic, verified snapshot per hospital."""

from collections import Counter
from tempfile import TemporaryFile

from .check import reference
from .clean import SOURCES, events, parents
from .store import connect, initialize, secret

ANSWER = """
WITH first_use AS (
    SELECT patient, min(day) AS started, min(age) AS starting_age
    FROM quorum_private.records
    WHERE hospital=%(site)s AND disposition='kept' AND source='medications'
      AND 'metformin'=ANY(string_to_array(ingredients,'+'))
    GROUP BY patient
)
SELECT count(*) FROM first_use f
WHERE starting_age >= 18 AND EXISTS (
    SELECT FROM quorum_private.records c
    WHERE c.hospital=%(site)s AND c.patient=f.patient AND c.disposition='kept'
      AND c.source='conditions' AND c.code='44054006'
) AND EXISTS (
    SELECT FROM quorum_private.records o
    WHERE o.hospital=%(site)s AND o.patient=f.patient AND o.disposition='kept'
      AND o.source='observations' AND o.code='4548-4' AND o.unit='%%'
      AND o.measurement>5.7 AND o.day>f.started
)
"""


def encode(values):
    # Only static vocabulary, checked numbers, UUIDs and calendar fields reach here.
    fields = []
    for value in values:
        if value is None:
            fields.append(r"\N")
        else:
            text = str(value)
            if "\t" in text or "\n" in text or "\r" in text or "\\" in text:
                raise ValueError("invalid projected field")
            fields.append(text)
    return ("\t".join(fields) + "\n").encode()


def stage(db, folder, site, key, shift, expected):
    patients, people = parents(folder, db, site, key, shift)
    counts = Counter()
    with db.cursor().copy("COPY pg_temp.stage FROM STDIN") as copy:
        for name in sorted(SOURCES):
            records = (
                sorted(patients.items())
                if name == "patients"
                else events(folder, name, people, site, key)
            )
            for position, values in records:
                row = (str(site), name, position, *values)
                line = encode(row + (None,) * (15 - len(row)))
                expected.write(line)
                copy.write(line)
                counts[name] += 1
    return counts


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
    key = secret()
    with connect() as db, TemporaryFile() as expected:
        initialize(db, site, key)
        counts = stage(db, folder, site, key, shift, expected)
        report = db.execute("""
            SELECT source,disposition,rule,reason,count(*)
            FROM pg_temp.stage GROUP BY 1,2,3,4 ORDER BY 1,2,3
        """).fetchall()
        for name in SOURCES:
            if sum(r[-1] for r in report if r[0] == name) != counts[name]:
                raise ValueError("unbalanced ledger")
        independent = reference(folder)
        publish(db, site)
        verify(db, site, expected)
        answer = db.execute(ANSWER, {"site": site}).fetchone()[0]
        if independent != answer:
            raise ValueError("cohort disagreement")
    return report, answer
