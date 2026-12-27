"""One browser request advances at most one model step."""

import asyncio
import time
from uuid import UUID

from fastapi import Request
from psycopg.types.json import Jsonb
from pydantic import Field

from . import planner
from .access import reader
from .accounts import Body, authenticated, session


class Start(Body):
    question: str


class Step(Body):
    revision: int = Field(ge=0, le=6)
    reply: str | None = None


FALLBACK = {"state": "gave_up", "steps": []}


def query(request, statement, *args):
    with reader(*request.app.state.connection) as db:
        return db.execute(statement, (session(request), *args)).fetchone()[0]


def view(which, row):
    if not row:
        return FALLBACK
    data = row["data"]
    result = {k: row[k] for k in ("revision", "state", "pending")}
    result.update(id=which, steps=data["steps"])
    if row["state"] == "needs_answer":
        result.update(prompt=data["prompt"], question=data["question"])
    if row["state"] == "ready":
        result.update(plan=data["plan"], labels=data.get("matches", []))
    return result


def install_drafts(app, demo):
    @app.post("/drafts")
    def start(body: Start, request: Request):
        authenticated(request, "researcher")
        question = planner.screen(body.question)
        if not question:
            return {**FALLBACK, "reason": "screen"}
        if demo or planner.configured() is None:
            return {**FALLBACK, "reason": "offline"}
        which = query(request, "SELECT quorum_api.new_draft(%s,%s)", question)
        return read(which, request) if which else FALLBACK

    @app.get("/drafts/{which}")
    def read(which: UUID, request: Request):
        authenticated(request, "researcher")
        if demo:
            return FALLBACK
        return view(which, query(request, "SELECT quorum_api.draft(%s,%s)", which))

    @app.post("/drafts/{which}/step")
    def step(which: UUID, body: Step, request: Request):
        authenticated(request, "researcher")
        if demo:
            return FALLBACK
        reply = (
            planner.screen(body.reply, reply=True) if body.reply is not None else None
        )
        before = time.monotonic()
        row = query(
            request,
            "SELECT quorum_api.claim_draft(%s,%s,%s,%s)",
            which,
            body.revision,
            reply,
        )
        if not row or not row["pending"]:
            return read(which, request)
        seconds = float(row["seconds"]) - (time.monotonic() - before)
        state, cost = asyncio.run(planner.advance(row["data"], seconds))
        row = query(
            request,
            "SELECT quorum_api.finish_draft(%s,%s,%s,%s,%s,%s)",
            which,
            row["revision"],
            state,
            Jsonb(row["data"]),
            cost,
        )
        return view(which, row)
