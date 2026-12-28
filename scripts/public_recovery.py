"""Destroy and recover only a disposable local Docker fixture. No provider calls."""

import argparse
import os
import secrets
import shutil
import ssl
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from quorum.landing import threshold
from quorum.plan import BRIEF


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def client(state, port):
    return httpx.Client(
        base_url=f"https://127.0.0.1:{port}",
        headers={"Origin": "https://tour.test", "Host": "tour.test"},
        event_hooks={
            "request": [lambda r: r.extensions.update(sni_hostname="tour.test")]
        },
        timeout=35,
        verify=ssl.create_default_context(cafile=str(state / "test-ca.crt")),
        trust_env=False,
    )


def compare(app):
    # The probe adds disposable visitors, so compare the stable accounts and
    # decisions rather than requiring identical short-lived session counts.
    return docker(
        "exec",
        app,
        "python",
        "-c",
        """
from quorum.store import connect
with connect() as db:
    db.execute("SET search_path=quorum_private")
    print(db.execute('''SELECT (SELECT count(*) FROM records),
        (SELECT count(*) FROM identities), (SELECT count(*) FROM decisions),
        (SELECT count(*) FROM releases), (SELECT count(*) FROM background),
        (SELECT count(*) FROM accounts WHERE role <> 'researcher')''').fetchone())
""",
    )


def exercise(data):
    instance = "recovery" + secrets.token_hex(4)
    port = 45483
    state = Path(f".quorum/server-test-{instance}").resolve()
    prefix = f"quorum-local-{os.getuid()}-{instance}-"
    release = ["bash", "server/release", "--local"]
    env = dict(
        os.environ,
        QUORUM_TEST_INSTANCE=instance,
        QUORUM_TEST_HTTPS=str(port),
        QUORUM_TEST_HTTP=str(port - 1),
    )
    expected = 66 if data else 112

    def app():
        return prefix + (state / "config/Caddyfile").readlink().name

    def destroy():
        active = app()
        image = docker("inspect", "--format={{.Image}}", active)
        docker("rm", "-f", prefix + "https", active)
        docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--user",
            "0",
            "--entrypoint",
            "find",
            "-v",
            f"{state}:/discard",
            image,
            "/discard",
            "-mindepth",
            "1",
            "-delete",
        )
        state.rmdir()

    assert not state.exists()
    subprocess.run(
        [*release, "install", "tour.test", *(["--data", data] if data else [])],
        env=env,
        check=True,
    )
    with client(state, port) as c:
        c.post("/demo", json={"role": "researcher"}).raise_for_status()
        assert c.post("/questions", json=BRIEF).json()["count"] == expected
        before = compare(app())
        cookies = c.cookies
        with subprocess.Popen(
            [*release, "backup"], env=env, stdout=subprocess.PIPE, text=True
        ) as first:
            time.sleep(0.5)
            second = subprocess.run(
                [*release, "backup"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert second.returncode and "in progress" in second.stdout
            assert (
                c.get("/history").raise_for_status().json()["items"][0]["count"]
                == expected
            )
            path, _ = first.communicate()
            assert first.returncode == 0
        backup = Path(path.strip().splitlines()[-1])
    assert {p.name for p in backup.iterdir()} == {"identity.key", "database.tar.gz"}
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in backup.iterdir())
    with tempfile.TemporaryDirectory(dir=".quorum") as root:
        pair = Path(root) / "pair"
        shutil.move(backup, pair)
        destroy()
        file = pair / "database.tar.gz"
        with file.open("r+b") as stream:
            stream.seek(-1, 2)
            end = stream.read()
            stream.truncate(stream.tell() - 1)
        restore = [*release, "restore", str(pair)]
        assert (
            subprocess.run(restore, env=env, check=False).returncode
            and not state.exists()
        )
        with file.open("ab") as stream:
            stream.write(end)
        subprocess.run(restore, env=env, check=True)
        after = compare(app())
        assert before == after, (before, after)
        with client(state, port) as c:
            c.cookies.update(cookies)
            assert (
                c.get("/history").raise_for_status().json()["items"][0]["count"]
                == expected
            )
            assert (
                c.post("/questions", json=threshold("5.8")).json()["status"]
                == "refused"
            )
            assert c.post("/questions", json=BRIEF).json()["count"] == expected
            c.post("/demo", json={"role": "officer"}).raise_for_status()
            changes = c.get("/changes").raise_for_status().json()
            assert changes["intact"] and [r["action"] for r in changes["items"]][
                :2
            ] == ["restore", "backup"]
        print(f"Recovered {after}, session, {expected} and refusal", flush=True)
    destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data")
    exercise(parser.parse_args().data)
