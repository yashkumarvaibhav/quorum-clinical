"""Authenticated burst and disclosure timings. Disposable local synthetic home only."""

import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from threading import Barrier, Thread
from time import perf_counter
from uuid import UUID

from psycopg.types.json import Jsonb

from quorum.api import Server
from quorum.plan import BRIEF, Plan
from quorum.store import connect
from scripts.benchmark import cases


def request(port, path, body, cookie=""):
    with closing(HTTPConnection("127.0.0.1", port, timeout=40)) as client:
        client.request(
            "POST",
            path,
            json.dumps(body),
            {"Content-Type": "application/json", "Cookie": cookie},
        )
        response = client.getresponse()
        data = json.loads(response.read())
        if path == "/demo":
            return response.getheader("Set-Cookie").split(";")[0]
        if data.get("status") == "released":
            assert data["verified"] and data["count"] == data["recount"]
        return data.get("status", "error")


def bursts(port):
    cookies = [request(port, "/demo", {"role": "researcher"}) for _ in range(60)]
    with ThreadPoolExecutor(60) as pool:
        for n, plans in [
            (10, [BRIEF]),
            (30, [BRIEF]),
            (60, [BRIEF]),
            (60, list(cases.values())),
            (60, [dict(BRIEF, min_age=n) for n in range(18, 78)]),
        ]:
            gate = Barrier(n)

            def measure(index, gate=gate, plans=plans):
                gate.wait(timeout=10)
                start = perf_counter()
                status = request(
                    port, "/questions", plans[index % len(plans)], cookies[index]
                )
                return status, perf_counter() - start

            results = list(pool.map(measure, range(n)))
            print(
                n,
                len(plans),
                dict(Counter(status for status, _ in results)),
                round(max(s for _, s in results), 3),
                flush=True,
            )


def history(site):
    # Simulate distinct, unrelated prior releases in a rolled-back transaction.
    with connect() as db, db.transaction(force_rollback=True):
        previous = 0
        for target in (300, 1000, 2000, 5000):
            db.execute(
                """
                INSERT INTO quorum_private.releases(hospital,members)
                SELECT %s,array_agg(person ORDER BY person)
                FROM (SELECT j,gen_random_uuid() person
                      FROM generate_series(1,%s) j CROSS JOIN generate_series(1,100)) people
                GROUP BY j
            """,
                (site, target - previous),
            )
            previous = target
            start = perf_counter()
            answer = db.execute(
                "SELECT quorum_private.decide(%s,%s,'load')",
                (site, Jsonb(Plan.parse(BRIEF).payload())),
            ).fetchone()[0]
            print(
                target, answer["status"], round(perf_counter() - start, 3), flush=True
            )
            assert answer["status"] in {"released", "refused"}


if __name__ == "__main__":
    if (
        not os.getenv("QUORUM_HOME")
        or os.getenv("DATABASE_URL")
        or os.getenv("QUORUM_API_DATABASE_URL")
    ):
        raise SystemExit("Use a disposable local synthetic QUORUM_HOME")
    site = UUID(int=0)
    with Server(site, 0, demo=True) as app:
        thread = Thread(target=app.serve_forever)
        thread.start()
        try:
            bursts(app.server_port)
        finally:
            app.shutdown()
            thread.join()
    history(site)
