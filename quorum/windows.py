"""Local Windows storage. No POSIX mode emulation or unauthenticated TCP."""

import secrets
import stat
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import fasteners
import pywintypes
import win32api
import win32con
import win32file
import win32security as security
from psycopg import sql
from psycopg.conninfo import make_conninfo

_lock = Lock()
PASSFILE = "database.conf"


def _token(kind):
    token = security.OpenProcessToken(
        win32api.GetCurrentProcess(), win32con.TOKEN_QUERY
    )
    return security.GetTokenInformation(token, kind)


def private(path, *, folder=False):
    """Check the actual owner and access list, including inherited permissions."""
    info = path.lstat()
    if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or not (
        stat.S_ISDIR(info.st_mode) if folder else stat.S_ISREG(info.st_mode)
    ):
        raise PermissionError("private local storage required")
    sd = security.GetNamedSecurityInfo(
        str(path),
        security.SE_FILE_OBJECT,
        security.OWNER_SECURITY_INFORMATION | security.DACL_SECURITY_INFORMATION,
    )
    acl = sd.GetSecurityDescriptorDacl()
    user = _token(security.TokenUser)[0]
    # Elevated accounts can create children owned by the token's default
    # owner (Administrators). Only the user's own SID may have an allow ACE.
    if sd.GetSecurityDescriptorOwner() not in (user, _token(security.TokenOwner)):
        raise PermissionError("private owner required")
    if acl is None or acl.GetAceCount() != 1:
        raise PermissionError("private owner and permissions required")
    (kind, flags), _, sid = acl.GetAce(0)
    if kind != security.ACCESS_ALLOWED_ACE_TYPE or sid != user:
        raise PermissionError("private permissions required")
    if folder and flags & 3 != 3:  # OBJECT_INHERIT_ACE and CONTAINER_INHERIT_ACE
        raise PermissionError("private child permissions required")


def directory(path):
    # Create with protected, inheritable access for the actual user SID.
    # No interval with a parent directory's potentially broad permissions.
    path.parent.mkdir(parents=True, exist_ok=True)
    sid = security.ConvertSidToStringSid(_token(security.TokenUser)[0])
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = (
        security.ConvertStringSecurityDescriptorToSecurityDescriptor(
            f"O:{sid}D:P(A;OICI;FA;;;{sid})", 1
        )
    )
    try:
        win32file.CreateDirectory(str(path), attributes)
    except pywintypes.error as exc:
        if exc.winerror != 183:  # ERROR_ALREADY_EXISTS
            raise PermissionError("cannot create private directory") from None
    private(path, folder=True)
    return path


def _password(root, role):
    path = root / PASSFILE
    prefix = f"127.0.0.1:*:*:{role}:"
    if path.exists():
        private(path)
        for line in path.read_text(encoding="ascii").splitlines():
            if line.startswith(prefix):
                return line[len(prefix) :]
    password = secrets.token_urlsafe(32)
    with path.open("a", encoding="ascii") as stream:
        stream.write(prefix + password + "\n")
    private(path)
    return password


def role_password(db, role):
    root = Path(db.info.get_parameters()["passfile"]).parent
    with _lock, fasteners.InterProcessLock(str(root / "database.lock")):
        password = _password(root, role)
    verifier = db.pgconn.encrypt_password(
        password.encode(), role.encode(), b"scram-sha-256"
    )
    db.execute(
        sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(role), sql.Literal(verifier.decode())
        )
    )


def database(root):
    """Initialize with SCRAM before pgserver starts listening, even on first use."""
    from pixeltable_pgserver import get_server

    root = root.absolute()
    private(root, folder=True)
    pg = root / "pg"
    with _lock, fasteners.InterProcessLock(str(root / "database.lock")):
        if pg.exists():
            private(pg, folder=True)
        server = get_server(pg, start=False)
        if not (pg / "PG_VERSION").exists():
            password = _password(root, "postgres")
            with TemporaryDirectory(dir=root) as temp:
                source = Path(temp) / "initial"
                source.write_text(password, encoding="ascii")
                subprocess.run(
                    [
                        server.bin_path / "initdb.exe",
                        "-D",
                        pg,
                        "-U",
                        "postgres",
                        "--encoding=UTF8",
                        "--locale=C",
                        "--auth=scram-sha-256",
                        f"--pwfile={source}",
                    ],
                    check=True,
                    timeout=90,
                    capture_output=True,
                )
        private(root / PASSFILE)
        rules = [
            line.split("#", 1)[0].split()
            for line in (pg / "pg_hba.conf").read_text(encoding="utf-8").splitlines()
        ]
        if not any(rules) or any(row and row[-1] != "scram-sha-256" for row in rules):
            raise PermissionError("private database authentication required")
        server = get_server(pg)
        return make_conninfo(
            host="127.0.0.1",
            port=server.get_postmaster_info().port,
            user="postgres",
            dbname="postgres",
            # Explicit empty password selects the passfile even if another
            # PostgreSQL installation set a machine-wide PGPASSWORD.
            password="",
            passfile=str(root / PASSFILE),
            require_auth="scram-sha-256",
        )
