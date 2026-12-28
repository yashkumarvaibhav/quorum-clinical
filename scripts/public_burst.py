"""Cold, verified TLS requests to the isolated local fixture. No model calls."""

import asyncio
import ssl
import time
from collections import Counter
from contextlib import AsyncExitStack

import httpx

from scripts.public_questions import questions


async def connect(request):
    request.extensions.update(sni_hostname="tour.test")


async def burst():
    ca = ssl.create_default_context(cafile=".quorum/server-test/test-ca.crt")
    cases = list(questions().values())
    async with AsyncExitStack() as stack:
        clients = [
            await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url="https://127.0.0.1:44483",
                    trust_env=False,
                    verify=ca,
                    headers={"Origin": "https://tour.test", "Host": "tour.test"},
                    event_hooks={"request": [connect]},
                    timeout=35,
                )
            )
            for _ in range(60)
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
                assert all("2,000 invented patients" in r.text for r in responses)
            elif route == "/questions":
                for r in responses:
                    answer = r.json()
                    if answer["status"] == "released":
                        assert answer["count"] == answer["recount"] >= 10
                    else:
                        assert answer == {
                            "status": "refused",
                            "reason": "Privacy rules prevent release.",
                        }
            elif route == "/history":
                assert all(len(r.json()["items"]) == 1 for r in responses)

        await phase("/")
        await phase("/demo", [{"role": "researcher"}])
        await phase("/questions", cases)
        await phase("/history")
        await phase("/logout", [{}])


if __name__ == "__main__":
    asyncio.run(burst())
