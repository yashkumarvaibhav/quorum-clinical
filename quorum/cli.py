import argparse
from pathlib import Path
from uuid import UUID

import psycopg

from .clean import SOURCES
from .diagnostic import InputIssue, heartbeat, progress
from .load import load


def main():
    parser = argparse.ArgumentParser(
        description="Quorum synthetic clinical data loader"
    )
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--hospital", type=UUID, default=UUID(int=0))
    parser.add_argument(
        "--no-shift", action="store_true", help="synthetic verification only"
    )
    args = parser.parse_args()
    progress("Starting Quorum and connecting to PostgreSQL")
    try:
        with heartbeat():
            report, answer = load(args.data, args.hospital, not args.no_shift)
    except InputIssue as exc:
        progress(f"Load failed. {exc}. No publication confirmed.")
        return 1
    except psycopg.Error:
        progress(
            "Load failed. Check PostgreSQL availability, DATABASE_URL, schema permissions and disk space."
        )
        return 1
    except (OSError, ValueError, RuntimeError) as exc:
        if str(exc) in {"wrong identity key", "invalid key", "private key required"}:
            progress(
                "Load failed. Restore the original private 32-byte key and owner-only permissions."
            )
        else:
            progress(
                "Load failed. Check QUORUM_HOME permissions, unchanged CSVs and the cohort or row verification step."
            )
        return 1
    except Exception:  # noqa: BLE001 - do not expose connection or CSV contents
        progress(
            "Load interrupted. Check local server installation and the last reported step."
        )
        return 1
    print(
        "Synthetic data | Private load report | shifting",
        "off" if args.no_shift else "on",
    )
    if answer >= 10 and not report.released:
        print(f"Verified answer: {answer} patients.")
        print(
            "Researchers cannot see this answer. Comparing it with a known group "
            "or an earlier answer could reveal information about a small group."
        )
    else:
        print("Research answer:", answer if answer >= 10 else "suppressed")
        if answer < 10:
            print("We hide counts below ten to protect small groups.")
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
    return 0
