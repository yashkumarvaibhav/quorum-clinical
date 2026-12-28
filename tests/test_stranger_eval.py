"""A simulated tap must correspond to a real visible choice."""

import asyncio

import httpx

from scripts.stranger_eval import choose, score


def test_no_hidden_selection_or_partial_match():
    expected = {"all": [{"diagnosis": "239873007"}, {"diagnosis": "90560007"}]}
    draft = {"choices": ["women with arthritis", "women with knee osteoarthritis"]}
    assert choose(draft, expected) is None
    draft["choices"].append("women with knee osteoarthritis and gout")
    assert choose(draft, expected) == draft["choices"][-1]


def test_stop_before_second_tap():
    seen = []

    def reply(request):
        seen.append(request)
        return httpx.Response(
            200, json={"state": "needs_answer", "choices": ["women with asthma"]}
        )

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(reply), base_url="http://test"
        ) as client:
            return await score(
                client,
                {
                    "question": "asthma",
                    "expected": {"all": [{"diagnosis": "195967001"}]},
                },
                1000,
            )

    assert asyncio.run(exercise())["outcome"] == "stop"
    assert len(seen) == 2


def test_released_question_sets_match_precommitted_hashes():
    import json
    from hashlib import sha256
    from pathlib import Path

    from scripts.planner_eval import canonical

    folder = Path(__file__).with_name("strangers")
    manifest = {
        name: digest
        for digest, name in (
            line.split() for line in (folder / "sha256.txt").read_text().splitlines()
        )
    }
    seen = set()
    for path in sorted(folder.glob("set*.jsonl")):
        text = path.read_text(encoding="utf-8")
        assert sha256(text.encode()).hexdigest() == manifest[path.name]
        assert len(text.splitlines()) == 100
        for line in text.splitlines():
            record = json.loads(line)
            assert record["writer"] in {"openai/gpt-oss-120b", "muse-ember-1.1"}
            assert canonical(record["expected"])
            assert record["question"] not in seen
            seen.add(record["question"])


def test_observed_plans_reproduce_the_reported_outcomes():
    import json
    from pathlib import Path

    from scripts.planner_eval import canonical

    folder = Path(__file__).with_name("strangers")
    expected = {
        (path.stem[3:], i): json.loads(line)["expected"]
        for path in folder.glob("set*.jsonl")
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
    }
    for line in (folder / "observed.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        key = expected.pop((row["round"], row["number"]))
        if "plan" not in row:
            assert row["outcome"] == "stop"
        elif canonical(row["plan"]) != canonical(key):
            assert row["outcome"] == "wrong"
        else:
            assert row["outcome"] == ("tap" if row.get("tap") else "direct")
    assert not expected
