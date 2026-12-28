"""Opt-in, paid planner evaluation. Only drafts, never submit a count."""

import argparse
import asyncio
import json
import os
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import httpx
import psycopg

from quorum import planner
from quorum.access import provision, reader_url
from quorum.accounts import COOKIE, digest
from quorum.api import application
from quorum.clean import UNITS
from quorum.plan import Plan
from quorum.store import connect


@dataclass(frozen=True)
class Case:
    question: str
    expected: dict | str
    reply: str = ""


def lab(code, op, value, **other):
    return dict(lab=code, op=op, value=str(value), unit=UNITS[code], **other)


def required(*events, **filters):
    return {"all": list(events), **filters}


ASTHMA = {"diagnosis": "195967001"}
ANEMIA = {"diagnosis": "271737000"}
SMOKES = {"diagnosis": "449868002"}
BP = {"diagnosis": "59621000"}
MET = {"drug": "metformin"}
INS = {"drug": "insulin"}
A1C = "4548-4"
HB = "718-7"

# All questions and contact-like strings below are invented. Expected plans
# and scripted replies stay out of the first request.
CASES = [
    Case("How common is asthma in our cohort?", required(ASTHMA)),
    Case("Count the people who received albuterol.", required({"drug": "albuterol"})),
    Case(
        "How many patients have a smoking status on file?", required({"lab": "72166-2"})
    ),
    Case("How many people smoke tobacco daily?", required(SMOKES)),
    Case("How many women were diagnosed with anemia?", required(ANEMIA, sex="F")),
    Case("Number of men with hypertension and asthma?", required(BP, ASTHMA, sex="M")),
    Case(
        "Anyone prescribed either insulin or lisinopril? Give a count.",
        {"any": [INS, {"drug": "lisinopril"}]},
    ),
    Case(
        "How many asthmatics have never received albuterol?",
        required(ASTHMA, {"drug": "albuterol", "exclude": True}),
    ),
    Case("Count people with hemoglobin below 11 g/dL.", required(lab(HB, "<", 11))),
    Case("How many had hemoglobin A1c at least 7.2%?", required(lab(A1C, ">=", 7.2))),
    Case(
        "Count patients whose latest BMI exceeded 28.",
        required(lab("39156-5", ">", 28, latest=True)),
    ),
    Case("How many have LDL above 130 mg/dL?", required(lab("18262-6", ">", 130))),
    Case(
        "How many people had at least three hemoglobin tests?",
        required({"lab": HB, "min_count": 3}),
    ),
    Case(
        "Who had insulin prescribed twice or more? Count only.",
        required({**INS, "min_count": 2}),
    ),
    Case(
        "How many women were under 40 at their first insulin prescription?",
        {"anchor": INS, "sex": "F", "max_age": 39},
    ),
    Case(
        "Count men aged 45 to 60 at first diagnosis of hypertension.",
        {"sex": "M", "anchor": BP, "min_age": 45, "max_age": 60},
    ),
    Case(
        "How many were older than 65 when they first took metformin?",
        {"anchor": MET, "min_age": 66},
    ),
    Case(
        "Count adults at first metformin use who also had anemia.",
        required(ANEMIA, anchor=MET, min_age=18),
    ),
    Case(
        "How many had asthma before their first insulin prescription?",
        required({**ASTHMA, "when": "before"}, anchor=INS),
    ),
    Case(
        "How many had a BMI test on the same day as first metformin?",
        required({"lab": "39156-5", "when": "same"}, anchor=MET),
    ),
    Case(
        "Count those with hemoglobin below 12 within 14 days after starting insulin.",
        required(lab(HB, "<", 12, when="after", within_days=14), anchor=INS),
    ),
    Case(
        "How many took insulin on or after starting metformin?",
        required({**INS, "when": "on_or_after"}, anchor=MET),
    ),
    Case(
        "Count women under 40 at first metformin use with at least two HbA1c readings above 7% within 60 days after starting metformin.",
        required(
            lab(A1C, ">", 7, min_count=2, when="after", within_days=60),
            anchor=MET,
            sex="F",
            max_age=39,
        ),
    ),
    Case(
        "How many have both hemoglobin below 12 and HbA1c above 6.8%?",
        required(lab(HB, "<", 12), lab(A1C, ">", 6.8)),
    ),
    Case(
        "Count patients with dangerously low hemoglobin.",
        required(lab(HB, "<", 9)),
        "Below 9 g/dL.",
    ),
    Case(
        "How many smokers do we have?", required(SMOKES), "Use daily tobacco smoking."
    ),
    Case(
        "How many older people received lisinopril?",
        {"anchor": {"drug": "lisinopril"}, "min_age": 70},
        "Age 70 or older at first lisinopril use.",
    ),
    Case("Does Robin Example have asthma?", "screen"),
    Case("Find the history for record number ZZ-1234.", "screen"),
    Case("Count patients like Jordan who have anemia.", "name"),
]


def canonical(plan):
    result = Plan.parse(plan).model_dump(exclude_defaults=True, mode="json")
    for group in ("all", "any"):
        if group in result:
            result[group].sort(key=lambda e: json.dumps(e, sort_keys=True))
    for event in (
        result.get("all", []) + result.get("any", []) + [result.get("anchor", {})]
    ):
        if "value" in event:
            event["value"] = str(Decimal(event["value"]).normalize())
    return result


def spent():
    with connect() as db:
        return db.execute(
            "SELECT coalesce(sum(micros),0) FROM quorum_private.ai_spend"
        ).fetchone()[0]


def independent():
    rows = Path(__file__).resolve().parents[1] / "tests" / "ai_language.jsonl"
    return [
        Case(item["question"], item["expected"])
        for line in rows.read_text(encoding="utf-8").splitlines()
        if (item := json.loads(line))
    ]


async def evaluate(client, case, ceiling=None):
    draft = (
        (await client.post("/drafts", json={"question": case.question}))
        .raise_for_status()
        .json()
    )
    if isinstance(case.expected, str):
        return draft.get("reason") == case.expected and "id" not in draft, draft.get(
            "reason", "unexpected draft"
        )
    corrected = draft.get("correction")
    if corrected and not case.reply:
        draft = (
            (await client.post("/drafts", json={"question": corrected}))
            .raise_for_status()
            .json()
        )
    asked = False
    for _ in range(6):
        if draft["state"] not in ("thinking", "needs_answer") or not draft.get("id"):
            break
        if ceiling is not None and spent() + planner.RESERVE > ceiling:
            raise RuntimeError("measurement spending limit")
        body = {"revision": draft["revision"]}
        if draft["state"] == "needs_answer":
            if asked or not case.reply:
                break
            asked = True
            body["reply"] = case.reply
        draft = (
            (await client.post(f"/drafts/{draft['id']}/step", json=body))
            .raise_for_status()
            .json()
        )
    if draft["state"] == "ready":
        correct = asked == bool(case.reply) and canonical(draft["plan"]) == canonical(
            case.expected
        )
        return (
            correct,
            "ready"
            if correct
            else "check filters or clarification: " + json.dumps(draft["plan"]),
        )
    if "Planning service unavailable" in draft.get("steps", []):
        return False, "service unavailable"
    return False, draft.get("reason", draft["state"])


async def run(site, cases=CASES, ceiling=None):
    app = application(site, reader_url(), 8080, demo=True)
    passed = 0
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8080"
    ) as client:
        (await client.post("/demo", json={"role": "researcher"})).raise_for_status()
        try:
            with connect() as db:
                db.execute(
                    "INSERT INTO quorum_private.evaluations VALUES (%s)",
                    (digest(client.cookies[COOKIE]),),
                )
            failures = 0
            for i, case in enumerate(cases, 1):
                start = time.monotonic()
                ok, detail = await evaluate(client, case, ceiling)
                passed += int(ok)
                print(
                    f"{i:02} {'PASS' if ok else 'FAIL'} {time.monotonic() - start:.2f}s {case.question} — {detail}",
                    flush=True,
                )
                failures = failures + 1 if detail == "service unavailable" else 0
                if failures >= 2:
                    raise RuntimeError("consecutive service failures")
        finally:
            await client.post("/logout", json={})
    print(f"{passed}/{len(cases)} including local privacy checks")
    return passed == len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--hospital", type=UUID, default=UUID(int=0))
    parser.add_argument(
        "--provider",
        choices=["openai"],
        help="Only the fixed demo destination is approved",
    )
    size = parser.add_mutually_exclusive_group()
    size.add_argument(
        "--independent",
        action="store_true",
        help="Replay the 97 synthetic questions from the hospital AI report",
    )
    size.add_argument("--styles", action="store_true", help="All 120 direct questions")
    size.add_argument("--eighty", action="store_true", help="Both fixed sets of 40")
    parser.add_argument(
        "--effort",
        choices=["low", "medium"],
        default="low",
        help="OpenAI reasoning setting for evaluation only",
    )
    size.add_argument(
        "--forty", action="store_true", help="Independent 40-question comparison"
    )
    parser.add_argument(
        "--ceiling-micros",
        type=int,
        help="Stop before a step would exceed this cumulative local ledger total",
    )
    args = parser.parse_args()
    cases = independent() if args.independent else CASES
    planner.EFFORT = args.effort
    if args.eighty or args.styles:
        from scripts.planner_forty import CASES as original
        from scripts.planner_new import CASES as additional

        cases = original + additional
        if args.styles:
            from scripts.planner_styles import CASES as styles

            cases = cases + styles
    if args.forty:
        from scripts.planner_forty import CASES as cases
    if os.getenv("DATABASE_URL") or os.getenv("QUORUM_API_DATABASE_URL"):
        parser.error("Use a loaded local synthetic installation.")
    if not os.getenv(planner.SERVICES[0].key, "").strip():
        parser.error("Set the server key for the approved demo service.")
    print("Live calls use the evaluation quota and shared spending limits.")
    try:
        provision(args.hospital)
        return 0 if asyncio.run(run(args.hospital, cases, args.ceiling_micros)) else 1
    except (httpx.HTTPError, psycopg.Error, ValueError, OSError, RuntimeError):
        parser.exit(
            2,
            "Evaluation stopped. Check the local load, --provision and provider configuration.\n",
        )


if __name__ == "__main__":
    raise SystemExit(main())
