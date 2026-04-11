#!/usr/bin/env python3
"""Backfill wager_events same-day validation columns from an existing DB."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORE_ROOT = PROJECT_ROOT / "SatoshiDice" / "core"
if str(CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(CORE_ROOT))

from db_api_interface_filtered import HelperInterface


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fill wager_events algo1/algo2 same-day validation columns using an "
            "existing wager_events table and a keys.csv file."
        )
    )
    parser.add_argument(
        "--db",
        default="my_wallet_data.db",
        help="Path to the existing SQLite DB. Defaults to my_wallet_data.db.",
    )
    parser.add_argument(
        "--secret-key-path",
        required=True,
        help="Path to keys.csv with date and secret_key columns.",
    )
    parser.add_argument(
        "--filtered-dice",
        default="filteredDice.txt",
        help=(
            "Path to filteredDice.txt. It is not reread for wagers here, but the "
            "helper expects the same environment as the rest of the tooling."
        ),
    )
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    helper = HelperInterface(args.db, args.filtered_dice, api_fallback=False)
    try:
        helper.backfill_wager_validation(args.secret_key_path)
    finally:
        helper.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
