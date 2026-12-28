"""Run the installed reviewer entry point and visit its real loopback website."""

import json
import os
from concurrent.futures import Future
from importlib.metadata import distribution
from unittest.mock import patch

import httpx

from quorum.api import Server
from quorum.plan import BRIEF


def check(address):
    with httpx.Client(base_url=address, timeout=20, trust_env=False) as client:
        html = client.get("/").raise_for_status().text
        assert "data-demo" in html and "data-invented" not in html
        examples = json.loads(
            html.split('id="examples" type="application/json">')[1].split("</script>")[
                0
            ]
        )
        client.get("/health").raise_for_status()
        client.post("/demo", json={"role": "researcher"}).raise_for_status()
        assert client.get("/ai").raise_for_status().json()["needs_local_key"]
        answer = client.post("/questions", json=BRIEF).raise_for_status().json()
        assert (
            answer["count"]
            == answer["recount"]
            == examples["published"][0]["count"]
            == 12
        )
        print("Website, readiness and signed-in count passed.")


def main():
    os.environ.pop("OPENAI_API_KEY", None)
    os.environ["CI"] = "true"
    # Only replace the desktop browser and arrange orderly shutdown. The
    # launcher, CSV load, PostgreSQL, bundled HTML and HTTP server are real.
    result = Future()
    serve = Server.serve_forever

    def visit(address):
        try:
            check(address)
            result.set_result(True)
        except Exception as exc:  # noqa: BLE001 - relay thread failures
            result.set_exception(exc)
        return True

    def run(server):
        result.add_done_callback(lambda _: server.shutdown())
        serve(server)

    entry = distribution("quorum-clinical").entry_points["quorum"].load()
    with patch("webbrowser.open", visit), patch.object(Server, "serve_forever", run):
        assert entry() == 0
    assert result.result(timeout=5)


if __name__ == "__main__":
    main()
