"""Local operator runtime. No raw source identifiers enter PostgreSQL."""

import hmac
import os
import re
import secrets
import sys
from functools import cache
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, gettempdir
from uuid import uuid4

import psycopg


def home():
    configured = os.getenv("QUORUM_HOME")
    if os.name == "nt":
        from .windows import directory as private_directory

        return private_directory(
            Path(configured or Path(os.environ["LOCALAPPDATA"]) / "Quorum")
        )
    directory = Path(configured or Path.home() / ".local/share/quorum")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.stat().st_mode & 0o077:
        raise PermissionError("private directory required")
    return directory


def secret():
    path = os.getenv("QUORUM_KEY_FILE")
    keyfile = Path(path) if path else home() / "identity.key"
    if not path and not keyfile.exists():
        # Concurrent first loads must never observe a partially written key.
        with NamedTemporaryFile(dir=keyfile.parent, delete=False) as f:
            candidate = Path(f.name)
            f.write(secrets.token_bytes(32))
        try:
            if os.name == "nt":
                candidate.rename(keyfile)  # Windows refuses to replace an existing key.
            else:
                os.link(candidate, keyfile)
        except FileExistsError:
            pass
        finally:
            candidate.unlink(missing_ok=True)
    if os.name == "nt":
        from .windows import private

        private(keyfile)
    elif keyfile.stat().st_mode & 0o077:
        raise PermissionError("private key required")
    key = keyfile.read_bytes()
    if len(key) != 32:
        raise ValueError("invalid key")
    return key


def local_database(root):
    if os.name == "nt":
        from .windows import database

        return database(root)

    return _unix_server((root / "pg").resolve()).get_uri()


@cache
def _unix_server(pg):
    from pixeltable_pgserver import PostgresServer, get_server

    # The pinned launcher passes the socket directory unquoted through
    # pg_ctl. Keep it short, shell-safe and private, even under shared /tmp.
    server = get_server(pg, start=False)
    safe = re.compile(r"[/a-zA-Z0-9_.-]+")
    limit = 104 if sys.platform == "darwin" else 108
    if safe.fullmatch(str(pg)) and len(os.fsencode(pg / ".s.PGSQL.5432")) < limit:
        return get_server(pg)
    runtime = Path(gettempdir())
    if runtime.stat().st_mode & 0o077 or runtime.stat().st_uid != os.getuid():
        runtime = runtime / f"quorum-{os.getuid()}"
    if (
        not safe.fullmatch(str(runtime))
        or len(os.fsencode(runtime / "0123456789/.s.PGSQL.5432")) >= limit
    ):
        runtime = Path("/tmp") / f"quorum-{os.getuid()}"
    runtime.mkdir(mode=0o700, exist_ok=True)
    info = runtime.lstat()
    if runtime.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("private socket directory required")

    if not safe.fullmatch(str(pg)):
        # get_server resolves links. Use its checked data directory via a
        # private, stable alias so even a short path with spaces is safe.
        alias = runtime / sha256(os.fsencode(pg)).hexdigest()[:10]
        try:
            alias.symlink_to(pg, target_is_directory=True)
        except FileExistsError:
            if not alias.is_symlink() or alias.readlink() != pg:
                raise PermissionError("invalid database alias") from None
        server = PostgresServer(alias)
    server.runtime_path = runtime
    server.start()
    return server


def connect():
    url = os.getenv("DATABASE_URL") or local_database(home())
    return psycopg.connect(url, connect_timeout=10)


def fingerprint(key, hospital, domain, raw):
    return hmac.digest(key, hospital.bytes + domain + b"\0" + raw.encode(), "sha256")


SCHEMA_VERSION = 15
DRAFT_FORMAT = 6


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
        "changes.sql",
        "operations.sql",
        "drafts.sql",
        "ai.sql",
        "health.sql",
    ):
        db.execute(Path(__file__).with_name(name).read_text(encoding="utf-8"))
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
    db.execute(
        "INSERT INTO quorum_private.change_heads(hospital) VALUES (%s) ON CONFLICT DO NOTHING",
        (hospital,),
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
