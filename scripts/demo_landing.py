"""Precompute safe examples from a fresh invented hospital for the landing page."""

import json
import os
import secrets
from pathlib import Path

from quorum.access import ask, reader, reader_url
from quorum.exhibit import SITE, prepare, threshold
from quorum.plan import Plan


def examples(url):
    ticket = secrets.token_bytes(32)
    with reader(url, SITE, "public") as db:
        db.execute(
            "SELECT quorum_api.visit('researcher',%s,%s,%s)", (ticket, ticket, ticket)
        )

    def evaluate(plan):
        result = ask(url, SITE, Plan.parse(plan), ticket, "public")
        if result["status"] == "refused":
            return {"kind": "withheld"}
        assert result["verified"] and result["count"] == result["recount"] >= 10
        return {
            "kind": "released",
            "count": result["count"],
            "recount": result["recount"],
        }

    slider = {str(i): evaluate(threshold(str(i / 10))) for i in range(50, 91)}
    return {
        "published": [
            slider["57"],
            evaluate({"anchor": {"drug": "insulin"}, "min_age": 18}),
            evaluate(dict(threshold("9"), all=[threshold("9")["all"][1]])),
            evaluate({"all": [{"diagnosis": "44054006"}]}),
        ],
        "slider": slider,
        "changed": {"kind": "mismatch"},
    }


if __name__ == "__main__":
    if not os.environ.get("QUORUM_HOME") or Path(os.environ["QUORUM_HOME"]).exists():
        raise SystemExit("Choose a new private QUORUM_HOME for this check.")
    prepare()
    print(json.dumps(examples(reader_url()), indent=2, sort_keys=True))
