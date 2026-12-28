"""Install the dedicated synthetic demo. Only the offline loader sees a source path."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from .access import GRANTS, login
from .invented import SIZE, generate, groups
from .landing import threshold
from .limits import CONFIG
from .load import bind_date_check, load
from .plan import BRIEF, Plan
from .store import (
    connect,
    fingerprint,
    home,
    initialize,
    local_database,
    migrate,
    secret,
)

SITE = UUID("24949ae8-cd10-4458-b72b-6fd8ed53e14c")
MARKER = "invented-v3"


LOADED = "loaded-v1"


QUESTIONS = {
    "standard": (
        "How many adults with type 2 diabetes had HbA1c above 5.7% after starting metformin?",
        BRIEF,
    ),
    "near": ("What if the same question uses 5.8% instead?", threshold("5.8")),
    "rare": ("What if the same question uses 9% instead?", threshold("9")),
    "unsupported": ("What was the average HbA1c after starting metformin?", None),
}
EXPECTED = {"standard": "released", "near": "small_difference", "rare": "below_minimum"}


def validate_environment():
    if any(
        os.getenv(k)
        for k in (
            "DATABASE_URL",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_AUTH_DATABASE_URL",
            "QUORUM_KEY_FILE",
        )
    ) or not os.getenv("QUORUM_HOME"):
        raise ValueError("dedicated local state required")


def publish(db, invented):
    patients = dict(
        db.execute(
            "SELECT position,patient FROM quorum_private.records WHERE hospital=%s AND source='patients'",
            (SITE,),
        )
    )
    db.execute("SET LOCAL search_path=pg_catalog,pg_temp")
    for name in (
        "questions.sql",
        "accounts.sql",
        "drafts.sql",
        "ai.sql",
        "exhibit.sql",
    ):
        db.execute(Path(__file__).with_name(name).read_text(encoding="utf-8"))
    db.execute(
        """INSERT INTO quorum_private.public_limits(singleton,starts,budget,invented) VALUES(true,%s,%s,%s)
        ON CONFLICT(singleton) DO UPDATE SET starts=excluded.starts,budget=excluded.budget,invented=excluded.invented""",
        (CONFIG["visitor"]["ai"]["day"], CONFIG["daily_ai_micros"], invented),
    )
    db.execute("DELETE FROM quorum_private.cells")
    with db.cursor().copy("COPY quorum_private.cells FROM STDIN") as stream:
        for block, indices in groups() if invented else ():
            for index in indices:
                stream.write_row((SITE, patients[index + 1], block))
    role = login(SITE, "public")
    ident = sql.Identifier(role)
    if not db.execute(
        "SELECT 1 FROM quorum_private.readers WHERE login=%s AND hospital=%s",
        (role, SITE),
    ).fetchone():
        db.execute(sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(ident))
        if os.name == "nt":
            from .windows import role_password

            role_password(db, role)
        db.execute("INSERT INTO quorum_private.readers VALUES(%s,%s)", (role, SITE))
    # No normal service or local demo login can connect to this database.
    for mode in ("auth", "reader", "demo"):
        db.execute(
            sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(login(SITE, mode)))
        )
    db.execute(
        "UPDATE quorum_private.ai_policy SET draft_hours=1,sent_hours=1 WHERE demo"
    )
    db.execute(
        sql.SQL("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM {}").format(
            ident
        )
    )
    db.execute(sql.SQL("GRANT USAGE ON SCHEMA quorum_api TO {}").format(ident))
    for signature in GRANTS["public"]:
        db.execute(
            sql.SQL("GRANT EXECUTE ON FUNCTION quorum_api.{} TO {}").format(
                sql.SQL(signature), ident
            )
        )
    if (
        invented
        and not db.execute(
            """SELECT 1 FROM quorum_private.decisions WHERE source='load' AND reason='small_difference'"""
        ).fetchone()
    ):
        for name in ("near", "rare"):
            payload = Jsonb(Plan.parse(QUESTIONS[name][1]).payload())
            db.execute("SELECT quorum_private.decide(%s,%s,'load')", (SITE, payload))
            reason = db.execute(
                "SELECT reason FROM quorum_private.decisions WHERE hospital=%s ORDER BY seq DESC LIMIT 1",
                (SITE,),
            ).fetchone()[0]
            if reason != EXPECTED[name]:
                raise ValueError("unexpected example outcome")
    if db.execute("""SELECT 1 FROM (
        SELECT hospital,members FROM quorum_private.releases
        UNION ALL SELECT hospital,members FROM quorum_private.background
    ) g WHERE NOT quorum_private.whole_families(hospital,members)""").fetchone():
        raise ValueError("unsafe public history")


def carry_log(latest):
    """Keep the server operator history when replacing the invented hospital.

    The installer lock excludes concurrent operator changes. Public visitors
    cannot write these tables. No accounts or clinical records are transferred.
    """
    with psycopg.connect(local_database(latest)) as live, connect() as staged:
        migrate(live)
        if live.execute(
            "SELECT hospital,key_tag,quorum_private.changes_intact(hospital) FROM quorum_private.sites"
        ).fetchall() != [(SITE, fingerprint(secret(), SITE, b"key-check", ""), True)]:
            raise ValueError("invalid operator history")
        initialize(staged, SITE, secret())
        with (
            live.cursor().copy(
                "COPY quorum_private.changes TO STDOUT (FORMAT binary)"
            ) as source,
            staged.cursor().copy(
                "COPY quorum_private.changes FROM STDIN (FORMAT binary)"
            ) as dest,
        ):
            for row in source:
                dest.write(row)
        staged.execute(
            "UPDATE quorum_private.change_heads SET entries=%s,tip=%s WHERE hospital=%s",
            live.execute(
                "SELECT entries,tip,hospital FROM quorum_private.change_heads"
            ).fetchone(),
        )
        if not staged.execute(
            "SELECT quorum_private.changes_intact(%s)", (SITE,)
        ).fetchone()[0]:
            raise ValueError("incomplete operator history")


def prepare(folder=None, *, reset=False):
    validate_environment()
    directory = home()
    marker = directory / "public.version"
    fresh = not any(directory.iterdir())
    if not fresh and (
        not marker.is_file()
        or not (directory / "identity.key").is_file()
        or not (directory / "pg/PG_VERSION").is_file()
    ):
        raise ValueError("not a public installation")
    stamp = marker.read_text(encoding="utf-8") if not fresh else MARKER
    if folder is not None:
        if not fresh and stamp != LOADED:
            raise ValueError("stage a separate installation when changing sources")
        # Carry the old installation key across the one-time switch so
        # the durable, keyed traffic buckets cannot reset with the cohort.
        previous_key = directory.parent / "previous.key"
        if fresh and previous_key.exists():
            previous_key.replace(directory / "identity.key")
            carry_log(directory.parent / "latest")
        load(folder, SITE)
        stamp = LOADED
    invented = stamp != LOADED
    if invented:
        with TemporaryDirectory() as temp:
            generated = Path(temp)
            generate(generated)
            digest = hashlib.sha256()
            for path in sorted(generated.glob("*.csv")):
                digest.update(path.read_bytes())
            expected = MARKER + " " + digest.hexdigest()
            if fresh:
                load(generated, SITE)
                stamp = expected
            elif stamp != expected:
                raise ValueError("unexpected demo data version")
    with connect() as db:
        migrate(db)
        saved = db.execute(
            "SELECT hospital,key_tag,snapshot_digest,count_revision FROM quorum_private.sites"
        ).fetchall()
        if (
            len(saved) != 1
            or saved[0][:2] != (SITE, fingerprint(secret(), SITE, b"key-check", ""))
            or saved[0][3] != 2
        ):
            raise ValueError("foreign hospital")
        if (
            invented
            and not fresh
            and not db.execute(
                "SELECT 1 FROM quorum_private.decisions WHERE source='load' AND reason='released' AND snapshot=%s",
                (saved[0][2],),
            ).fetchone()
        ):
            raise ValueError("unrecognized projection")
        if invented and db.execute(
            "SELECT count(*) FROM quorum_private.records WHERE source='patients'"
        ).fetchone() != (SIZE,):
            raise ValueError("incomplete hospital")
        if not db.execute("SELECT compact FROM quorum_private.sites").fetchone()[0]:
            db.execute("SELECT quorum_private.compact_events(%s)", (SITE,))
            db.execute("ANALYZE quorum_private.events")
        if reset:
            if fresh or folder is not None:
                raise ValueError("reset requires an existing demo")
            db.execute(
                "DELETE FROM quorum_private.decisions WHERE hospital=%s", (SITE,)
            )
            db.execute("DELETE FROM quorum_private.releases WHERE hospital=%s", (SITE,))
            db.execute(
                "SELECT quorum_private.decide(%s,%s,'load')",
                (SITE, Jsonb(Plan.parse(BRIEF).payload())),
            )
            bind_date_check(db, SITE)
            db.execute("SELECT quorum_private.record_change(%s,'reset')", (SITE,))
        publish(db, invented)
    if fresh:
        marker.write_text(stamp)
    return invented


def backup():
    """A consistent live backup, including roles, release history and linkage."""
    from pixeltable_pgserver import get_server

    validate_environment()
    source = home()
    destination = source.parent / "next"
    environment = None
    if os.name == "nt":
        from .windows import PASSFILE, directory

        if destination.exists():
            raise FileExistsError
        directory(destination)
        shutil.copyfile(source / PASSFILE, destination / PASSFILE)
        environment = dict(os.environ, PGPASSFILE=str(source / PASSFILE))
        environment.pop("PGPASSWORD", None)
    else:
        destination.mkdir(mode=0o700)
    server = get_server(source / "pg", start=False)
    with connect() as db:
        subprocess.run(
            [
                server.bin_path
                / ("pg_basebackup.exe" if os.name == "nt" else "pg_basebackup"),
                "-p",
                str(db.info.port),
                "-w",
                "-h",
                db.info.host,
                "-U",
                db.info.user,
                "-D",
                destination / "pg",
                "-X",
                "stream",
                "--checkpoint=fast",
            ],
            check=True,
            timeout=120,
            env=environment,
        )
    # pg_basebackup skips Unix sockets but can copy their PID locks.
    # Only this unstarted copy is safe to clean. The source stays live.
    for lock in (destination / "pg").glob(".s.PGSQL.*.lock"):
        lock.unlink()
    for name in ("identity.key", "public.version"):
        shutil.copy2(source / name, destination / name)


def reconcile():
    """Bring the staged replacement up to the point when visitors drained.

    Both clusters are disposable copies, mounted only in the offline worker.
    The second copy owns visitor activity, the first owns the new projection,
    stable identities, load receipts and accumulated background populations.
    No requests can reach either copy.
    """
    validate_environment()
    latest = home().parent / "latest"
    if (latest / "public.version").read_text(encoding="utf-8") != LOADED or (
        latest / "identity.key"
    ).read_bytes() != secret():
        raise ValueError("incompatible backup")
    with psycopg.connect(local_database(latest)) as live, connect() as staged:
        migrate(live)
        if live.execute(
            "SELECT hospital,key_tag FROM quorum_private.sites"
        ).fetchall() != [(SITE, fingerprint(secret(), SITE, b"key-check", ""))]:
            raise ValueError("foreign backup")
        sync_activity(live, staged)


def sync_activity(live, staged):
    # The public role can only change these tables. Copy in dependency order.
    # PostgreSQL COPY omits computed masks and sizes and regenerates them.
    tables = (
        "accounts",
        "sessions",
        "visitors",
        "drafts",
        "ai_activity",
        "ai_spend",
        "releases",
        "decisions",
    )
    for name in reversed(tables):
        staged.execute(
            sql.SQL("DELETE FROM quorum_private.{}").format(sql.Identifier(name))
        )
    for name in tables:
        table = sql.Identifier("quorum_private", name)
        with (
            live.cursor().copy(
                sql.SQL("COPY {} TO STDOUT (FORMAT binary)").format(table)
            ) as source,
            staged.cursor().copy(
                sql.SQL("COPY {} FROM STDIN (FORMAT binary)").format(table)
            ) as dest,
        ):
            for row in source:
                dest.write(row)
    for table, column in (
        ("releases", "id"),
        ("decisions", "seq"),
        ("ai_activity", "seq"),
    ):
        staged.execute(
            sql.SQL(
                "SELECT setval(pg_get_serial_sequence(%s,%s),coalesce(max({}),1),count(*)>0) FROM quorum_private.{}"
            ).format(sql.Identifier(column), sql.Identifier(table)),
            ("quorum_private." + table, column),
        )
    # Discard all provisional answers. Re-decide the brief before any page
    # examples, including against new groups released during the import.
    verified = staged.execute(
        "SELECT quorum_private.decide(%s,%s,'load')",
        (SITE, Jsonb(Plan.parse(BRIEF).payload())),
    ).fetchone()[0]
    if verified["status"] == "unavailable":
        raise ValueError("unverified replacement")
    bind_date_check(staged, SITE)
