"""Run inside a new offline, memory-limited application container only."""

import asyncio
import os
import time
from contextlib import AsyncExitStack
from unittest.mock import patch

import anyio
import httpx

from quorum.access import reader_url, reuse_public_connections
from quorum.api import application
from quorum.exhibit import SITE, prepare
from quorum.limits import CONFIG, network
from quorum.plan import BRIEF
from quorum.store import connect


async def exercise():
    anyio.to_thread.current_default_thread_limiter().total_tokens = 14
    url = reader_url()
    reuse_public_connections(url)
    app = application(SITE, url, 0, True, public_host="tour.test")
    sent = 0
    everyone = asyncio.Event()
    finish = asyncio.Event()

    async def slow(req):
        nonlocal sent
        assert req.url.host == "api.openai.com"
        sent += 1
        if sent == 60:
            everyone.set()
        await finish.wait()
        raise httpx.ReadTimeout("simulated deadline")

    async with AsyncExitStack() as stack:
        clients = [
            await stack.enter_async_context(
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="https://tour.test",
                    headers={
                        "Origin": "https://tour.test",
                        "X-Forwarded-Proto": "https",
                        "X-Quorum-Peer": f"192.0.2.{i + 1}",
                    },
                )
            )
            for i in range(60)
        ]
        real = httpx.AsyncClient
        stack.enter_context(
            patch.object(
                httpx,
                "AsyncClient",
                lambda **kw: real(transport=httpx.MockTransport(slow), **kw),
            )
        )

        async def prepare_one(client):
            (await client.post("/demo", json={"role": "researcher"})).raise_for_status()
            draft = (
                (
                    await client.post(
                        "/drafts", json={"question": "Count patients with hypertension"}
                    )
                )
                .raise_for_status()
                .json()
            )
            return (
                (
                    await client.post(
                        "/drafts/" + draft["id"] + "/step", json={"revision": 0}
                    )
                )
                .raise_for_status()
                .json()
            )

        async def manual(client):
            result = (
                (await client.post("/questions", json=BRIEF)).raise_for_status().json()
            )
            assert result["count"] == result["recount"] == 112

        start = time.monotonic()
        tasks = [asyncio.create_task(prepare_one(c)) for c in clients]
        gate = asyncio.create_task(everyone.wait())
        try:
            await asyncio.wait(
                [gate, *tasks], timeout=11, return_when=asyncio.FIRST_COMPLETED
            )
            if not everyone.is_set():
                raise AssertionError(f"Only {sent}/60 reached the provider within 11s")
            print(
                "All 60 model requests in flight after",
                round(time.monotonic() - start, 3),
                "s",
                flush=True,
            )
            with connect() as db:
                assert db.execute(
                    "SELECT count(*) FROM pg_stat_activity WHERE state='idle in transaction' AND usename LIKE 'quorum_%'"
                ).fetchone() == (0,)
            start = time.monotonic()
            await asyncio.gather(*(manual(c) for c in clients))
            print(
                "60 verified counts during wait",
                round(time.monotonic() - start, 3),
                "s",
                flush=True,
            )
        finally:
            finish.set()
            gate.cancel()
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, BaseException):
                    raise result
        assert len(results) == sent == 60 and all(
            x["state"] == "gave_up" for x in results
        )
        with connect() as db:
            assert db.execute(
                "SELECT sum(micros) FROM quorum_private.ai_spend"
            ).fetchone() == (360000,)
        print("All 60 simulated timeouts accounted for")

        # Twenty independent sessions behind one address, with an unrelated
        # saturated peer and a changing set of other addresses on the same app.
        office = clients[:20]
        for c in office:
            c.headers["X-Quorum-Peer"] = "198.51.100.4"
            c.cookies.clear()

        async def enter(c, name):
            (await c.post("/demo", json={"role": name})).raise_for_status()

        async def simulate(c):
            for name in ("manager", "officer", "admin", "researcher"):
                await enter(c, name)
                (await c.get("/session")).raise_for_status()
            for _ in range(2):
                d = await c.post(
                    "/drafts", json={"question": "Count people with asthma"}
                )
                assert d.raise_for_status().json()["state"] == "thinking"
            for _ in range(10):
                await manual(c)
            assert (
                len((await c.get("/history")).raise_for_status().json()["items"]) == 10
            )

        extra = clients[-1]
        # Seed a blocked peer without driving concurrent traffic at a network host.
        peer = network("198.51.100.8")
        extra.headers["X-Quorum-Peer"] = "198.51.100.8"
        # Fill the hourly allowance. A 10-second burst block can correctly
        # expire mid-test on a busy machine. Never freeze the application clock.
        total = CONFIG["ip"]["requests"]["hour"]
        tag = app.state.limits.tag("ip", "requests", peer)
        now = time.time()
        app.state.limits.db.execute("BEGIN")
        app.state.limits.db.executemany(
            "INSERT INTO hits VALUES(?,?,?)",
            ((tag, i + 1, now - 1800 + i * 1800 / total) for i in range(total)),
        )
        app.state.limits.db.execute("COMMIT")

        async def noisy():
            for i in range(500):
                denied = await extra.get("/")
                assert denied.status_code == 429 and denied.json()["window"] == "hour"
                if i % 5 == 0:
                    (
                        await extra.get(
                            "/config",
                            headers={"X-Quorum-Peer": f"203.0.113.{1 + i // 5}"},
                        )
                    ).raise_for_status()

        before = time.monotonic()
        await asyncio.gather(*(simulate(c) for c in office), noisy())
        print(
            "20 office sessions, 80 entries, 40 draft starts, 200 counts, 500 denials and 100 other peers",
            round(time.monotonic() - before, 3),
            "s",
            flush=True,
        )
        assert (
            await office[0].post("/drafts", json={"question": "Count patients"})
        ).json()["window"] == "hour"
        await manual(office[0])
        print("Office AI limit explained and form still works")


if __name__ == "__main__":
    # The disposable container owns the directory. PostgreSQL stops at exit,
    # before Docker removes the writable layer.
    os.environ["QUORUM_HOME"] = "/tmp/public-load"
    os.environ["OPENAI_API_KEY"] = "simulation"
    prepare()
    asyncio.run(exercise())
