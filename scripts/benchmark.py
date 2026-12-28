"""Operator benchmark. Use an isolated synthetic home. Requests create releases."""

import json
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from statistics import median
from threading import Barrier, Thread
from time import perf_counter
from uuid import UUID

from quorum.api import Server
from quorum.clean import UNITS
from quorum.plan import BRIEF

met = {"drug": "metformin"}
ins = {"drug": "insulin"}
lab = {"lab": "4548-4"}
high = dict(lab, op=">", value="5.7", unit="%")
cases = {
    "brief": BRIEF,
    "first systolic": {
        "anchor": {"drug": "lisinopril"},
        "all": [
            {
                "lab": "8480-6",
                "when": "after",
                "first": True,
                "op": "<",
                "value": "130",
                "unit": "mm[Hg]",
            }
        ],
    },
    "band": {"all": [dict(high, op=">=", value="6", upper_op="<=", upper_value="6.5")]},
    "first HbA1c": {
        "anchor": met,
        "all": [dict(high, first=True, when="after", value="6")],
    },
    "separate days": {"all": [dict(lab, min_count=2, distinct_days=True)]},
    "metformin": {"all": [met]},
    "insulin": {"all": [ins]},
    "exclusion": {"all": [dict(ins, exclude=True)]},
    "either": {"any": [met, ins]},
    "window": {"anchor": met, "all": [dict(high, when="after", within_days=90)]},
    "repeat": {"all": [dict(lab, min_count=2)]},
    "latest": {"all": [dict(high, latest=True)]},
    "latest after": {"anchor": met, "all": [dict(high, when="after", latest=True)]},
    "sex": {"sex": "F"},
    "diagnosis": {"all": [{"diagnosis": "44054006"}]},
    "eight latest": {
        "any": [
            dict(lab=c, op=">", value=1, unit=UNITS[c], latest=True)
            for c in (
                "8480-6",
                "8462-4",
                "29463-7",
                "39156-5",
                "8302-2",
                "4548-4",
                "8867-4",
                "9279-1",
            )
        ]
    },
    "eight first": {
        "any": [
            dict(lab="8480-6", op="<", unit="mm[Hg]", first=True, value=n)
            for n in range(120, 128)
        ]
    },
    "duplicate selectors": {"any": [ins] * 8},
    "combined": {
        "anchor": met,
        "all": [dict(lab, min_count=2, when="after"), dict(ins, exclude=True)],
    },
}


def request(port, name, gate=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=40)
    try:
        if gate:
            gate.wait(timeout=10)
        start = perf_counter()
        conn.request(
            "POST",
            "/questions",
            json.dumps(cases[name]),
            {"Content-Type": "application/json", "Cookie": cookie},
        )
        response = conn.getresponse()
        answer = json.loads(response.read())
        elapsed = perf_counter() - start
        if response.status != 200 or answer["status"] not in ("released", "refused"):
            raise RuntimeError("No verified decision")
        return elapsed
    finally:
        conn.close()


def measure(port):
    samples = {name: [] for name in cases}
    for _ in range(5):
        for name in cases:
            samples[name].append(request(port, name))
    print("Question | median seconds | max seconds", flush=True)
    for name, times in samples.items():
        print(f"{name} | {median(times):.3f} | {max(times):.3f}", flush=True)
    with ThreadPoolExecutor(max_workers=6) as workers:
        for names in (
            ["brief"] * 6,
            ["metformin"] * 6,
            list(cases)[:6],
            list(cases)[6:12],
        ):
            gate = Barrier(6)
            jobs = [workers.submit(request, port, name, gate) for name in names]
            print(
                "Six concurrent",
                [
                    (name, round(job.result(), 3))
                    for name, job in zip(names, jobs, strict=True)
                ],
                flush=True,
            )


if __name__ == "__main__":
    import os

    if (
        not os.getenv("QUORUM_HOME")
        or os.getenv("DATABASE_URL")
        or os.getenv("QUORUM_API_DATABASE_URL")
    ):
        raise SystemExit(
            "Set QUORUM_HOME to an isolated, loaded synthetic database and unset external database URLs."
        )
    with Server(UUID(int=0), 0, demo=True) as app:
        thread = Thread(target=app.serve_forever)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", app.server_port)
            conn.request(
                "POST",
                "/demo",
                json.dumps({"role": "researcher"}),
                {"Content-Type": "application/json"},
            )
            cookie = conn.getresponse().getheader("Set-Cookie").split(";")[0]
            conn.close()
            measure(app.server_port)
        finally:
            app.shutdown()
            thread.join()
