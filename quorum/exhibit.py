"""Publish only this generated hospital. There is no data-directory option."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from psycopg import sql
from psycopg.types.json import Jsonb

from .access import GRANTS, login
from .invented import SIZE, generate
from .load import load
from .plan import BRIEF, Plan
from .store import connect, fingerprint, home, migrate, secret

SITE = UUID("24949ae8-cd10-4458-b72b-6fd8ed53e14c")
MARKER = "invented-v1"


def threshold(value):
    return dict(BRIEF, all=[BRIEF["all"][0], dict(BRIEF["all"][1], value=value)])


QUESTIONS = {
    "standard": (
        "How many adults with type 2 diabetes had HbA1c above 5.7% after starting metformin?",
        BRIEF,
    ),
    "near": ("What if the same question uses 5.8% instead?", threshold("5.8")),
    "rare": ("What if the same question uses 9% instead?", threshold("9")),
    "unsupported": ("What was the average HbA1c after starting metformin?", None),
    "pressure": (
        "How many people with hypertension were prescribed lisinopril?",
        {"all": [{"diagnosis": "59621000"}, {"drug": "lisinopril"}]},
    ),
    "lung": (
        "How many people had an asthma diagnosis?",
        {"all": [{"diagnosis": "195967001"}]},
    ),
    "visits": (
        "How many people had HbA1c tests on at least two different days?",
        {"all": [{"lab": "4548-4", "min_count": 2, "distinct_days": True}]},
    ),
    "insulin": (
        "How many adults started insulin?",
        {"anchor": {"drug": "insulin"}, "min_age": 18},
    ),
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


def publish(db):
    db.execute("SET LOCAL search_path=pg_catalog,pg_temp")
    db.execute(Path(__file__).with_name("exhibit.sql").read_text())
    role = login(SITE, "public")
    ident = sql.Identifier(role)
    if not db.execute(
        "SELECT FROM quorum_private.readers WHERE login=%s AND hospital=%s",
        (role, SITE),
    ).fetchone():
        db.execute(sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(ident))
        db.execute("INSERT INTO quorum_private.readers VALUES(%s,%s)", (role, SITE))
    # No normal service or local demo login can connect to this database.
    for mode in ("auth", "reader", "demo"):
        db.execute(
            sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(login(SITE, mode)))
        )
    db.execute(
        "UPDATE quorum_private.ai_policy SET chosen=NULL WHERE hospital=%s", (SITE,)
    )
    db.execute("DELETE FROM quorum_private.ai_connections WHERE hospital=%s", (SITE,))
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
    db.execute("DELETE FROM quorum_private.exhibit")
    for name, (_, plan) in QUESTIONS.items():
        if plan is None:
            continue
        payload = Jsonb(Plan.parse(plan).payload())
        result = db.execute(
            "SELECT quorum_private.decide(%s,%s,'load')", (SITE, payload)
        ).fetchone()[0]
        reason = db.execute(
            "SELECT reason FROM quorum_private.decisions WHERE hospital=%s ORDER BY seq DESC LIMIT 1",
            (SITE,),
        ).fetchone()[0]
        if (
            reason != EXPECTED.get(name, "released")
            or result["status"] == "unavailable"
        ):
            raise ValueError("unexpected exhibition outcome")
        db.execute(
            """INSERT INTO quorum_private.exhibit
               SELECT hospital,%s,%s,%s,%s,snapshot_digest FROM quorum_private.sites WHERE hospital=%s""",
            (name, payload, Jsonb(result), reason, SITE),
        )


def prepare():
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
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        generate(folder)
        digest = hashlib.sha256()
        for path in sorted(folder.glob("*.csv")):
            digest.update(path.read_bytes())
        stamp = MARKER + " " + digest.hexdigest()
        if fresh:
            load(folder, SITE)
        elif marker.read_text() != stamp:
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
            not fresh
            and not db.execute(
                "SELECT FROM quorum_private.exhibit WHERE hospital=%s AND snapshot=%s",
                (SITE, saved[0][2]),
            ).fetchone()
        ):
            raise ValueError("unrecognized projection")
        if db.execute(
            "SELECT count(*) FROM quorum_private.records WHERE source='patients'"
        ).fetchone() != (SIZE,):
            raise ValueError("incomplete hospital")
        db.execute("DELETE FROM quorum_private.sessions")
        publish(db)
    if fresh:
        marker.write_text(stamp)


def backup():
    """A consistent live backup, including roles, release history and linkage."""
    from pixeltable_pgserver import get_server

    validate_environment()
    source = home()
    destination = source.parent / "next"
    destination.mkdir(mode=0o700)
    server = get_server(source / "pg")
    with connect() as db:
        subprocess.run(
            [
                server.bin_path / "pg_basebackup",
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
        )
    for name in ("identity.key", "public.version"):
        shutil.copy2(source / name, destination / name)
