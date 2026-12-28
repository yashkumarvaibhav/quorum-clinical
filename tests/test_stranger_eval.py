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
