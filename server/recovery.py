"""Private Linux operator snapshots. No provider secret or source directory is mounted here."""

import hashlib
import hmac
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DATA = "database.tar.gz"
KEY = "identity.key"
STAMP = r"[0-9]{8}T[0-9]{12}Z"


def require(ok):
    if not ok:
        raise ValueError("invalid or incomplete backup")


def signature(stream, key):
    digest = hmac.new(key, b"quorum-recovery-v1\0", hashlib.sha256)
    while chunk := stream.read(1024 * 1024):
        digest.update(chunk)
    return digest.digest()


def verify_pg(pg):
    from pixeltable_pgserver.utils import POSTGRES_VERSIONS

    binary = POSTGRES_VERSIONS[int((pg / "PG_VERSION").read_text())] / "pg_verifybackup"
    # The live copy deliberately drops transient socket locks (see exhibit.backup).
    subprocess.run(
        [binary, "--ignore=.s.PGSQL.5432.lock", pg],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def check_usage(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
    db.execute("SELECT tag,seq,at FROM hits LIMIT 0")


def sync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def rotate(root):
    complete = sorted(
        p
        for p in root.iterdir()
        if re.fullmatch(STAMP, p.name)
        and all((p / name).is_file() for name in (DATA, KEY))
    )
    for expired in complete[:-7]:
        shutil.rmtree(expired)


def pack(snapshot, usage, domain, root):
    verify_pg(snapshot / "pg")
    key = (snapshot / KEY).read_bytes()
    require(len(key) == 32)
    root.mkdir(mode=0o700, exist_ok=True)
    target = root / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")  # noqa: UP017
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage = Path(temp)
        traffic = stage / "usage.sqlite"
        with (
            closing(sqlite3.connect(f"{usage.as_uri()}?mode=ro", uri=True)) as source,
            closing(sqlite3.connect(traffic)) as dest,
        ):
            source.backup(dest)
            check_usage(dest)
            dest.execute("PRAGMA journal_mode=DELETE")
        with tarfile.open(stage / DATA, "w:gz", compresslevel=1) as archive:
            for path in (domain, traffic, snapshot / "public.version", snapshot / "pg"):
                archive.add(path, arcname=path.name)
        traffic.unlink()
        with (stage / DATA).open("rb") as stream:
            (stage / KEY).write_bytes(key + signature(stream, key))
        uid = root.stat().st_uid
        os.chown(stage, uid, -1)
        for name in (DATA, KEY):
            os.chown(stage / name, uid, -1)
            (stage / name).chmod(0o600)
            sync(stage / name)
        sync(stage)
        stage.rename(target)
        sync(root)
    rotate(root)
    print(target.name)


def read_pair(folder, out=None):
    for name in (KEY, DATA):
        info = (folder / name).lstat()
        require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o077)
    pair = (folder / KEY).read_bytes()
    require(len(pair) == 64)
    key = pair[:32]
    with (folder / DATA).open("rb") as stream:
        require(hmac.compare_digest(signature(stream, key), pair[32:]))
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r|gz") as archive:
            first = archive.next()
            require(
                first
                and first.name == "domain"
                and first.isfile()
                and first.size <= 254
            )
            host = archive.extractfile(first).read().decode("ascii").strip()
            if out is None:
                print(host)
                return
            # Never restore archive ownership, links, special files or outside paths.
            home = out / "home"
            home.mkdir()
            while member := archive.next():
                path = Path(member.name)
                require(
                    not path.is_absolute() and ".." not in path.parts and path.parts
                )
                require(
                    path.parts[0] == "pg"
                    or member.name in ("usage.sqlite", "public.version")
                )
                dest = (out if member.name == "usage.sqlite" else home) / path
                if member.isdir():
                    dest.mkdir()
                else:
                    require(member.isfile())
                    with dest.open("xb") as file:
                        shutil.copyfileobj(archive.extractfile(member), file)
                os.chown(dest, 10001, 10001)
            (home / KEY).write_bytes(key)
            os.chown(home / KEY, 10001, 10001)
            os.chown(home, 10001, 10001)
    marker = (home / "public.version").read_text()
    require(marker == "loaded-v1" or re.fullmatch(r"invented-v3 [0-9a-f]{64}", marker))
    with closing(
        sqlite3.connect(f"{out.as_uri()}/usage.sqlite?mode=ro", uri=True)
    ) as db:
        check_usage(db)
    verify_pg(home / "pg")
    print("true" if marker.startswith("invented") else "false")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        if sys.argv[1] == "pack":
            pack(
                Path("/snapshot"),
                Path("/usage/usage.sqlite"),
                Path("/domain"),
                Path("/backups"),
            )
        elif sys.argv[1] == "check":
            read_pair(Path(sys.argv[2]))
        elif sys.argv[1] == "extract":
            read_pair(Path("/backup"), Path("/state"))
        else:
            raise ValueError
    except Exception:  # noqa: BLE001 - no private paths or database details
        sys.exit(
            "Recovery check failed. Check the pair, permissions, database and free space."
        )
