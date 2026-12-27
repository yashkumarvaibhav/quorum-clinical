"""Run the packaged product against a disposable, invented hospital."""

import os
import secrets
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from quorum import load
from quorum.accounts import bootstrap
from tests.test_accounts import run
from tests.test_questions import generate, save


def check(folder):
    for name in (
        "DATABASE_URL",
        "QUORUM_KEY_FILE",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
    ):
        os.environ.pop(name, None)
    os.environ["QUORUM_HOME"] = str(folder / "private")
    site = uuid4()
    data = generate(folder, 40)
    data["observations"][1]["VALUE"] = "5.8"
    save(folder, data)
    load.load(folder, site)
    password = secrets.token_urlsafe(24)
    bootstrap(site, "owner@example.test", password)
    with run(site, True) as demo, run(site) as normal:
        subprocess.run(
            ["node", "tests/product.mjs"],
            cwd="web",
            check=True,
            env={
                **os.environ,
                "PRODUCT_URL": f"http://127.0.0.1:{demo}/",
                "NORMAL_URL": f"http://127.0.0.1:{normal}/",
                "EXPECT_RELEASE": "40",
            },
            input=password,
            text=True,
        )


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        check(Path(root))
