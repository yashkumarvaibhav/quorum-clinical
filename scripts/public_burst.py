"""Cold, verified TLS requests to the isolated local fixture. No model calls."""

import argparse
import asyncio
import json
import ssl
import time
from collections import Counter
from contextlib import AsyncExitStack

import httpx

from quorum.plan import BRIEF
from scripts.public_questions import check_refusal, questions


async def connect(request):
    request.extensions.update(sni_hostname="tour.test")


async def burst(*, loaded=False, local_peers=False):
    # In Caddy's local test network namespace we can use distinct loopback
    # source addresses. The proxy still overwrites every incoming peer header.
    ca = ssl.create_default_context(cafile=".quorum/server-test/test-ca.crt")
    cases = list(questions().values())
    async with AsyncExitStack() as stack:
        clients = [
            await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url="https://127.0.0.1"
                    if local_peers
                    else "https://127.0.0.1:44483",
                    transport=httpx.AsyncHTTPTransport(
                        verify=ca,
                        local_address=f"127.0.0.{i + 2}" if local_peers else None,
                    ),
                    trust_env=False,
                    headers={"Origin": "https://tour.test", "Host": "tour.test"},
                    event_hooks={"request": [connect]},
                    timeout=35,
                )
            )
            for i in range(60)
        ]

        async def phase(route, payload=None):
            start = time.monotonic()
            responses = await asyncio.gather(
                *(
                    c.post(route, json=payload[i % len(payload)])
                    if payload
                    else c.get(route)
                    for i, c in enumerate(clients)
                )
            )
            duration = time.monotonic() - start
            print(
                route,
                round(duration, 3),
                Counter(r.status_code for r in responses),
                flush=True,
            )
            assert all(r.status_code == 200 for r in responses)
            if route == "/":
                assert duration + 0.6 < 2
                assert all(
                    ("data-demo data-invented" in r.text) != loaded for r in responses
                )
                return json.loads(
                    responses[0]
                    .text.split('id="examples" type="application/json">')[1]
                    .split("</script>")[0]
                )
            elif route == "/questions":
                if loaded:
                    assert duration <= 3
                for r in responses:
                    answer = r.json()
                    if payload == [BRIEF]:
                        assert answer.get("count") == snapshot["slider"]["57"].get(
                            "count"
                        )
                    if answer["status"] == "released":
                        assert answer["count"] == answer["recount"] >= 10
                    else:
                        check_refusal(answer)
            elif route == "/history":
                assert all(len(r.json()["items"]) == 1 for r in responses)

        snapshot = await phase("/")
        await phase("/demo", [{"role": "researcher"}])
        await phase("/questions", cases)
        await phase("/history")
        if loaded:
            await phase("/questions", [BRIEF])
        await phase("/logout", [{}])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--loaded", action="store_true")
    parser.add_argument("--local-peers", action="store_true")
    asyncio.run(burst(**vars(parser.parse_args())))
