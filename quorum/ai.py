"""Hospital-approved AI destinations and the only model transport."""

import json
import os
import re
from contextlib import aclosing
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import httpx
from fastapi import HTTPException, Query, Request
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from . import planner
from .access import handoff, reader
from .accounts import Body, authenticated, session
from .health import incident
from .plan import parse_json, require
from .screening import screen

OUTSIDE = dict(zip(("openai", "muse", "groq"), planner.SERVICES, strict=True))
ServiceName = Literal["openai", "muse", "groq", "inside"]


class Connection(Body):
    version: int = Field(ge=0, lt=2**63)
    service: ServiceName
    remove: bool = False
    model: str = Field(default="", max_length=150, pattern=r"^[a-zA-Z0-9_./:+-]*$")


class Policy(Body):
    version: int = Field(ge=0, lt=2**63)
    service: ServiceName | None
    draft_hours: int = Field(ge=1, le=24)
    sent_hours: int = Field(ge=1, le=168)


def inside_url():
    # Server operator establishes the trusted base, never a browser-supplied URL.
    raw = os.getenv("QUORUM_INTERNAL_URL", "").strip().rstrip("/")
    if not raw or len(raw) > 512 or re.search(r"[?#@\s\\]", raw):
        return ""
    try:
        url = httpx.URL(raw)
    except httpx.InvalidURL:
        return ""
    if url.scheme not in ("http", "https") or not url.host or url.userinfo:
        return ""
    if url.host.rstrip(".").lower() in {
        httpx.URL(s.url).host for s in OUTSIDE.values()
    }:
        return ""
    return str(url).rstrip("/").removesuffix("/chat/completions")


def credential(request, service):
    if service == OUTSIDE["openai"]:
        key = getattr(request.app.state, "reviewer_key", "")
        if key:
            return key
    return os.getenv(service.key, "").strip()


def resolve(row, request):
    name = row["service"]
    if name == "inside":
        url = inside_url()
        if url and url == row["endpoint"] and row["model"]:
            return planner.Service("QUORUM_INTERNAL_KEY", url, row["model"], 0, 0)
    else:
        service = OUTSIDE.get(name)
        if (
            service
            and (service.url, service.model) == (row["endpoint"], row["model"])
            and credential(request, service)
        ):
            return service
    return None


def call(request, fn, *args):
    with reader(*request.app.state.connection) as db:
        return db.execute(
            "SELECT quorum_api." + fn + "(" + ",".join(["%s"] * (len(args) + 1)) + ")",
            (session(request), *args),
        ).fetchone()[0]


def settings(request):
    result = call(request, "ai_status")
    if not result:
        raise HTTPException(503, "AI policy unavailable.")
    for row in result["connections"]:
        row["available"] = resolve(row, request) is not None
    result["active"] = next(
        (r for r in result["connections"] if r["service"] == result["chosen"]), None
    )
    return result


def cleanup(connection):
    with reader(*connection) as db:
        db.execute("SELECT quorum_api.ai_clean(), quorum_api.draft_format()")


def install_ai(app, demo):
    @app.get("/ai")
    def status(request: Request):
        role = authenticated(request)["role"]
        state = settings(request)
        if role == "researcher":
            state.pop("connections")
            if hasattr(app.state, "reviewer_key") and not credential(
                request, OUTSIDE["openai"]
            ):
                state["needs_local_key"] = True
        if role == "admin" and not demo:
            state["options"] = [
                {
                    "service": k,
                    "endpoint": v.url,
                    "model": v.model,
                    "available": bool(os.getenv(v.key, "").strip()),
                }
                for k, v in OUTSIDE.items()
            ]
            state["options"].append(
                {
                    "service": "inside",
                    "endpoint": inside_url(),
                    "model": "",
                    "available": bool(inside_url()),
                }
            )
        return state

    @app.get("/ai/activity")
    def activity(
        request: Request, before: int | None = Query(default=None, gt=0, lt=2**63)
    ):
        authenticated(request)
        return call(request, "ai_history", before)

    @app.post("/ai/activity/{number}")
    def open_body(number: int, request: Request):
        authenticated(request)
        if not 0 < number < 2**63:
            raise HTTPException(404)
        value = call(request, "ai_open", number)
        if not value:
            raise HTTPException(404, "Text unavailable or expired.")
        return {"body": value}

    if demo:
        return

    @app.post("/admin/ai")
    def register(body: Connection, request: Request):
        authenticated(request, "admin")
        service = OUTSIDE.get(body.service)
        endpoint = service.url if service else inside_url()
        model = service.model if service else body.model
        if not body.remove and (not endpoint or not model):
            raise HTTPException(422, "Configure the internal service on this server.")
        if not call(
            request,
            "ai_change",
            body.version,
            "remove" if body.remove else "register",
            body.service,
            endpoint,
            model,
            None,
            None,
        ):
            raise HTTPException(409)
        return settings(request)

    @app.post("/officer/ai/stop")
    def stop(request: Request):
        authenticated(request, "officer")
        if not call(request, "ai_change", None, "stop", None, None, None, None, None):
            raise HTTPException(409)
        return settings(request)

    @app.post("/officer/ai")
    def approve(body: Policy, request: Request):
        authenticated(request, "officer")
        if not call(
            request,
            "ai_change",
            body.version,
            "policy",
            body.service,
            None,
            None,
            body.draft_hours,
            body.sent_hours,
        ):
            raise HTTPException(409)
        return settings(request)


class Cancelled(ValueError):
    pass


@dataclass(frozen=True)
class Dispatch:
    request: Request
    draft: UUID
    revision: int
    version: int
    route: dict

    async def send(self, service, body):
        require(
            resolve(self.route, self.request) == service
            and body["model"] == service.model
        )
        if self.route["service"] != "inside":
            require(service in planner.SERVICES)
            question = json.loads(body["messages"][1]["content"])["question"]
            for i, line in enumerate(question.split("\n")):
                require(bool(line) and screen(line, reply=i > 0) == line)
        raw = json.dumps(
            body, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
        encoded = raw.encode()
        require(len(encoded) <= 27000)
        n = await run_in_threadpool(
            call,
            self.request,
            "ai_record",
            self.draft,
            self.revision,
            self.version,
            self.route["service"],
            service.url,
            service.model,
            raw,
        )
        if not n:
            raise Cancelled()
        outcome = "delivery uncertain"

        async def checked_body():
            # The provider may still be connecting when the officer suspends it.
            # The shared row lock covers only handing the bytes to the socket.
            async with handoff(*self.request.app.state.connection) as db:
                cursor = await db.execute(
                    "SELECT quorum_api.ai_dispatch(%s,%s)", (session(self.request), n)
                )
                if not (await cursor.fetchone())[0]:
                    raise Cancelled()
                yield encoded

        try:
            headers = {
                "Content-Type": "application/json",
                "Content-Length": str(len(encoded)),
            }
            key = credential(self.request, service)
            if key:
                headers["Authorization"] = "Bearer " + key
            async with (
                httpx.AsyncClient(
                    trust_env=False, timeout=None, follow_redirects=False
                ) as client,
                aclosing(checked_body()) as stream,
                client.stream(
                    "POST",
                    service.url + "/chat/completions",
                    headers=headers,
                    content=stream,
                ) as response,
            ):
                outcome = "service error"
                response.raise_for_status()
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    require(len(content) <= 65536)
                result = parse_json(content)
                outcome = "responded"
                return result
        except Cancelled:
            outcome = "cancelled"
            raise
        finally:
            self.request.app.state.ai_result = outcome
            if outcome in {"service error", "delivery uncertain"}:
                incident("ai")
            await run_in_threadpool(call, self.request, "ai_outcome", n, outcome)
