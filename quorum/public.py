"""Public installation entry point. Only the Caddy Unix socket is exposed."""

import argparse
import asyncio
import json
import logging
import os
import re
import secrets
import socket
import sqlite3
import time
from pathlib import Path
from threading import Event, Thread

import httpx
import psycopg
import uvicorn
from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse
from psycopg.types.json import Jsonb

from .access import reader, reader_url, reuse_public_connections
from .accounts import ALLOWANCE
from .ai import cleanup
from .api import application
from .exhibit import QUESTIONS, SITE, backup, prepare, reconcile
from .health import incident
from .landing import examples
from .limits import CATEGORY, Limits, network, refusal
from .plan import Plan
from .store import home, secret

SOCKET = Path("/run/quorum/api.sock")
GATE = Path("/run/traffic.lock")
KEY = Path("/run/secrets/openai")


def domain(value):
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if len(value) > 253 or not re.fullmatch(rf"(?:{label}\.)+[a-z]{{2,63}}", value):
        raise ValueError("invalid host")
    return value


def protect_public(app, host):
    domain(host)
    folder = (
        Path(os.environ["QUORUM_USAGE"]) if "QUORUM_USAGE" in os.environ else home()
    )
    limits = Limits(folder / "usage.sqlite", secret())
    app.state.limits = limits
    slot = os.environ.get("QUORUM_SLOT")

    @app.middleware("http")
    async def edge(request: Request, call_next):
        headers = request.headers
        path = request.scope["path"]
        # Caddy replaces the peer field, removes the check flag and supplies
        # HTTPS. There is no other network listener, even inside the container.
        private = not headers.getlist("x-quorum-peer")
        if private and path == "/health" and request.method == "GET":
            return await call_next(request)
        post = request.method == "POST"
        if not private and "x-quorum-check" not in headers:
            try:
                peer = network(headers["x-quorum-peer"])
            except ValueError:
                return JSONResponse({"detail": "Invalid address."}, 403)
            kind = CATEGORY.get(path) if post else None
            visitor = (
                request.cookies.get(ALLOWANCE, "").encode()
                if kind in ("ai", "count") or path.endswith("/step")
                else None
            )
            request.state.traffic = (peer, visitor)
            try:
                block = await limits.reserve(peer, kind, visitor)
            except sqlite3.Error:
                return JSONResponse(
                    {"detail": "Service busy. Please retry shortly."},
                    503,
                    headers={"Retry-After": "2"},
                )
            if block:
                return refusal(
                    block,
                    time.time(),
                    "text/html" in headers.get("accept", "") and not post,
                )
            if (
                headers.get("x-quorum-plain") == "1"
                and headers.get("x-forwarded-proto") == "http"
            ):
                target = request.scope["raw_path"].decode("ascii")
                if request.scope["query_string"]:
                    target += "?" + request.scope["query_string"].decode("ascii")
                return RedirectResponse("https://" + host + target, 308)
        if (
            private
            or path.startswith(("/docs", "/health", "/openapi"))
            or headers.getlist("host") not in ([host], [host + ":443"])
            or headers.getlist("x-forwarded-proto") != ["https"]
            or len(headers.getlist("x-quorum-peer")) != 1
            or (post or "origin" in headers)
            and headers.getlist("origin") != ["https://" + host]
            or post
            and headers.get("sec-fetch-site", "same-origin") != "same-origin"
            or not post
            and (
                (
                    request.method != "GET"
                    and not (path == "/" and request.method == "HEAD")
                )
                or "transfer-encoding" in headers
                or headers.get("content-length", "0") != "0"
            )
        ):
            return JSONResponse({"detail": "Request refused."}, 403)
        # The Unix hop is cleartext. Keep framework-generated redirects on
        # HTTPS, including a slash correction that preserves a POST body.
        request.scope["scheme"] = "https"
        # A killed installer drops its flock. A candidate routed by Caddy
        # before the atomic rename must still never serve its own snapshot.
        if slot and path != "/config" and "x-quorum-check" not in headers:
            try:
                active = os.readlink("/run/release/Caddyfile") == slot
            except OSError:
                active = False
            if not active:
                return JSONResponse(
                    {"detail": "Update in progress. Please retry shortly."},
                    503,
                    headers={"Retry-After": "2"},
                )
        if (
            path == "/"
            or path.startswith("/assets/")
            or path in {"/app", "/config", "/quorum.svg"}
        ):
            return await call_next(request)
        # The host holds this lock during the database handover. Only the
        # socket-local self-test is allowed to write to a staged copy.
        if GATE.exists() and "x-quorum-check" not in headers:
            with GATE.open("rb") as gate:  # noqa: ASYNC230 - local lock, nonblocking
                try:
                    # Only a server handover needs the Unix lock. Desktop
                    # tests also exercise this middleware without an installer.
                    import fcntl

                    fcntl.flock(gate, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except (ImportError, BlockingIOError):
                    return JSONResponse(
                        {"detail": "Update in progress. Please retry shortly."},
                        503,
                        headers={"Retry-After": "10"},
                    )
                return await call_next(request)
        return await call_next(request)


def probe(host, full):
    with httpx.Client(
        transport=httpx.HTTPTransport(uds=str(SOCKET)),
        base_url="http://" + host,
        timeout=12,
    ) as client:
        client.get("/health").raise_for_status()
        if not full:
            return
        client.headers.update(
            {
                "x-quorum-peer": "127.0.0.1",
                "x-forwarded-proto": "https",
                "origin": "https://" + host,
                "x-quorum-check": "1",
            }
        )
        for path in ("/", "/app", "/config"):
            client.get(path).raise_for_status()
        for role, path in (
            ("admin", "/admin/members"),
            ("manager", "/manager/loads"),
            ("officer", "/decisions"),
            ("researcher", "/ai"),
        ):
            login = client.post("/demo", json={"role": role}).raise_for_status()
            client.headers["cookie"] = "; ".join(
                v.split(";")[0] for v in login.headers.get_list("set-cookie")
            )
            client.get(path).raise_for_status()
        # Compare with the decisions reserved for this installation.
        # Arbitrary supplied folders can legitimately refuse any example.

        page = client.get("/").raise_for_status().text
        snapshot = json.loads(
            page.split('id="examples" type="application/json">', 1)[1].split(
                "</script>", 1
            )[0]
        )
        # Use the same restricted login and release check in a transaction
        # that is rolled back. Probes must never appear as visitor activity.
        with reader(reader_url(), SITE, "public") as db:
            token = secrets.token_bytes(32)
            db.execute("SELECT quorum_api.visit('researcher',%s,%s)", (token, token))
            for key, (_, plan) in QUESTIONS.items():
                if plan is None:
                    continue
                result = db.execute(
                    "SELECT quorum_api.ask(%s,%s)",
                    (token, Jsonb(Plan.parse(plan).payload())),
                ).fetchone()[0]
                expected = snapshot["slider"][
                    {"standard": "57", "near": "58", "rare": "90"}[key]
                ]
                if result["status"] != (
                    "released" if expected["kind"] == "released" else "refused"
                ) or result.get("count") != expected.get("count"):
                    raise ValueError("invalid example")
            db.rollback()
        client.post("/logout", json={}).raise_for_status()


async def serve(host, invented, landing):
    import anyio

    anyio.to_thread.current_default_thread_limiter().total_tokens = 14
    url = reader_url()
    reuse_public_connections(url)
    app = application(
        SITE, url, 0, True, public_host=host, invented=invented, landing=landing
    )
    cleanup(app.state.connection)
    done = Event()

    def sweep():
        while not done.wait(60):
            try:
                cleanup(app.state.connection)
            except (psycopg.Error, OSError):
                incident("cleanup")

    async def expire_traffic():
        while True:
            await asyncio.sleep(60)
            try:
                app.state.limits.sweep(time.time())
            except sqlite3.Error:
                incident("cleanup")

    expiry = asyncio.create_task(expire_traffic())
    thread = Thread(target=sweep, daemon=True)
    thread.start()
    SOCKET.unlink(missing_ok=True)
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(str(SOCKET))
            SOCKET.chmod(0o660)
            sock.listen(128)
            config = uvicorn.Config(
                app,
                proxy_headers=False,
                access_log=False,
                server_header=False,
                log_config=None,
                ws="none",
                lifespan="off",
                limit_concurrency=160,
                timeout_keep_alive=5,
            )
            await uvicorn.Server(config).serve(sockets=[sock])
    finally:
        expiry.cancel()
        app.state.limits.db.close()
        done.set()
        thread.join(5)


OPERATOR_EVENTS = {
    "backup-start": "backup",
    "backup-done": "saved",
    "nightly-start": "nightly",
    "nightly-done": "scheduled",
    "restored": "restore",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            *OPERATOR_EVENTS,
            "serve",
            "backup",
            "check",
            "probe",
            "load",
            "reset-history",
            "carry",
            "reconcile",
        ],
    )
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        host = domain(os.environ["QUORUM_DOMAIN"])
        if args.action in ("load", "reset-history"):
            invented = prepare(
                Path("/source") if args.action == "load" else None,
                reset=args.action == "reset-history",
            )
            examples(SITE, True)
        elif args.action == "reconcile":
            reconcile()
            examples(SITE, True)
        elif args.action == "carry":
            from .store import connect

            with connect() as db:
                db.execute(
                    "UPDATE quorum_private.public_limits SET carried_day=%s,carried_cost=%s",
                    (os.environ["PRIOR_DAY"], int(os.environ["PRIOR_COST"])),
                )
        elif args.action in OPERATOR_EVENTS:
            from .store import connect

            with connect() as db:
                db.execute(
                    "SELECT quorum_private.record_change(%s,%s)",
                    (SITE, OPERATOR_EVENTS[args.action]),
                )
        elif args.action == "backup":
            backup()
        elif args.action != "serve":
            probe(host, args.action == "check")
        else:
            invented = prepare()
            landing = examples(SITE, True)
            # Never accept a key from a browser, Docker argument or image.
            os.environ["OPENAI_API_KEY"] = KEY.read_text().strip()
            if not os.environ["OPENAI_API_KEY"] or not GATE.is_file():
                raise ValueError("missing server configuration")
            asyncio.run(serve(host, invented, landing))
    except Exception:  # noqa: BLE001 - sanitize even startup and probe failures
        incident("unexpected")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
