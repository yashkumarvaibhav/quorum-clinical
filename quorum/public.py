"""Public installation entry point. Only the Caddy Unix socket is exposed."""

import argparse
import asyncio
import base64
import fcntl
import hashlib
import ipaddress
import logging
import os
import re
import socket
import time
from pathlib import Path
from threading import Event, Thread

import httpx
import psycopg
import uvicorn
from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

from .access import reader_url, reuse_public_connections
from .ai import cleanup
from .api import application
from .exhibit import QUESTIONS, SITE, backup, prepare
from .health import incident
from .store import fingerprint, secret

SOCKET = Path("/run/quorum/api.sock")
GATE = Path("/run/traffic.lock")
KEY = Path("/run/secrets/openai")


def domain(value):
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if len(value) > 253 or not re.fullmatch(rf"(?:{label}\.)+[a-z]{{2,63}}", value):
        raise ValueError("invalid host")
    return value


def network(address):
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.packed if ip.version == 4 else ip.packed[:8]


class Limits:
    """Bound peer memory and admit a shared school or office network."""

    def __init__(self):
        self.entries = {}
        self.window = 0

    def admit(self, address, login):
        now = int(time.monotonic() // 60)
        if self.window != now:
            self.entries.clear()
            self.window = now
        try:
            peer = network(address)
        except ValueError:
            return False
        if peer not in self.entries and len(self.entries) >= 4096:
            return False
        entry = self.entries.setdefault(peer, [0, 0])
        entry[0] += 1
        entry[1] += int(login)
        return entry[0] <= 1800 and (not login or entry[1] <= 120)


def protect_public(app, host):
    domain(host)
    limits = Limits()
    key = secret()
    page = Path(__file__).with_name("showcase").joinpath("index.html").read_text()

    script = page.split("<script>")[1].split("</script>")[0]
    policy_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()

    @app.api_route("/", methods=["GET", "HEAD"])
    async def home():
        return HTMLResponse(
            page,
            headers={
                "Content-Security-Policy": f"default-src 'none'; script-src 'sha256-{policy_hash}'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
            },
        )

    @app.middleware("http")
    async def edge(request: Request, call_next):
        headers = request.headers
        path = request.scope["path"]
        # Caddy replaces the peer field, removes the check flag and supplies
        # HTTPS. There is no other network listener, even inside the container.
        private = not headers.getlist("x-quorum-peer")
        if private and path == "/health" and request.method == "GET":
            return await call_next(request)
        post = request.method == "POST"
        if (
            private
            or path.startswith(("/docs", "/health", "/openapi"))
            or headers.getlist("host") not in ([host], [host + ":443"])
            or headers.getlist("x-forwarded-proto") != ["https"]
            or len(headers.getlist("x-quorum-peer")) != 1
            or (post or "origin" in headers)
            and headers.getlist("origin") != ["https://" + host]
            or post
            and headers.get("sec-fetch-site", "same-origin") != "same-origin"
            or not post
            and (
                (
                    request.method != "GET"
                    and not (path == "/" and request.method == "HEAD")
                )
                or "transfer-encoding" in headers
                or headers.get("content-length", "0") != "0"
            )
        ):
            return JSONResponse({"detail": "Request refused."}, 403)
        # The Unix hop is cleartext. Keep framework-generated redirects on
        # HTTPS, including a slash correction that preserves a POST body.
        request.scope["scheme"] = "https"
        if (
            path == "/"
            or path.startswith("/assets/")
            or path in {"/app", "/config", "/quorum.svg"}
        ):
            return await call_next(request)
        if not limits.admit(headers["x-quorum-peer"], path == "/demo"):
            return JSONResponse(
                {"detail": "Please wait a minute."}, 429, headers={"Retry-After": "60"}
            )
        if path == "/demo":
            request.state.network = fingerprint(
                key, SITE, b"public-network", network(headers["x-quorum-peer"]).hex()
            )
        # The host holds this lock during the database handover. Only the
        # socket-local self-test is allowed to write to a staged copy.
        if GATE.exists() and "x-quorum-check" not in headers:
            with GATE.open("rb") as gate:  # noqa: ASYNC230 - local lock, nonblocking
                try:
                    fcntl.flock(gate, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    return JSONResponse(
                        {"detail": "Update in progress. Please retry shortly."},
                        503,
                        headers={"Retry-After": "10"},
                    )
                return await call_next(request)
        return await call_next(request)


def probe(host, full):
    with httpx.Client(
        transport=httpx.HTTPTransport(uds=str(SOCKET)),
        base_url="http://" + host,
        timeout=12,
    ) as client:
        client.get("/health").raise_for_status()
        if not full:
            return
        client.headers.update(
            {
                "x-quorum-peer": "127.0.0.1",
                "x-forwarded-proto": "https",
                "origin": "https://" + host,
                "x-quorum-check": "1",
            }
        )
        for path in ("/", "/app", "/config"):
            client.get(path).raise_for_status()
        for role, path in (
            ("admin", "/admin/members"),
            ("manager", "/manager/loads"),
            ("officer", "/decisions"),
            ("researcher", "/ai"),
        ):
            login = client.post("/demo", json={"role": role}).raise_for_status()
            client.headers["cookie"] = "; ".join(
                v.split(";")[0] for v in login.headers.get_list("set-cookie")
            )
            client.get(path).raise_for_status()
        for key, (_, plan) in QUESTIONS.items():
            if plan is None:
                continue
            result = client.post("/questions", json=plan).raise_for_status().json()
            if result["status"] != ("released" if key == "standard" else "refused"):
                raise ValueError("invalid example")
        client.post("/logout", json={}).raise_for_status()


async def serve(host):
    import anyio

    anyio.to_thread.current_default_thread_limiter().total_tokens = 14
    url = reader_url()
    reuse_public_connections(url)
    app = application(SITE, url, 0, True, public_host=host)
    cleanup(app.state.connection)
    done = Event()

    def sweep():
        while not done.wait(60):
            try:
                cleanup(app.state.connection)
            except (psycopg.Error, OSError):
                incident("cleanup")

    thread = Thread(target=sweep, daemon=True)
    thread.start()
    SOCKET.unlink(missing_ok=True)
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(str(SOCKET))
            SOCKET.chmod(0o660)
            sock.listen(128)
            config = uvicorn.Config(
                app,
                proxy_headers=False,
                access_log=False,
                server_header=False,
                log_config=None,
                ws="none",
                lifespan="off",
                limit_concurrency=160,
                timeout_keep_alive=5,
            )
            await uvicorn.Server(config).serve(sockets=[sock])
    finally:
        done.set()
        thread.join(5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["serve", "backup", "check", "probe"])
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        host = domain(os.environ["QUORUM_DOMAIN"])
        if args.action == "backup":
            backup()
        elif args.action != "serve":
            probe(host, args.action == "check")
        else:
            prepare()
            # Never accept a key from a browser, Docker argument or image.
            os.environ["OPENAI_API_KEY"] = KEY.read_text().strip()
            if not os.environ["OPENAI_API_KEY"] or not GATE.is_file():
                raise ValueError("missing server configuration")
            asyncio.run(serve(host))
    except Exception:  # noqa: BLE001 - sanitize even startup and probe failures
        incident("unexpected")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
