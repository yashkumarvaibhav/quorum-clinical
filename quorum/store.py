"""Local operator runtime. No raw source identifiers enter PostgreSQL."""

import hmac
import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import psycopg


def home():
    directory = Path(os.getenv("QUORUM_HOME") or Path.home() / ".local/share/quorum")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.stat().st_mode & 0o077:
        raise PermissionError("private directory required")
    return directory


def secret():
    path = os.getenv("QUORUM_KEY_FILE")
    keyfile = Path(path) if path else home() / "identity.key"
    if not path and not keyfile.exists():
        # Concurrent first loads must never observe a partially written key.
        with TemporaryDirectory(dir=keyfile.parent) as folder:
            candidate = Path(folder) / "new"
            with open(
                candidate, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)
            ) as f:
                f.write(secrets.token_bytes(32))
            try:
                os.link(candidate, keyfile)
            except FileExistsError:
                pass
    if keyfile.stat().st_mode & 0o077:
        raise PermissionError("private key required")
    key = keyfile.read_bytes()
    if len(key) != 32:
        raise ValueError("invalid key")
    return key


def connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        from pixeltable_pgserver import get_server

        url = get_server(home() / "pg").get_uri()
    return psycopg.connect(url, connect_timeout=10)


def fingerprint(key, hospital, domain, raw):
    return hmac.digest(key, hospital.bytes + domain + b"\0" + raw.encode(), "sha256")


SCHEMA_VERSION = 11
DRAFT_FORMAT = 4


def migrate(db):
    """Run DDL once per upgrade, in its own short operator transaction."""
    db.execute("SET LOCAL search_path = pg_catalog, pg_temp")
    db.execute("SELECT pg_advisory_xact_lock(hashtext('quorum.publish'))")
    if db.execute("SELECT to_regclass('quorum_private.installation')").fetchone()[0]:
        saved = db.execute("SELECT version FROM quorum_private.installation").fetchone()
        if saved == (SCHEMA_VERSION,):
            return
        if saved is None or saved[0] > SCHEMA_VERSION:
            raise ValueError("incompatible database")
    for name in (
        "schema.sql",
        "indexes.sql",
        "count.sql",
        "questions.sql",
        "accounts.sql",
        "operations.sql",
        "drafts.sql",
        "ai.sql",
        "health.sql",
    ):
        db.execute(Path(__file__).with_name(name).read_text())
    db.execute(
        "INSERT INTO quorum_private.installation(version) VALUES (%s) "
        "ON CONFLICT(singleton) DO UPDATE SET version=excluded.version",
        (SCHEMA_VERSION,),
    )


def initialize(db, hospital, key):
    migrate(db)
    db.commit()
    db.execute("SET LOCAL search_path = pg_catalog, pg_temp")
    db.execute("SET LOCAL DateStyle = 'ISO, YMD'")
    db.execute("SELECT pg_advisory_xact_lock(3,hashtext(%s::text))", (hospital,))
    db.execute(
        "CREATE TEMP TABLE stage (LIKE quorum_private.records INCLUDING CONSTRAINTS) ON COMMIT DROP"
    )
    tag = fingerprint(key, hospital, b"key-check", "")
    db.execute(
        "INSERT INTO quorum_private.sites VALUES (%s,%s) ON CONFLICT DO NOTHING",
        (hospital, tag),
    )
    saved = db.execute(
        "SELECT key_tag FROM quorum_private.sites WHERE hospital=%s", (hospital,)
    ).fetchone()[0]
    if not hmac.compare_digest(saved, tag):
        raise ValueError("wrong identity key")


def link(db, hospital, key, ids):
    known = dict(
        db.execute(
            "SELECT fingerprint, patient FROM quorum_private.identities WHERE hospital=%s",
            (hospital,),
        )
    )
    linked = {}
    new = []
    for raw in ids:
        digest = fingerprint(key, hospital, b"patient", raw)
        patient = known.get(digest)
        if patient is None:
            patient = uuid4()
            new.append((hospital, digest, patient))
        linked[raw] = patient
    with db.cursor().copy("COPY quorum_private.identities FROM STDIN") as copy:
        for item in new:
            copy.write_row(item)
    return linked
