"""Check live updates, post-switch rollback and restart on the local fixture."""

import os
import subprocess
import time
from pathlib import Path

import httpx

from quorum.plan import BRIEF
from scripts.public_questions import fixture


def current():
    return Path(".quorum/server-test/config/Caddyfile").readlink().name


QUESTION = {"question": "Count patients with asthma"}


def check(client):
    for _ in range(60):
        try:
            r = client.get("/history")
            if r.status_code == 200:
                assert r.json()["items"][0]["count"] == 112
                assert r.headers["x-quorum-release"] == current()
                limit = client.post("/drafts", json=QUESTION)
                assert limit.status_code == 429 and limit.json()["scope"] == "visitor"
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise AssertionError("Existing session did not recover")


def exercise():
    with fixture() as c:
        c.post("/demo", json={"role": "researcher"}).raise_for_status()
        assert c.post("/questions", json=BRIEF).json()["count"] == 112
        for _ in range(30):
            assert (
                c.post("/drafts", json=QUESTION).raise_for_status().json()["state"]
                == "thinking"
            )
        check(c)
        old = current()
        subprocess.run(["bash", "server/release", "--local", "update"], check=True)
        assert old != current()
        check(c)
        print("History preserved after update", flush=True)
        old = current()
        # Make only the post-switch identity check fail. Do not modify the checkout.
        script = (
            Path("server/release")
            .read_text()
            .replace('cd "$(dirname "$0")/.."', "cd .")
            .replace(
                'grep -iq "^x-quorum-release: $slot',
                'grep -iq "^x-quorum-release: wrong',
            )
        )
        assert "x-quorum-release: wrong" in script
        failed = subprocess.run(
            ["bash", "-s", "--", "--local", "update"],
            check=False,
            input=script,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert "HTTPS check failed" in failed.stdout, failed.stdout
        assert failed.returncode != 0 and old == current()
        check(c)
        print("History preserved after failed post-switch probe", flush=True)
        prefix = f"quorum-local-{os.getuid()}-"
        subprocess.run(
            ["docker", "restart", prefix + old, prefix + "https"], check=True
        )
        check(c)
        print("History preserved after restart", flush=True)


if __name__ == "__main__":
    exercise()
