"""Offline, one fixed everyday question per eligible selector. No rows leave memory."""

import argparse
import asyncio
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from quorum import planner
from quorum.choices import definitions
from quorum.clean import DRUGS
from quorum.evidence import MENTION, NAMES
from quorum.language import alternative, shortlist
from quorum.screening import risk, screen
from tests.draft_examples import intent

PROBES = Path(__file__).resolve().parents[1] / "tests" / "everyday.json"


def eligible(folder):
    found = {}
    for source, kind in [
        ("conditions", "diagnosis"),
        ("observations", "lab"),
        ("medications", "product"),
    ]:
        people = defaultdict(set)
        ingredients = defaultdict(set)
        with (folder / (source + ".csv")).open(encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                code = row["CODE"]
                people[code].add(row["PATIENT"])
                if kind == "product" and code in DRUGS:
                    for drug in DRUGS[code].split("+"):
                        ingredients[drug].add(row["PATIENT"])
        found[kind] = {t for t, ids in people.items() if len(ids) >= 10}
        if kind == "product":
            found["drug"] = {t for t, ids in ingredients.items() if len(ids) >= 10}
    return found


async def reaches(kind, term, phrase):
    verb = "were prescribed" if kind in ("drug", "product") else "had"
    question = f"How many patients {verb} {phrase}?"
    if risk(question):
        return False
    options = definitions(question)
    if options:
        questions = options["choices"]
    elif not screen(question) and (edit := alternative(question)):
        questions = [edit[0]]
    else:
        questions = [question]

    # Simulate only the interpretation. Require exactly one identified
    # selector, the actual outbound body and the full ready-plan validator.
    async def simulate(service, body):
        text = json.loads(body["messages"][1]["content"])["question"]
        names = shortlist(text).splitlines()
        mentions = list(MENTION.finditer(text))
        if (
            len(names) != 1
            or len(mentions) != 1
            or NAMES[mentions[0][0].lower()] != term
        ):
            raise ValueError
        category, name = names[0].split(": ", 1)
        if category != kind:
            raise ValueError
        raw = {"all": [{kind: name, "words": mentions[0][0]}]}
        content = json.dumps({"action": "plan", "topic": None, "intent": intent(raw)})
        return {
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }

    for q in questions:
        data = {"question": q, "steps": []}
        state, _ = await planner.advance(data, 15, dispatch=simulate)
        if state == "ready" and data["plan"] == {"all": [{kind: term}]}:
            return True
    return False


async def measure(folder=None, verbose=False):
    probes = json.loads(PROBES.read_text(encoding="utf-8"))
    denominator = eligible(folder) if folder else probes
    results = Counter()
    for k, terms in denominator.items():
        for t in sorted(terms):
            phrase = probes[k].get(t)
            if phrase and await reaches(k, t, phrase):
                results[k] += 1
            elif verbose:
                print(k, t, phrase or "No reviewed probe")
        print(k, results[k], "/", len(terms))
    print("Total", sum(results.values()), "/", sum(map(len, denominator.values())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    asyncio.run(measure(args.data, args.verbose))
