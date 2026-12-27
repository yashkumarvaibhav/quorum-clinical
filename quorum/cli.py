import argparse
import sys
from pathlib import Path
from uuid import UUID

from .clean import SOURCES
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
    try:
        report, answer = load(args.data, args.hospital, not args.no_shift)
    except Exception as error:  # noqa: BLE001 - never echo input or connection details
        print(
            f"Load failed ({type(error).__name__}). Check input, key and database. No publication confirmed.",
            file=sys.stderr,
        )
        return 1
    print(
        "Synthetic data | Private load report | shifting",
        "off" if args.no_shift else "on",
    )
    for name in SOURCES:
        rows = [r for r in report if r[0] == name]
        print(f"{name}.csv: {sum(r[-1] for r in rows)} rows")
        for outcome in ("kept", "removed", "aside"):
            matching = [r for r in rows if r[1] == outcome]
            print(f"  {outcome}: {sum(r[-1] for r in matching)}")
            for _, _, rule, reason, n in matching:
                print(f"    {rule}: {n} ({reason})")
    print("Row verification and independent file count passed.")
    print("Research answer:", answer if answer >= 10 else "suppressed")
    return 0
