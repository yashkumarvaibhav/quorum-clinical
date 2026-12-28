"""Admission before body parsing or PostgreSQL. One shared local file across releases."""

import hmac
import ipaddress
import json
import math
import sqlite3
import time
from collections import OrderedDict
from datetime import UTC, datetime
from pathlib import Path

from fastapi.responses import HTMLResponse, JSONResponse

CONFIG = json.loads(Path(__file__).with_name("limits.json").read_text())
WINDOW = {"burst": CONFIG["burst_seconds"], "hour": 3600, "day": 86400, "week": 604800}
LABEL = {
    "requests": "request",
    "signin": "sign-in and role change",
    "ai": "AI question",
    "count": "count",
}
CATEGORY = {
    "/demo": "signin",
    "/login": "signin",
    "/accept": "signin",
    "/drafts": "ai",
    "/questions": "count",
}


def network(address):
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.packed if ip.version == 4 else ip.packed[:8]


def refusal(block, now, page=False):
    until, scope, kind, period = block
    wait = max(1, math.ceil(until - now))
    when = datetime.fromtimestamp(math.ceil(until), UTC).strftime("%d %b %H:%M:%S UTC")
    who = "This network" if scope == "ip" else "This visitor"
    window = (
        f"{WINDOW['burst']}-second"
        if period == "burst"
        else {"hour": "hourly", "day": "daily", "week": "weekly"}[period]
    )
    message = f"{who} has reached the {window} {LABEL[kind]} limit. Please try again at {when}."
    if kind == "ai":
        message += " You can still build a plan and run it with the form."
    headers = {
        "Retry-After": str(wait),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if page:
        return HTMLResponse(
            '<!doctype html><meta name="viewport" content="width=device-width"><title>Quorum</title><main style="font:18px/1.5 system-ui;max-width:35em;margin:12vh auto;padding:1em"><h1>Quorum</h1><p>'
            + message
            + "</p></main>",
            429,
            headers=headers,
        )
    return JSONResponse(
        {
            "detail": message,
            "limit": kind,
            "window": period,
            "scope": scope,
            "retry_after": wait,
        },
        429,
        headers=headers,
    )


class Limits:
    """Serialized by the serving event loop. SQLite also serializes overlapping releases."""

    def __init__(self, path, key, config=CONFIG):
        self.key = key
        self.config = config
        self.blocked = OrderedDict()
        self.db = sqlite3.connect(path, timeout=0.1, isolation_level=None)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=FULL;
            PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS hits (
                tag BLOB NOT NULL, seq INTEGER NOT NULL, at REAL NOT NULL,
                PRIMARY KEY(tag,seq)
            ) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS expired ON hits(at);
        """)
        self.sweep(time.time())

    def sweep(self, now):
        self.db.execute("DELETE FROM hits WHERE at <= ?", (now - WINDOW["week"],))
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.blocked = OrderedDict(
            (k, v) for k, v in self.blocked.items() if v[0] > now
        )
        self.next_sweep = now + 60

    def tag(self, scope, kind, value):
        return hmac.digest(
            self.key,
            b"traffic-v1/" + scope.encode() + b"/" + kind.encode() + b"/" + value,
            "sha256",
        )[:16]

    def admit(self, peer, kind=None, visitor=None, *, now=None, extra=False):
        now = time.time() if now is None else now
        if now >= self.next_sweep:
            self.sweep(now)
        checks = [] if extra else [("ip", "requests", peer)]
        if kind:
            checks.append(("ip", kind, peer))
            if visitor and kind in self.config["visitor"]:
                checks.append(("visitor", kind, visitor))
        rules = []
        for scope, category, identity in checks:
            tag = self.tag(scope, category, identity)
            previous = self.blocked.get(tag)
            if previous and previous[0] > now:
                return previous
            rules.append((tag, scope, category, self.config[scope][category]))

        self.db.execute("BEGIN IMMEDIATE")
        try:
            inserts = []
            for tag, scope, category, limits in rules:
                row = self.db.execute(
                    "SELECT seq,at FROM hits WHERE tag=? ORDER BY seq DESC LIMIT 1",
                    (tag,),
                ).fetchone()
                seq = 1 if not row else row[0] + 1
                if row:
                    now = max(now, row[1])
                # The Nth most recent event determines the precise next opening.
                # Direct primary-key probes avoid scanning an address's entire week.
                block = None
                for period, n in limits.items():
                    if seq <= n:
                        continue
                    prior = self.db.execute(
                        "SELECT at FROM hits WHERE tag=? AND seq=?", (tag, seq - n)
                    ).fetchone()
                    if prior:
                        expiry = prior[0] + WINDOW[period]
                        if expiry > now and (not block or expiry > block[0]):
                            block = (expiry, scope, category, period)
                if block:
                    self.db.execute("ROLLBACK")
                    self.blocked[tag] = block
                    if len(self.blocked) > 8192:
                        self.blocked.popitem(last=False)
                    return block
                inserts.append((tag, seq, now))
            self.db.executemany("INSERT INTO hits VALUES (?,?,?)", inserts)
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise
        return None
