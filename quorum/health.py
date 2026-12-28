"""Coarse loopback status and allowlisted operational events only."""

import json
import sys
from datetime import UTC, datetime
from html import escape

import psycopg
from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

from .access import GRANTS, reader
from .store import DRAFT_FORMAT, SCHEMA_VERSION

EVENTS = frozenset(
    {
        "database",
        "cleanup",
        "unverified",
        "unexpected",
        "throttle",
        "capacity",
        "ai",
        "readiness",
    }
)


def incident(event):
    # Deliberately no request, exception, SQL, URL or arbitrary labels.
    if event in EVENTS:
        print(
            json.dumps(
                {"utc": datetime.now(UTC).isoformat(timespec="seconds"), "event": event}
            ),
            file=sys.stderr,
            flush=True,
        )


def capabilities(db, mode):
    return db.execute(
        """
        SELECT NOT pg_is_in_recovery() AND current_setting('transaction_read_only')='off',
            bool_and(has_function_privilege(signature,'EXECUTE'))
        FROM unnest(%s::text[]) signature
    """,
        (["quorum_api." + fn for fn in GRANTS[mode]],),
    ).fetchone()


def inspect(connection):
    url, site, mode = connection
    state = {
        "database": "unavailable",
        "expected_schema": SCHEMA_VERSION,
        "schema": None,
        "count_revision": None,
        "draft_format": None,
        "cleanup": False,
        "writable": False,
        "grants": False,
        "sign_in": "demo" if mode in ("demo", "public") else "unavailable",
    }
    try:
        with reader(*connection, probe=True) as db:
            row = db.execute("SELECT quorum_api.health()").fetchone()[0]
            state["database"] = "connected"
            if row:
                for field in ("schema", "count_revision", "draft_format"):
                    if type(row.get(field)) is int:
                        state[field] = row[field]
                state["cleanup"] = row.get("cleanup") is True
            state["writable"], state["grants"] = capabilities(db, mode)
        if mode not in ("demo", "public"):
            with reader(url, site, "auth", probe=True) as db:
                if all(capabilities(db, "auth")) and db.execute(
                    "SELECT quorum_api.schema_version()"
                ).fetchone() == (SCHEMA_VERSION,):
                    state["sign_in"] = "connected"
    except (psycopg.Error, OSError, ValueError):
        pass
    return state


def install_health(app):
    app.state.ai_result = "untested"
    app.state.initialized = True

    @app.get("/health/live")
    async def live():
        return {"status": "alive"}

    @app.get("/health")
    def health(request: Request):
        state = inspect(app.state.connection)
        ready = (
            app.state.initialized
            and state["schema"] == SCHEMA_VERSION
            and state["count_revision"] == 2
            and state["draft_format"] == DRAFT_FORMAT
            and state["cleanup"]
            and state["writable"]
            and state["grants"]
            and state["sign_in"] != "unavailable"
        )
        status = 200 if ready else 503
        info = {
            "status": "ready" if ready else "unavailable",
            **state,
            "count_requests": app.state.counts,
            "count_limit": 96,
            "draft_steps": app.state.steps,
            "draft_limit": app.state.step_limit,
            "last_ai_transport": app.state.ai_result,
        }
        if "text/html" not in request.headers.get("accept", ""):
            return JSONResponse(info, status)
        rows = "".join(
            f"<tr><th>{key.replace('_', ' ').capitalize()}</th><td>{escape(str(value)) if value is not None else 'Unknown'}</td></tr>"
            for key, value in info.items()
            if key != "status"
        )
        return HTMLResponse(
            f"""<!doctype html><html lang=en><meta name=viewport content="width=device-width, initial-scale=1">
        <title>Quorum health</title><style>
        body{{margin:3rem auto;padding:0 1rem;max-width:32rem;color:#12293b;font:1rem/1.5 system-ui}}
        h1{{color:{"#006852" if ready else "#9b3217"}}}
        table{{width:100%;border-collapse:collapse}}th,td{{padding:.45rem 0;border-bottom:1px solid #d7e3e5}}
        th{{text-align:left}}td{{text-align:right}}</style>
        <main>Quorum · Synthetic data<h1>Service {info["status"]}</h1>
        <table>{rows}</table><p>Refresh for a new reading. The optional AI service is never contacted by this check.</p></main></html>""",
            status,
            headers={
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
            },
        )
