"""Loopback FastAPI service. No operator connection or live labels in HTTP."""

import argparse
import json
import socket
import sys
from decimal import InvalidOperation
from importlib.resources import files
from threading import BoundedSemaphore
from typing import Literal
from uuid import UUID

import psycopg
import uvicorn
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict

from .access import ask, provision, reader, reader_url
from .catalog import search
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
    verified: Literal[True]
    limitations: list[str]


class Refused(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["refused"]
    reason: Literal["Privacy rules prevent release."]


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


def application(site, url, port):
    app = FastAPI(
        title="Quorum · synthetic research counts",
        version="1.0",
        docs_url=None,
        redoc_url=None,
        description="Search the reviewed vocabulary, then POST a plan. Results count distinct people. All dates are calendar days. Exclusion means no matching event on record.",
    )
    app.router.route_class = ExactRoute
    slots = BoundedSemaphore(8)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        headers = request.headers
        host = headers.get("host", "")
        invalid = (
            host not in {f"127.0.0.1:{port}", f"localhost:{port}"}
            or headers.get("origin", f"http://{host}") != f"http://{host}"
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
        else:
            response = await call_next(request)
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
        return JSONResponse(INVALID, 422)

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
        q: str = Query(min_length=1, max_length=80),
        kind: Literal["diagnosis", "drug", "product", "lab"] | None = None,
    ):
        """Search reviewed names and codes. Use kind and term as the selector key and value. No live frequencies."""
        return search(q, kind)

    @app.post(
        "/questions",
        response_model=Released | Refused,
        responses={503: {"description": "No verified count"}},
    )
    def questions(plan: Plan):
        """Count patients. Require every all clause plus at least one any clause when supplied."""
        if not slots.acquire(blocking=False):
            return JSONResponse(UNAVAILABLE, 503)
        try:
            result = ask(url, site, plan)
            if result.get("status") == "unavailable":
                return JSONResponse(UNAVAILABLE, 503)
            return result
        except (psycopg.Error, OSError, ValueError):
            return JSONResponse(UNAVAILABLE, 503)
        finally:
            slots.release()

    return app


class Server:
    """Pre-bind the socket so tests and operators can request a free port."""

    def __init__(self, site, port):
        url = reader_url()
        with reader(url, site):
            pass
        self.socket = socket.create_server(("127.0.0.1", port))
        self.server_port = self.socket.getsockname()[1]
        self.app = application(site, url, self.server_port)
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
        self.server.run(sockets=[self.socket])

    def shutdown(self):
        self.server.should_exit = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.shutdown()
        self.socket.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hospital", type=UUID, default=UUID(int=0))
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--provision",
        action="store_true",
        help="operator only: create the hospital reader and exit",
    )
    args = parser.parse_args()
    try:
        if args.provision:
            provision(args.hospital)
            print("Hospital reader provisioned.")
        else:
            with Server(args.hospital, args.port) as server:
                print(
                    f"Local synthetic question API on port {server.server_port}",
                    flush=True,
                )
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
