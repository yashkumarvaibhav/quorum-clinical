"""Run the packaged product against a disposable, invented hospital."""

import json
import os
import secrets
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx

from quorum import load, planner
from quorum.accounts import bootstrap
from quorum.limits import refusal
from quorum.plan import BRIEF
from tests.clusters import local_clusters
from tests.draft_examples import plain
from tests.test_accounts import Client, join, run
from tests.test_planner import ASK, READY, response
from tests.test_questions import generate, save


async def fake_service(service, body):
    import json

    question = json.loads(body["messages"][1]["content"])
    q = question["question"]
    if "Any recorded result" in q:
        return response(
            "plan",
            plan={
                "all": [
                    {"diagnosis": "diabetes", "words": "diabetics"},
                    {"lab": "HbA1c", "words": "HbA1c"},
                ]
            },
        )
    if "systolic blood pressure above 155" in q:
        return response(
            "plan",
            plan={
                "sex": "F",
                "sex_words": "women",
                "all": [
                    {
                        "lab": "systolic",
                        "op": ">",
                        "value": 155,
                        "min_count": 2,
                        "words": "systolic blood pressure above 155 twice",
                    }
                ],
            },
        )
    if "BMI between" in q:
        return response(
            "plan",
            plan={
                "all": [
                    {
                        "lab": "BMI",
                        "op": ">=",
                        "value": 20,
                        "upper_op": "<=",
                        "upper_value": 25,
                        "words": q,
                    }
                ]
            },
        )
    if "feet" in q:
        return response(
            "plan",
            plan={
                "all": [
                    {
                        "lab": "height",
                        "words": "taller than 6 feet",
                        "op": ">",
                        "value": 6,
                        "source_unit": "feet",
                    }
                ]
            },
        )
    if "taking metformin" in q:
        return response(
            "plan", plan={"all": [{"drug": "metformin", "words": "taking metformin"}]}
        )
    if q == "Count women with asthma":
        return response(
            "plan",
            plan={
                "sex": "M",
                "sex_words": "women",
                "all": [{"diagnosis": "asthma", "words": "asthma"}],
            },
        )
    if q == "Count people with gout":
        return response("plan", plan={"all": [{"diagnosis": "gout", "words": "gout"}]})
    if "asthma" in q:
        return response(
            "plan",
            plan={
                "all": [
                    {"diagnosis": "asthma", "words": "asthma"},
                    {"diagnosis": "unknown condition", "words": "other conditions"},
                ]
            },
        )
    if "weighed" in q:
        return response(
            "plan",
            plan={
                "all": [
                    {
                        "lab": "weight",
                        "words": "weighed over 80 kg",
                        "op": ">",
                        "value": 80,
                    }
                ]
            },
        )
    if "women" in q:
        if "\n" not in q:
            return response(
                "ask",
                topic="timing",
                choices=["above 123"],
                question="Use a threshold of 123?",
            )
        return response(
            "plan",
            plan={
                "sex": "F",
                "sex_words": "women",
                "all": [
                    {"lab": "HbA1c", "latest": True, "words": ["HbA1c", "Latest only"]}
                ],
            },
        )
    if "adults" in question["question"]:
        return response(
            "plan",
            plan=plain(
                BRIEF,
                [
                    "starting metformin",
                    "type 2 diabetes",
                    "HbA1c above 5.7% after starting metformin",
                ],
                "adults",
            ),
        )
    if "insulin" in question["question"]:
        raise TimeoutError
    if "\n" not in question["question"]:
        return ASK
    return READY


def check(folder):
    for name in (
        "DATABASE_URL",
        "QUORUM_KEY_FILE",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
    ):
        os.environ.pop(name, None)
    for service in planner.SERVICES:
        os.environ.pop(service.key, None)
    os.environ["OPENAI_API_KEY"] = "fake"
    os.environ["QUORUM_INTERNAL_URL"] = "http://127.0.0.1:9950/v1"
    client = httpx.AsyncClient

    async def respond(request):
        result = await fake_service(None, json.loads(request.content))
        return httpx.Response(200, json=result)

    httpx.AsyncClient = lambda **kw: client(
        transport=httpx.MockTransport(respond), **kw
    )
    os.environ["QUORUM_HOME"] = str(folder / "private")
    site = uuid4()
    data = generate(folder, 40)
    data["observations"][1]["VALUE"] = "5.8"
    save(folder, data)
    load.load(folder, site)
    password = secrets.token_urlsafe(24)
    bootstrap(site, "owner@example.test", password)
    with run(site, True) as demo, run(site) as normal:
        admin = Client(normal)
        admin.call("/login", {"email": "owner@example.test", "password": password})
        officer = join(admin, "review@example.test", "officer")
        admin.call("/admin/ai", {"version": 0, "service": "openai"})
        officer.call(
            "/officer/ai",
            {"version": 1, "service": "openai", "draft_hours": 24, "sent_hours": 168},
        )
        throttle = refusal(
            (1735689600, "ip", "requests", "hour"), 1735689590, page=True
        )
        subprocess.run(
            ["node", "tests/product.mjs"],
            cwd="web",
            check=True,
            env={
                **os.environ,
                "LIMIT_FIXTURE": json.dumps(
                    {
                        "status": 429,
                        "body": throttle.body.decode(),
                        "headers": dict(throttle.headers),
                    }
                ),
                "REVIEW_COOKIE": officer.cookie,
                "PRODUCT_URL": f"http://127.0.0.1:{demo}/",
                "NORMAL_URL": f"http://127.0.0.1:{normal}/",
                "EXPECT_RELEASE": "40",
            },
            input=password,
            text=True,
        )


if __name__ == "__main__":
    with TemporaryDirectory() as root, local_clusters(Path(root)):
        check(Path(root))
