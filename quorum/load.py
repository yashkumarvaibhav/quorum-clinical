"""One atomic, verified snapshot per hospital."""

import os
from collections import Counter
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryFile

import psycopg
from psycopg.types.json import Jsonb

from .access import grant_reader
from .check import DateCheck, check_source, reference
from .clean import SOURCES, events, parents
from .diagnostic import InputIssue, Reporter, progress, reporter
from .plan import BRIEF, Plan
from .probes import checks
from .store import SCHEMA_VERSION, connect, fingerprint, initialize, secret


def input_digest(folder, shift):
    """Bind local reuse to all four byte streams and the projection rules."""
    digest = sha256(bytes([shift]))
    for name in SOURCES:
        try:
            with (folder / (name + ".csv")).open("rb") as stream:
                digest.update(file_digest(stream, "sha256").digest())
        except OSError:
            raise InputIssue(
                f"Check that {name}.csv exists and is readable in --data"
            ) from None
    for name in (
        "clean.py",
        "measure.py",
        "load.py",
        "check.py",
        "plan.py",
        "catalog.py",
        "drugs.json",
        "units.json",
        "count.sql",
        "indexes.sql",
        "questions.sql",
    ):
        digest.update(Path(__file__).with_name(name).read_bytes())
    return digest.digest()


def previous_answer(folder, site, shift):
    """Only the latest verified local receipt can start the reviewer demo."""
    digest = input_digest(folder, shift)
    key = secret()
    with connect() as db:
        if not db.execute(
            "SELECT to_regclass('quorum_private.installation')"
        ).fetchone()[0]:
            return None
        if db.execute("SELECT version FROM quorum_private.installation").fetchone() != (
            SCHEMA_VERSION,
        ):
            return None
        return db.execute(
            """
            SELECT l.original_count, d.reason='released'
            FROM (SELECT * FROM quorum_private.loads WHERE hospital=%s
                  ORDER BY batch DESC LIMIT 1) l
            JOIN quorum_private.sites s USING(hospital)
            JOIN quorum_private.decisions d ON d.hospital=l.hospital AND d.seq=l.shift_decision
                AND d.snapshot=s.snapshot_digest AND d.source='load'
            WHERE l.input_digest=%s AND s.key_tag=%s AND s.count_revision=2
                AND l.original_count IS NOT NULL
        """,
            (site, digest, fingerprint(key, site, b"key-check", "")),
        ).fetchone()


def prepare_groups(db, site):
    db.execute("DELETE FROM quorum_private.gaps WHERE hospital=%s", (site,))
    db.execute("""
        INSERT INTO quorum_private.gaps
        SELECT DISTINCT hospital,source,code,rule FROM pg_temp.stage
        WHERE disposition='aside' OR rule='start'
        UNION ALL
        SELECT DISTINCT hospital,source,NULL,'sex' FROM pg_temp.stage
        WHERE source='patients' AND patient IS NOT NULL AND sex IS NULL
    """)
    db.execute(
        "SELECT quorum_private.apply_review(hospital) FROM quorum_private.current_review WHERE hospital=%s AND approved",
        (site,),
    )
    # Record known denominators before even the operator's brief is evaluated.
    # Keep historical memberships across replacements, deduplicate on replay.
    db.execute(
        """
        WITH groups AS (
            SELECT array_agg(patient ORDER BY patient) members,
                CASE source WHEN 'patients' THEN 'All patients'
                  WHEN 'conditions' THEN 'Patients with a diagnosis record'
                  WHEN 'medications' THEN 'Patients with a prescription record'
                  ELSE 'Patients with a test record' END description FROM (
                SELECT DISTINCT source,patient FROM pg_temp.stage WHERE patient IS NOT NULL
            ) linked GROUP BY source
            UNION
            SELECT array_agg(patient ORDER BY patient),
                'Patients grouped by recorded sex' FROM pg_temp.stage
              WHERE source='patients' AND patient IS NOT NULL GROUP BY sex
            UNION
            SELECT array_agg(DISTINCT patient ORDER BY patient),
                CASE kind WHEN 'drug' THEN 'Patients prescribed metformin'
                  WHEN 'diagnosis' THEN 'Patients with type 2 diabetes'
                  ELSE 'Patients with an HbA1c test' END FROM quorum_private.events
              WHERE hospital=%s AND (kind,term) IN
                (('diagnosis','44054006'),('drug','metformin'),('lab','4548-4'))
              GROUP BY kind,term
        )
        INSERT INTO quorum_private.background(hospital,members,description)
        SELECT DISTINCT ON (g.members) %s,g.members,g.description FROM groups g WHERE NOT EXISTS (
            SELECT FROM quorum_private.background b WHERE b.hospital=%s AND b.members=g.members
        ) ORDER BY g.members,(g.description='All patients') DESC,g.description
    """,
        (site, site, site),
    )


def seed(db, site, expected):
    result = db.execute(
        "SELECT quorum_private.decide(%s,%s,'load',%s::uuid[])",
        (site, Jsonb(Plan.parse(BRIEF).payload()), sorted(expected)),
    ).fetchone()[0]
    if result["status"] == "unavailable":
        raise ValueError("cohort disagreement")
    return result["status"] == "released"


def bind_date_check(db, site):
    """Use the final load decision, including after public history reconciliation."""
    db.execute(
        """
        UPDATE quorum_private.loads SET shift_decision =
            currval(pg_get_serial_sequence('quorum_private.decisions','seq'))
        WHERE hospital=%s AND batch=(
            SELECT max(batch) FROM quorum_private.loads WHERE hospital=%s
        ) AND date_check IS NOT NULL
    """,
        (site, site),
    )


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
    dates = DateCheck(shift)
    expected.seek(0)
    for source in sorted(SOURCES):
        progress(f"Checking source positions in {source}.csv")
        check_source(folder, source, expected, people, dates)
    if expected.read(1):
        raise ValueError("source length mismatch")
    return counts, people, digest.digest(), dates.summary()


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
    released: bool
    held: int
    held_by_test: dict
    literal_difference: bool


def run(folder, site, shift):
    key = secret()
    with connect() as db, TemporaryFile() as expected:
        initialize(db, site, key)
        local_digest = (
            None if os.getenv("DATABASE_URL") else input_digest(folder, shift)
        )
        counts, people, digest, dates = stage(db, folder, site, key, shift, expected)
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
        audit = reporter.get()
        expected_members = {people[raw][0] for raw in audit.matches}
        if independent != len(expected_members):
            raise ValueError("cohort disagreement")
        progress("Saving the verified file report and running isolated input checks")
        db.execute(
            "SELECT quorum_private.receipt(%s,%s,%s)",
            (site, saved == digest, Jsonb(checks(db, key))),
        )
        if local_digest is not None and input_digest(folder, shift) != local_digest:
            raise InputIssue(
                "The input changed during loading. Stop editing the CSVs and retry"
            )
        db.execute(
            """
            UPDATE quorum_private.loads SET date_check=%s, original_count=%s, input_digest=%s
            WHERE hospital=%s AND batch=(
                SELECT max(batch) FROM quorum_private.loads WHERE hospital=%s
            )
        """,
            (Jsonb(dates), independent, local_digest, site, site),
        )
        progress("Indexing verified events and checking both count paths")
        db.execute("SELECT quorum_private.project(%s)", (site,))
        db.execute(
            "UPDATE quorum_private.sites SET count_revision=2 WHERE hospital=%s",
            (site,),
        )
        if not os.getenv("DATABASE_URL"):
            grant_reader(db, site)
        prepare_groups(db, site)
        # All replacement writes above are still invisible. Drain readers only
        # for the final comparison with the up-to-date hospital release ledger.
        db.execute("SELECT pg_advisory_xact_lock(4,hashtext(%s::text))", (site,))
        report.released = seed(db, site, expected_members)
        bind_date_check(db, site)
        db.execute("SELECT quorum_private.record_change(%s,'load')", (site,))
        report.literal_difference = audit.literal != audit.matches
        if saved != digest and not os.getenv("DATABASE_URL"):
            # A newly written snapshot otherwise causes one heap fetch per
            # hit in the covering index. Maintenance is outside publication.
            db.commit()
            try:
                db.autocommit = True
                progress("Publication committed. Updating local index visibility")
                db.execute("SET max_parallel_maintenance_workers=0")
                db.execute("SET maintenance_work_mem='32MB'")
                db.execute("VACUUM (ANALYZE, SKIP_LOCKED) quorum_private.records")
                db.execute("VACUUM (ANALYZE, SKIP_LOCKED) quorum_private.events")
            except psycopg.Error:
                progress(
                    "Snapshot committed. Local index maintenance deferred to autovacuum."
                )
    return report, independent
