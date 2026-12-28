"""Authenticated manager views. File contents never cross the database boundary."""

from fastapi import HTTPException, Request
from pydantic import Field

from .access import reader
from .accounts import Body, authenticated, session
from .clean import SOURCES

OUTCOMES = {"aside": "Set aside", "removed": "Removed", "kept": "Kept"}


class Review(Body):
    report: int = Field(gt=0, le=2**63 - 1)
    revision: int = Field(ge=0, lt=2**31 - 1)
    approved: bool


def install_manager(app, demo):
    def query(request, statement, *params):
        authenticated(request, "manager")
        with reader(*app.state.connection) as db:
            value = db.execute(statement, (session(request), *params)).fetchone()[0]
        if value is None:
            raise HTTPException(404, "Report unavailable.")
        return value

    aggregate_only = app.state.connection[2] == "public"

    @app.get("/manager/loads")
    def loads(request: Request):
        return query(request, "SELECT quorum_api.loads(%s)")

    @app.get("/manager/loads/{batch}")
    def report(request: Request, batch: int):
        result = query(request, "SELECT quorum_api.report(%s,%s)", batch)
        rules = result.pop("rules") or []
        result["files"] = []
        for source in SOURCES:
            counts = dict.fromkeys(OUTCOMES.values(), 0)
            groups = []
            for item in rules:
                if item["source"] == source:
                    item["outcome"] = OUTCOMES[item["outcome"]]
                    counts[item["outcome"]] += item["count"]
                    if aggregate_only:
                        item["id"] = None
                    groups.append(item)
            result["files"].append(
                {
                    "file": source + ".csv",
                    "rules": groups,
                    "counts": counts,
                    "total": sum(counts.values()),
                }
            )
        for check in result["checks"]:
            check["outcome"] = OUTCOMES.get(check["outcome"], check["outcome"])
        return result

    if aggregate_only:
        return

    @app.get("/manager/loads/{batch}/rules/{group}")
    def positions(request: Request, batch: int, group: int, start: int = 0):
        return query(
            request, "SELECT quorum_api.positions(%s,%s,%s,%s)", batch, group, start
        )

    if demo:
        return

    @app.post("/manager/review")
    def review(request: Request, body: Review):
        if not query(
            request,
            "SELECT quorum_api.review(%s,%s,%s,%s)",
            body.report,
            body.revision,
            body.approved,
        ):
            raise HTTPException(409, "Review unavailable. Reload the current evidence.")
        return {"status": "updated"}
