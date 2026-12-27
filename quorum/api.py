"""Local synthetic-data API. No clinical rows, SQL or site controls over HTTP."""

import argparse
import json
import sys
from decimal import InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import BoundedSemaphore
from uuid import UUID

import psycopg

from .access import ask, provision, reader, reader_url
from .plan import decode

UNAVAILABLE = {
    "status": "unavailable",
    "reason": "No verified answer. Try again later.",
}


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Request text may contain sensitive data.
        pass

    def send_error(self, code, *args, **kwargs):
        self.reply(code, {"status": "invalid"})

    def reply(self, status, data):
        body = json.dumps(data, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/questions":
            return self.reply(404, {"status": "unknown endpoint"})
        if (
            self.headers.get_content_type() != "application/json"
            or "Transfer-Encoding" in self.headers
            or len(self.headers.get_all("Content-Length", [])) != 1
            or "Origin" in self.headers
        ):
            return self.reply(400, {"status": "invalid request"})
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 8192:
                raise ValueError
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError
            plan = decode(body)
        except (ValueError, RecursionError, InvalidOperation):
            return self.reply(
                422,
                {
                    "status": "invalid plan",
                    "reason": "Check event types, timing, age and canonical lab units. Unmapped labs support occurrence only.",
                },
            )
        if not self.server.slots.acquire(blocking=False):
            return self.reply(503, UNAVAILABLE)
        try:
            result = ask(self.server.url, self.server.site, plan)
        except (psycopg.Error, OSError, ValueError):
            return self.reply(503, UNAVAILABLE)
        finally:
            self.server.slots.release()
        if result["status"] == "unavailable":
            return self.reply(503, UNAVAILABLE)
        return self.reply(200, result)


class Server(ThreadingHTTPServer):
    def __init__(self, site, port):
        self.url = reader_url()
        self.site = site
        self.slots = BoundedSemaphore(8)
        with reader(self.url, self.site):
            pass
        super().__init__(("127.0.0.1", port), Handler)

    def handle_error(self, request, client_address):
        print("Request interrupted.", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hospital", type=UUID, default=UUID(int=0))
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--provision",
        action="store_true",
        help="operator only: create the hospital reader and exit",
    )
    args = parser.parse_args()
    try:
        if args.provision:
            provision(args.hospital)
            print("Hospital reader provisioned.")
        else:
            with Server(args.hospital, args.port) as server:
                print(
                    f"Local synthetic question API on port {server.server_port}",
                    flush=True,
                )
                server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (psycopg.Error, OSError, ValueError, RuntimeError, OverflowError):
        print(
            "API unavailable. Check the load, reader provisioning, connection settings and port.",
            file=sys.stderr,
        )
        return 1
    return 0
