"""Loopback FastAPI service. No operator connection or live labels in HTTP."""

import argparse
import asyncio
import base64
import gzip
import hashlib
import json
import os
import socket
import sys
import webbrowser
from decimal import InvalidOperation
from importlib.resources import files
from typing import Literal
from uuid import UUID

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware

from .access import SchemaMismatch, ask, manual, provision, reader, reader_url
from .accounts import Role, authenticated, first_admin, install, session
from .ai import cleanup, install_ai
from .catalog import entries, search
from .drafts import install_drafts
from .health import incident, install_health
from .operations import install_manager
from .plan import Plan, parse_json

UNAVAILABLE = {
    "status": "unavailable",
    "reason": "No verified answer. Try again later.",
}
INVALID = {
    "status": "invalid plan",
    "reason": "Check event types, timing, age and canonical lab units. Unmapped labs support occurrence only.",
}


class Released(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["released"]
    count: int
    recount: int
    held_tests: list[str]
    verified: Literal[True]
    limitations: list[str]


class Refused(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["refused"]
    reason: Literal["Privacy rules prevent release.", "Too close to another group."]


class Concept(BaseModel):
    kind: Literal["diagnosis", "drug", "product", "lab"]
    name: str
    term: str
    unit: str | None = None
    ingredients: list[str] | None = None


class ExactRequest(Request):
    async def json(self):
        # Do not let a binary float round a threshold or lose duplicate keys.
        try:
            return parse_json(await self.body())
        except (ValueError, InvalidOperation, RecursionError):
            raise json.JSONDecodeError("invalid plan", "", 0) from None


class ExactRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def exact(request: Request):
            return await handle(ExactRequest(request.scope, request.receive))

        return exact


CATALOG = {(item["kind"], item["term"]): item for item in entries()}


def public_plan(payload, audit, labels):
    # Only reconstruct the typed language. Never forward arbitrary text or
    # ingredient expansions from the database to a history viewer.

    def clause(e):
        term = e["term"]
        key = (e["kind"], term)
        if key in CATALOG:
            labels[key] = CATALOG[key]
        elif audit:
            term = "unlisted"
        event = {e["kind"]: term}
        for key, default in (
            ("op", None),
            ("unit", None),
            ("value", None),
            ("when", "any"),
            ("within_days", None),
            ("exclude", False),
            ("latest", False),
            ("first", False),
            ("distinct_days", False),
            ("upper_op", None),
            ("upper_value", None),
            ("min_count", 1),
        ):
            if e.get(key, default) != default:
                event[key] = e[key]
        return event

    plan = {
        key: payload[key]
        for key in ("min_age", "max_age", "sex")
        if payload.get(key) is not None
    }
    if payload.get("anchor"):
        plan["anchor"] = clause(payload["anchor"])
    for key in ("all", "any"):
        if payload.get(key):
            plan[key] = [clause(e) for e in payload[key]]
    return plan


class PublicCompression(GZipMiddleware):
    """Compress only public files. Never mix credentials or private data into compressed responses."""

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if path in {"/", "/quorum.svg"} or path.startswith("/assets/"):
            await super().__call__(scope, receive, send)
        else:
            await self.app(scope, receive, send)


def application(
    site, url, port, demo=False, *, public_host=None, invented=None, landing=None
):
    public = public_host is not None
    invented = public if invented is None else invented
    if invented and not demo:
        raise ValueError("invented hospital requires demo mode")
    app = FastAPI(
        title="Quorum · synthetic research counts",
        version="1.0",
        openapi_url=None if public else "/openapi.json",
        docs_url=None,
        redoc_url=None,
        description="Search the reviewed vocabulary, then POST a plan. Results count distinct people. All dates are calendar days. Exclusion means no matching event on record.",
    )
    app.add_middleware(PublicCompression, compresslevel=6, minimum_size=256)
    app.router.route_class = ExactRoute
    # Both independent SQL paths are CPU-bound. On the two-core public
    # host, queue on the event loop instead of contending in PostgreSQL.
    slots = asyncio.Semaphore(2 if public else 8)
    app.state.counts = 0
    waiting = {}

    async def execute(fn, *args):
        await asyncio.wait_for(slots.acquire(), timeout=5)
        try:
            return await run_in_threadpool(fn, *args)
        finally:
            slots.release()

    async def collect(key, plan):
        # Close the batch before execution. Never reuse a completed result,
        # even for the same question or the same session.
        try:
            await asyncio.sleep(0.035)
        finally:
            tokens, _ = waiting.pop(key)
        return await execute(manual, app.state.connection, plan, tokens)

    async def submit(plan, token):
        key = plan.model_dump_json()
        if key not in waiting:
            waiting[key] = ([], asyncio.create_task(collect(key, plan)))
        tokens, task = waiting[key]
        index = len(tokens)
        tokens.append(token)
        return (await asyncio.shield(task))[index]

    install(app, url, site, demo, public, invented)
    install_manager(app, demo)
    install_ai(app, demo)
    install_drafts(app)
    install_health(app)

    @app.exception_handler(psycopg.errors.InsufficientPrivilege)
    async def denied(request, exc):
        return JSONResponse({"detail": "Access denied."}, 403)

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(OSError)
    async def offline(request, exc):
        request.state.failure = "database"
        return JSONResponse(UNAVAILABLE, 503)

    @app.get("/workspace/{role}")
    def workspace(role: Role, request: Request):
        return authenticated(request, role)

    def logbook(request, audit, before):
        authenticated(request, "officer" if audit else "researcher")
        with reader(*app.state.connection) as db:
            rows = db.execute(
                "SELECT * FROM quorum_api.logbook(%s,%s,%s)",
                (session(request), audit, before),
            ).fetchall()
        result = []
        labels = {}
        for seq, stamp, who, payload, outcome, total in rows:
            entry = {
                "time": stamp,
                "plan": public_plan(payload["question"], audit, labels),
                "status": outcome,
            }
            if audit:
                entry["who"] = who
                if payload.get("previous"):
                    entry["previous"] = {
                        "plan": public_plan(payload["previous"], True, labels),
                        "time": payload["time"],
                    }
                elif payload.get("group"):
                    entry["group"] = payload["group"]
            elif outcome == "released":
                entry["count"] = total
            result.append(entry)
        return {
            "items": result,
            "labels": list(labels.values()),
            "next": rows[-1][0] if len(rows) == 50 else None,
        }

    @app.get("/changes")
    def changes(
        request: Request, before: int | None = Query(default=None, gt=0, lt=2**63)
    ):
        if authenticated(request)["role"] not in ("admin", "officer"):
            raise HTTPException(403, "Access denied.")
        with reader(*app.state.connection) as db:
            return db.execute(
                "SELECT quorum_api.changes(%s,%s)", (session(request), before)
            ).fetchone()[0]

    @app.get("/history")
    def history(request: Request, before: int | None = None):
        return logbook(request, False, before)

    @app.get("/decisions")
    def decisions(request: Request, before: int | None = None):
        return logbook(request, True, before)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        headers = request.headers
        host = headers.get("host", "")
        invalid = (
            False
            if public
            else (
                host not in {f"127.0.0.1:{port}", f"localhost:{port}"}
                or headers.get("origin", f"http://{host}") != f"http://{host}"
            )
        )
        if request.method == "POST":
            size = headers.get("content-length", "")
            invalid |= (
                len(headers.getlist("content-length")) != 1
                or not size.isascii()
                or not size.isdigit()
                or len(size) > 5
                or not 0 < int(size) <= 8192
                or "transfer-encoding" in headers
                or headers.get("content-type", "").split(";")[0].strip().lower()
                != "application/json"
            )
        if invalid:
            response = JSONResponse({"status": "invalid request"}, 400)
        elif not app.state.initialized and request.scope["path"] not in (
            "/health",
            "/health/live",
        ):
            response = JSONResponse(UNAVAILABLE, 503)
        else:
            try:
                response = await call_next(request)
            except Exception:  # noqa: BLE001 - Do not forward exception text into ASGI logs.
                request.state.failure = "unexpected"
                response = JSONResponse(UNAVAILABLE, 500)
        if response.status_code >= 500:
            default = "readiness" if request.scope["path"] == "/health" else "capacity"
            incident(getattr(request.state, "failure", default))
        elif response.status_code == 429:
            incident("throttle")
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse(
            INVALID
            if request.url.path == "/questions"
            else {"detail": "Check the supplied fields."},
            422,
        )

    @app.get("/docs", include_in_schema=False)
    def docs():
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title=app.title,
            swagger_js_url="/docs/swagger-ui-bundle.js",
            swagger_css_url="/docs/swagger-ui.css",
            swagger_favicon_url="data:,",
            swagger_ui_parameters={"validatorUrl": None, "defaultModelsExpandDepth": 1},
        )

    @app.get("/docs/{asset}", include_in_schema=False)
    def docs_asset(asset: Literal["swagger-ui.css", "swagger-ui-bundle.js"]):
        return FileResponse(files("fastapi_offline") / "static" / asset)

    @app.get("/search", response_model=list[Concept], response_model_exclude_none=True)
    def vocabulary(
        request: Request,
        q: str = Query(min_length=1, max_length=80),
        kind: Literal["diagnosis", "drug", "product", "lab"] | None = None,
    ):
        """Search reviewed names and codes. Use kind and term as the selector key and value. No live frequencies."""
        authenticated(request, "researcher")
        return search(q, kind)

    @app.post(
        "/questions",
        response_model=Released | Refused,
        responses={503: {"description": "No verified count"}},
    )
    async def questions(plan: Plan, request: Request, draft: UUID | None = None):
        """Count patients. Require every all clause plus at least one any clause when supplied."""
        token = session(request)
        if app.state.counts >= 96:
            return JSONResponse(UNAVAILABLE, 503, headers={"Retry-After": "1"})

        def decide():
            authenticated(request, "researcher")
            return ask(
                url, site, plan, session(request), app.state.connection[2], draft
            )

        # Wait on the event loop, never in a worker or database transaction.
        app.state.counts += 1
        try:
            if draft is None:
                result = await submit(plan, token)
                if result is None:
                    await run_in_threadpool(authenticated, request, "researcher")
                    return JSONResponse({"detail": "Access denied."}, 403)
            else:
                result = await execute(decide)
            if result is None:
                return JSONResponse(
                    {"detail": "This draft is no longer available."}, 409
                )
            if result.get("status") == "unavailable":
                request.state.failure = "unverified"
                return JSONResponse(UNAVAILABLE, 503)
            return result
        except TimeoutError:
            return JSONResponse(UNAVAILABLE, 503, headers={"Retry-After": "1"})
        except ValueError:
            request.state.failure = "unverified"
            return JSONResponse(UNAVAILABLE, 503)
        finally:
            app.state.counts -= 1

    static = files("quorum") / "static"
    app.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

    page = "invented" if invented else "demo" if demo else "index"
    html = (static / (page + ".html")).read_text(encoding="utf-8")
    if landing:
        # Only verified, typed aggregates. No paths or data labels in page markup.
        encoded = json.dumps(landing, allow_nan=False, separators=(",", ":")).replace(
            "<", r"\u003c"
        )
        html = html.replace(
            "DEMO_SIZE",
            format(landing["population"], ",") if landing["population"] else "Sample",
        )
        html = html.replace(
            "</head>",
            f'<script id="examples" type="application/json">{encoded}</script></head>',
        )
    early = (files("quorum") / "early.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(early.encode()).digest()).decode()
    html = html.replace("</body>", "<script>" + early + "</script></body>")
    if demo:
        attributes = "data-demo data-invented" if invented else "data-demo"
        html = html.replace('<html lang="en">', f'<html lang="en" {attributes}>')

    # No visitor data or tokens in these static responses. Compress once,
    # outside the event loop, rather than once per visitor in a burst.
    compressed = gzip.compress(html.encode(), compresslevel=6, mtime=0)

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    @app.get("/app", include_in_schema=False)
    async def product(request: Request):
        encoded = "gzip" in request.headers.get("accept-encoding", "")
        return HTMLResponse(
            compressed if encoded else html,
            headers={
                "Vary": "Accept-Encoding",
                **({"Content-Encoding": "gzip"} if encoded else {}),
                "Content-Security-Policy": f"default-src 'self'; script-src 'self' 'sha256-{digest}'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            },
        )

    @app.get("/quorum.svg", include_in_schema=False)
    def logo():
        return FileResponse(static / "quorum.svg")

    @app.get("/third-party-notices.txt", include_in_schema=False)
    def credits():
        return FileResponse(static / "third-party-notices.txt")

    if public:
        from .public import protect_public

        protect_public(app, public_host)
    return app


class Server:
    """Pre-bind the socket so tests and operators can request a free port."""

    def __init__(self, site, port, demo=False, *, invented=False, listener=None):
        url = reader_url()
        if demo and os.getenv("DATABASE_URL"):
            raise ValueError("local demo only")
        connection = (url, site, "public" if invented else "demo" if demo else "reader")
        initialized = False
        try:
            try:
                cleanup(connection)
            except (psycopg.errors.UndefinedFunction, SchemaMismatch):
                if os.getenv("DATABASE_URL") or os.getenv("QUORUM_API_DATABASE_URL"):
                    raise
                provision(site)
                cleanup(connection)
            initialized = True
        except (psycopg.Error, OSError):
            # Serve probes only until the initial retention pass succeeds.
            incident("database")
        self.socket = listener or socket.create_server(("127.0.0.1", port))
        self.server_port = self.socket.getsockname()[1]
        from .landing import examples

        landing = examples(site, invented) if demo and initialized else None
        self.app = application(
            site, url, self.server_port, demo, invented=invented, landing=landing
        )
        self.app.state.initialized = initialized
        self.server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                access_log=False,
                proxy_headers=False,
                log_config=None,
                log_level="critical",
                ws="none",
                server_header=False,
                lifespan="off",
            )
        )

    def serve_forever(self, poll_interval=None):
        from threading import Event, Thread

        done = Event()

        def sweep():
            while not done.wait(60 if self.app.state.initialized else 3):
                try:
                    cleanup(self.app.state.connection)
                    self.app.state.initialized = True
                except (psycopg.Error, OSError):
                    incident("cleanup")

        task = Thread(target=sweep, daemon=True)
        task.start()
        try:
            # psycopg's async handoff needs socket readers on Windows.
            if sys.platform == "win32":
                with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
                    runner.run(self.server.serve(sockets=[self.socket]))
            else:
                self.server.run(sockets=[self.socket])
        finally:
            done.set()
            task.join(5)

    def shutdown(self):
        self.server.should_exit = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.shutdown()
        self.socket.close()


def reviewer_site(site):
    """Only default local --demo may fall back. Never use a failed read as absence."""
    from .exhibit import MARKER, SITE, prepare
    from .store import connect, home

    if site.int or any(
        os.getenv(name)
        for name in (
            "DATABASE_URL",
            "QUORUM_API_DATABASE_URL",
            "QUORUM_AUTH_DATABASE_URL",
        )
    ):
        return site, False
    root = home()
    if (root / "pg").exists():
        with connect() as db:
            if (
                db.execute("SELECT to_regclass('quorum_private.sites')").fetchone()[0]
                and db.execute(
                    "SELECT 1 FROM quorum_private.sites WHERE hospital=%s AND snapshot_digest IS NOT NULL",
                    (site,),
                ).fetchone()
            ):
                return site, False
    # Separate directory, key, install marker, users and ledger. The regular
    # loader in another process keeps the operator's original QUORUM_HOME.
    os.environ["QUORUM_HOME"] = str(root / MARKER)
    os.environ.pop("QUORUM_KEY_FILE", None)
    prepare()
    return SITE, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hospital", type=UUID, default=UUID(int=0))
    parser.add_argument("--port", type=int, default=8080)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--demo", action="store_true", help="local synthetic reviewer accounts"
    )
    group.add_argument(
        "--bootstrap",
        action="store_true",
        help="create the first administrator at a private terminal",
    )
    parser.add_argument("--no-browser", action="store_true")
    group.add_argument(
        "--provision",
        action="store_true",
        help="operator only: create the hospital reader and exit",
    )
    args = parser.parse_args()
    try:
        if args.bootstrap:
            try:
                first_admin(args.hospital)
            except (ValueError, EOFError):
                print(
                    "Bootstrap refused. Check terminal, address, password and existing accounts.",
                    file=sys.stderr,
                )
                return 1
            print("Administrator created.")
        elif args.provision:
            provision(args.hospital)
            print("Hospital reader provisioned.")
        else:
            site, invented = (
                reviewer_site(args.hospital) if args.demo else (args.hospital, False)
            )
            with Server(site, args.port, args.demo, invented=invented) as server:
                print(
                    f"Local synthetic question API on port {server.server_port}",
                    flush=True,
                )
                if not args.no_browser:
                    from threading import Thread

                    Thread(
                        target=webbrowser.open,
                        args=(f"http://127.0.0.1:{server.server_port}/",),
                        daemon=True,
                    ).start()
                server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (psycopg.Error, OSError, ValueError, RuntimeError, OverflowError):
        print(
            "API unavailable. Check the load, reader provisioning, connection settings and port.",
            file=sys.stderr,
        )
        return 1
    return 0
