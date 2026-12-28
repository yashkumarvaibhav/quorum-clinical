"""Live, opt-in one-tap evaluation of synthetic questions through the demo API."""

import argparse
import asyncio
import json
import os
from collections import Counter
from pathlib import Path
from uuid import uuid4

import httpx

from quorum import load, planner
from quorum.access import provision, reader_url
from quorum.accounts import COOKIE, digest
from quorum.api import application
from quorum.evidence import MENTION, NAMES
from quorum.phrases import render
from quorum.store import connect, home
from scripts.planner_eval import canonical, spent
from tests.test_questions import generate


def choose(draft, expected):
    """Simulate a visitor recognizing the requested concepts on a visible button."""
    if draft.get("correction"):
        return draft["correction"]
    wanted = {
        value
        for event in expected.get("all", [])
        + expected.get("any", [])
        + [expected.get("anchor", {})]
        for k, value in event.items()
        if k in {"diagnosis", "product", "drug", "lab"}
    }
    for text in draft.get("choices", []):
        found = {NAMES[m[0].lower()] for m in MENTION.finditer(render(text).text)}
        if found == wanted:
            return text
    return None


async def score(client, case, ceiling):
    async def post(url, body):
        return (await client.post(url, json=body)).raise_for_status().json()

    question = case["question"]
    draft = await post("/drafts", {"question": question})
    tap = None
    for _ in range(4):
        if draft["state"] not in {"thinking", "needs_answer"}:
            break
        body = {"revision": draft.get("revision")}
        if draft["state"] == "needs_answer":
            if tap:
                break
            tap = choose(draft, case["expected"])
            if not tap:
                break
            if "id" not in draft:
                draft = await post("/drafts", {"question": tap})
                continue
            body["reply"] = tap
        if spent() + planner.RESERVE > ceiling:
            raise RuntimeError("budget")
        draft = await post(f"/drafts/{draft['id']}/step", body)
    outcome = "stop"
    if draft["state"] == "ready":
        correct = canonical(draft["plan"]) == canonical(case["expected"])
        outcome = ("tap" if tap else "direct") if correct else "wrong"
    return dict(
        **case,
        outcome=outcome,
        tap=tap,
        **{
            k: draft[k]
            for k in [
                "plan",
                "reason",
                "prompt",
                "steps",
                "missing",
                "choices",
                "summary",
            ]
            if k in draft
        },
    )


async def run(cases, output, ceiling):
    site = uuid4()
    folder = home() / "sample"
    generate(folder, 40)
    load.load(folder, site)
    provision(site)
    app = application(site, reader_url(), 8080, demo=True)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8080"
    ) as client:
        (await client.post("/demo", json={"role": "researcher"})).raise_for_status()
        with connect() as db:
            db.execute(
                "INSERT INTO quorum_private.evaluations VALUES (%s)",
                (digest(client.cookies[COOKIE]),),
            )
        try:
            counts = Counter()
            with output.open("x", encoding="utf-8") as out:
                i = 0
                while i < len(cases):
                    # Shrink the batch near the limit. Additional requests
                    # still require their own full reservation.
                    balance = ceiling - spent()
                    width = min(4, max(1, balance // (2 * planner.RESERVE)))
                    if balance < planner.RESERVE:
                        raise RuntimeError("budget")
                    for record in await asyncio.gather(
                        *(
                            score(client, c, ceiling - (width - 1) * planner.RESERVE)
                            for c in cases[i : i + width]
                        )
                    ):
                        counts[record["outcome"]] += 1
                        print(
                            json.dumps(record, ensure_ascii=False), file=out, flush=True
                        )
                    i += width
                    print(dict(counts), spent(), flush=True)
        finally:
            await client.post("/logout", json={})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--ceiling-micros", type=int, required=True)
    parser.add_argument("cases", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if (
        any(
            os.environ.get(k)
            for k in (
                "DATABASE_URL",
                "QUORUM_API_DATABASE_URL",
                "QUORUM_KEY_FILE",
                "QUORUM_AUTH_DATABASE_URL",
            )
        )
        or not os.getenv("OPENAI_API_KEY")
        or not os.getenv("QUORUM_HOME")
        or Path(os.environ["QUORUM_HOME"]).exists()
    ):
        parser.error("Set the approved demo key and a fresh local QUORUM_HOME")
    rows = [
        json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    for row in rows:
        canonical(row["expected"])
    asyncio.run(run(rows, args.output, args.ceiling_micros))
