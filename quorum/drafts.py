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
from .language import suggestion, unknown, unknown_spans
from .screening import REPHRASE, normalize, risk


class Start(Body):
    question: str


class Step(Body):
    revision: int = Field(ge=0, le=6)
    reply: str | None = None
    confirm: bool = Field(default=False, strict=True)


FALLBACK = {"state": "gave_up", "steps": []}


def query(request, statement, *args):
    with reader(*request.app.state.connection) as db:
        return db.execute(statement, (session(request), *args)).fetchone()[0]


def view(which, row):
    if not row:
        return FALLBACK
    data = row["data"]
    if row["state"] == "ready" and data.get("compiled") != 2:
        return {**FALLBACK, "reason": "expired"}
    result = {k: row[k] for k in ("revision", "state", "pending")}
    result.update(id=which, steps=data["steps"])
    if data.get("question"):
        result.update(question=data["question"])
    if row["state"] == "needs_answer":
        result.update(
            prompt=data["prompt"],
            choices=data.get("choices", []),
            revise=data.get("revise", False),
            conflicts=data.get("conflicts", []),
        )
    if data.get("confirmed"):
        result["confirmed"] = True
    if row["state"] == "needs_answer" and data.get("pending_confirmation"):
        result["summary"] = data["summary"]
    if row["state"] == "gave_up" and data.get("missing"):
        result["missing"] = data["missing"]
    if row["state"] == "gave_up" and "reason" in data:
        result["reason"] = data["reason"]
    if row["state"] == "ready" or (row["state"] == "gave_up" and "partial" in data):
        key = "plan" if row["state"] == "ready" else "partial"
        result.update(
            {key: data[key]},
            labels=data.get("matches", []),
            hints=data.get("hints", []),
            sources=data.get("sources", {}),
        )
    return result


def install_drafts(app):
    @app.post("/drafts")
    def start(body: Start, request: Request):
        authenticated(request, "researcher")
        question = normalize(body.question)
        problem = risk(question)
        if not problem and planner.COMPLEX.search(question):
            return {**FALLBACK, "reason": "unsupported"}
        if not problem and unknown(question):
            proposed = suggestion(question)
            spans = list(unknown_spans(question))
            if proposed:
                name, corrected = proposed
                return {
                    "state": "needs_answer",
                    "reason": "word",
                    "unrecognized": spans,
                    "question": question,
                    "prompt": f"Did you mean {name}?",
                    "correction": corrected,
                    "steps": [],
                }
            return {
                "state": "needs_answer",
                "reason": "word",
                "unrecognized": spans,
                "question": question,
                "prompt": "Please rephrase the unfamiliar words using group criteria. Nothing was sent.",
                "steps": [],
            }
        if problem == "name":
            return {
                "state": "needs_answer",
                "reason": "name",
                "prompt": REPHRASE,
                "steps": [],
            }
        if problem:
            return {**FALLBACK, "reason": "screen"}
        if planner.configured() is None:
            return {**FALLBACK, "reason": "offline"}
        which = query(request, "SELECT quorum_api.new_draft(%s,%s)", question)
        return read(which, request) if which else FALLBACK

    @app.get("/drafts/{which}")
    def read(which: UUID, request: Request):
        authenticated(request, "researcher")
        return view(which, query(request, "SELECT quorum_api.draft(%s,%s)", which))

    @app.post("/drafts/{which}/step")
    def step(which: UUID, body: Step, request: Request):
        authenticated(request, "researcher")
        reply = None
        if body.confirm:
            current = read(which, request)
            if (
                body.reply is not None
                or current.get("revision") != body.revision
                or not current.get("summary")
            ):
                return current
            # claim_draft accepts only replies while awaiting user action.
            reply = "Confirm these filters"
        elif body.reply is not None:
            reply = normalize(body.reply)
            problem = risk(reply, reply=True)
            if not problem and unknown(reply):
                current = read(which, request)
                if current["state"] == "needs_answer":
                    proposed = suggestion(reply)
                    current.update(
                        prompt=f"Did you mean {proposed[0]}?"
                        if proposed
                        else "Please rephrase your reply using group criteria. Nothing was sent.",
                        choices=[proposed[1]] if proposed else [],
                        unrecognized=list(unknown_spans(reply)),
                    )
                return current
            if problem == "name":
                current = read(which, request)
                if current["state"] == "needs_answer":
                    current.update(prompt=REPHRASE, choices=[])
                return current
            if problem:
                reply = ""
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
        if body.confirm:
            row["data"]["question"] = row["data"]["question"].rsplit("\n", 1)[0]
            state, cost = planner.confirm(row["data"])
        else:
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
