"""One browser request advances at most one model step."""

import time
from uuid import UUID

from fastapi import HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from . import planner
from .access import reader
from .accounts import Body, authenticated, session
from .ai import Dispatch, resolve, settings
from .choices import definitions
from .language import alternative, suggestion, unknown, unknown_spans
from .limits import refusal
from .screening import REPHRASE, normalize, risk
from .store import DRAFT_FORMAT
from .suggestions import suggest


class Start(Body):
    question: str = Field(max_length=500)
    version: int | None = Field(default=None, ge=0, lt=2**63)


class Step(Body):
    revision: int = Field(ge=0, le=6)
    reply: str | None = Field(default=None, max_length=500)
    confirm: bool = Field(default=False, strict=True)


FALLBACK = {"state": "gave_up", "steps": []}


def query(request, statement, *args):
    with reader(*request.app.state.connection) as db:
        return db.execute(statement, (session(request), *args)).fetchone()[0]


def view(which, row):
    if not row:
        return FALLBACK
    data = row["data"]
    if row["state"] == "ready" and data.get("compiled") != DRAFT_FORMAT:
        return {**FALLBACK, "reason": "expired"}
    if "pending_confirmation" in data and data.get("review_version") != DRAFT_FORMAT:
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
            choice_only="pending_wording" in data
            or "Any recorded prescription" in data.get("choices", []),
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
        policy = settings(request)
        route = policy["active"]
        if not route or not route["available"]:
            return {**FALLBACK, "reason": "offline"}
        if body.version is not None and body.version != policy["version"]:
            return {**FALLBACK, "reason": "changed"}
        if app.state.connection[2] == "public":
            reason = query(request, "SELECT quorum_api.allowance(%s)")
            if reason:
                return {**FALLBACK, "reason": reason}
        inside = route["service"] == "inside"
        question = normalize(body.question)
        if not question or "\0" in question:
            return FALLBACK
        problem = None if inside else risk(question)
        if not problem and planner.COMPLEX.search(question):
            return {**FALLBACK, "reason": "unsupported"}
        options = definitions(question)
        # Complete local corrections and disambiguation in the same tap.
        # A search hit can only propose a fresh submission, never a draft.
        unfamiliar = not inside and not problem and unknown(question)
        proposed = alternative(question) if unfamiliar else None
        if proposed and (combined := definitions(proposed[0])):
            options = combined
        if not inside and (
            (not options or not options["choices"])
            and (
                problem
                or (unfamiliar and not proposed)
                or options
                or " together" in question.lower()
                or " right after " in question.lower()
                or " right before " in question.lower()
                or (
                    "prescription" in question.lower()
                    and question.lower()
                    .rstrip("?.!")
                    .endswith(("got one", "had one", "received one"))
                )
                or (
                    "ever had " in question.lower()
                    and question.lower().rstrip("?.!").endswith(" before")
                )
            )
            or (options and (" + " in question or " together" in question.lower()))
        ):
            options = suggest(question) or options
        if options and (not problem or options["choices"]):
            return dict(
                state="needs_answer",
                reason="word",
                question=question,
                steps=[],
                **options,
            )
        if unfamiliar:
            spans = list(unknown_spans(question))
            if proposed:
                corrected, omitted = proposed
                typo = suggestion(question)
                return {
                    "state": "needs_answer",
                    "reason": "word",
                    "unrecognized": spans,
                    "question": question,
                    "prompt": "Review the proposed omission. It may change the meaning."
                    if omitted
                    else (
                        f"Did you mean {typo[0]}?"
                        if typo
                        else "Did you mean this wording?"
                    ),
                    "correction": corrected,
                    "steps": [],
                }
            return {
                "state": "needs_answer",
                "reason": "word",
                "unrecognized": spans,
                "question": question,
                "prompt": "No matching entry for that wording in this data’s reviewed catalog. Check the name or search the filters. Nothing was sent.",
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
        which = query(
            request,
            "SELECT quorum_api.new_draft(%s,%s,%s)",
            question,
            policy["version"],
        )
        if not which and app.state.connection[2] == "public":
            return {
                **FALLBACK,
                "reason": query(request, "SELECT quorum_api.allowance(%s)")
                or "changed",
            }
        return read(which, request) if which else FALLBACK

    @app.get("/drafts/{which}")
    def read(which: UUID, request: Request):
        authenticated(request, "researcher")
        return view(which, query(request, "SELECT quorum_api.draft(%s,%s)", which))

    def prepare(which: UUID, body: Step, request: Request):
        authenticated(request, "researcher")
        policy = settings(request)
        route = policy["active"]
        if not route or not route["available"]:
            return FALLBACK
        inside = route["service"] == "inside"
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
            if not reply or "\0" in reply:
                return FALLBACK
            problem = None if inside else risk(reply, reply=True)
            options = definitions(reply, reply=True)
            if options and (not problem or options["choices"]):
                current = read(which, request)
                if current["state"] == "needs_answer":
                    current.update(options, unrecognized=[])
                return current
            if not inside and not problem and unknown(reply):
                current = read(which, request)
                if current["state"] == "needs_answer":
                    proposed = alternative(reply, True)
                    current.update(
                        prompt=(
                            "Did you mean this shorter reply? Check what was removed."
                            if proposed[1]
                            else "Did you mean this reply?"
                        )
                        if proposed
                        else "Please rephrase your reply using group criteria. Nothing was sent.",
                        choices=[proposed[0]] if proposed else [],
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
        if row["policy_version"] != policy["version"]:
            return FALLBACK
        return row, route, policy["version"], before

    app.state.step_limit = 64 if app.state.connection[2] == "public" else 24
    app.state.steps = 0

    @app.post("/drafts/{which}/step")
    async def step(which: UUID, body: Step, request: Request):
        if body.reply and not body.confirm and hasattr(request.state, "traffic"):
            peer, visitor = request.state.traffic
            block = app.state.limits.admit(peer, "ai", visitor, extra=True)
            if block:
                return refusal(block, time.time())
        # Reject excess work before claiming a revision or reserving spend.
        if app.state.steps >= app.state.step_limit:
            raise HTTPException(
                503,
                "Draft service busy. Try again shortly.",
                headers={"Retry-After": "2"},
            )
        app.state.steps += 1
        try:
            pending = await run_in_threadpool(prepare, which, body, request)
            if isinstance(pending, dict):
                return pending
            row, route, version, before = pending
            seconds = float(row["seconds"]) - (time.monotonic() - before)
            if body.confirm:
                row["data"]["question"] = row["data"]["question"].rsplit("\n", 1)[0]
                state, cost = await run_in_threadpool(planner.confirm, row["data"])
            else:
                state, cost = await planner.advance(
                    row["data"],
                    seconds,
                    service=resolve(route, request),
                    dispatch=Dispatch(
                        request, which, row["revision"], version, route
                    ).send,
                )
            row = await run_in_threadpool(
                query,
                request,
                "SELECT quorum_api.finish_draft(%s,%s,%s,%s,%s,%s)",
                which,
                row["revision"],
                state,
                Jsonb(row["data"]),
                cost,
            )
            return view(which, row)
        finally:
            app.state.steps -= 1
