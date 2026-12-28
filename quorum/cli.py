import argparse
import os
import socket
import webbrowser
from contextlib import nullcontext
from pathlib import Path
from threading import Thread
from uuid import UUID

import psycopg

from .clean import SOURCES
from .diagnostic import InputIssue, heartbeat, progress
from .load import load, previous_answer


def main():
    parser = argparse.ArgumentParser(
        description="Quorum synthetic clinical data loader"
    )
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--hospital", type=UUID, default=UUID(int=0))
    parser.add_argument(
        "--no-shift", action="store_true", help="synthetic verification only"
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the local reviewer website after verification",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Local website port (0 picks a free port)",
    )
    args = parser.parse_args()
    if args.open:
        if any(
            os.getenv(name)
            for name in (
                "DATABASE_URL",
                "QUORUM_API_DATABASE_URL",
                "QUORUM_AUTH_DATABASE_URL",
            )
        ):
            progress(
                "The reviewer website requires a local database. Unset DATABASE_URL, QUORUM_API_DATABASE_URL and QUORUM_AUTH_DATABASE_URL or omit --open."
            )
            return 1
        if not 0 <= args.port <= 65535:
            progress(
                "Choose a port between 0 and 65535. Use --port 0 to pick a free port."
            )
            return 1
        try:
            listener = socket.create_server(("127.0.0.1", args.port))
        except OSError:
            progress(
                f"Cannot listen on local port {args.port}. Stop the other server or retry with --port 0."
            )
            return 1
    else:
        listener = None
    with listener or nullcontext():
        if not prepare(args):
            return 1
        if listener:
            return serve(args.hospital, listener)
    return 0


def prepare(args):
    progress("Starting Quorum and connecting to PostgreSQL")
    try:
        with heartbeat():
            if args.open:
                cached = previous_answer(args.data, args.hospital, not args.no_shift)
                if cached is not None:
                    print("The four files match the latest verified load. Reusing it.")
                    show_answer(*cached)
                    return True
            report, answer = load(args.data, args.hospital, not args.no_shift)
    except InputIssue as exc:
        progress(f"Load failed. {exc}. No publication confirmed.")
        return False
    except psycopg.Error:
        progress(
            "Load failed. Check PostgreSQL availability, DATABASE_URL, schema permissions and disk space."
        )
        return False
    except (OSError, ValueError, RuntimeError) as exc:
        if str(exc) in {"wrong identity key", "invalid key", "private key required"}:
            progress(
                "Load failed. Restore the original private 32-byte key and owner-only permissions."
            )
        else:
            progress(
                "Load failed. Check QUORUM_HOME permissions, unchanged CSVs and the cohort or row verification step."
            )
        return False
    except Exception:  # noqa: BLE001 - do not expose connection or CSV contents
        progress(
            "Load interrupted. Check local server installation and the last reported step."
        )
        return False
    print(
        "Synthetic data | Private load report | shifting",
        "off" if args.no_shift else "on",
    )
    if not args.open:
        show_answer(answer, report.released)
    for name in SOURCES:
        rows = [r for r in report if r[0] == name]
        print(f"{name}.csv: {sum(r[-1] for r in rows)} rows")
        for outcome in ("kept", "removed", "aside"):
            matching = [r for r in rows if r[1] == outcome]
            print(f"  {outcome}: {sum(r[-1] for r in matching)}")
            for _, _, rule, reason, n in matching:
                print(f"    {rule}: {n} ({reason})")
    if report.literal_difference:
        print(
            "Literal CSV cohort differs after unit conversion or quality review. See held and converted results."
        )
    print("Row verification and independent file count passed.")
    print(
        f"HbA1c results held: {report.held} across the input"
        + (" (incomplete coverage)" if report.held else "")
    )
    if args.open:
        show_answer(answer, report.released)
    return True


def show_answer(answer, released):
    print(
        "Research question: How many patients with type 2 diabetes were at least 18 "
        "when they first started metformin and had HbA1c above 5.7% on a later day?"
    )
    if answer >= 10 and not released:
        print(f"Verified answer: {answer} patients.")
        print(
            "Researchers cannot see this answer. Comparing it with a known group "
            "or an earlier answer could reveal information about a small group."
        )
    else:
        print("Research answer:", answer if answer >= 10 else "suppressed")
        if answer < 10:
            print("We hide counts below ten to protect small groups.")


def open_browser(address):
    try:
        if webbrowser.open(address):
            return
    except (webbrowser.Error, OSError):
        pass
    progress(f"Open {address} in your browser.")


def serve(site, listener):
    from .api import Server
    from .prompt import reviewer_key

    try:
        with Server(
            site, listener.getsockname()[1], demo=True, listener=listener
        ) as server:
            if not server.app.state.initialized:
                raise RuntimeError
            server.app.state.reviewer_key = reviewer_key()
            address = f"http://127.0.0.1:{server.server_port}/"
            print(f"Quorum is running at {address}  Press Ctrl+C to stop.", flush=True)
            Thread(target=open_browser, args=(address,), daemon=True).start()
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, psycopg.Error, RuntimeError, ValueError):
        progress(
            "Website unavailable. Check the local database and file permissions, then retry --open."
        )
        return 1
    return 0
