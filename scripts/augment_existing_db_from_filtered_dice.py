#!/usr/bin/env python3
"""Augment an existing SatoshiDice DB with local structure from filteredDice.txt."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORE_ROOT = PROJECT_ROOT / "SatoshiDice" / "core"
if str(CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(CORE_ROOT))

from db_api_interface_filtered import HelperInterface
from dice_dict import dice_chances


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Enrich an existing my_wallet_data.db with missing local structure from filteredDice "
            "and rebuild the derived wager_events dataset."
        )
    )
    parser.add_argument(
        "--db",
        default="my_wallet_data.db",
        help="Path to the existing SQLite DB. Defaults to my_wallet_data.db.",
    )
    parser.add_argument(
        "--filtered-dice",
        default="filteredDice.txt",
        help="Path to the filteredDice dataset with real txids. Defaults to filteredDice.txt.",
    )
    parser.add_argument(
        "--secret-key-path",
        default=None,
        help=(
            "Optional path to keys.csv. When provided, wager_events also stores "
            "same-day algo1/algo2 validation fields."
        ),
    )
    parser.add_argument(
        "--wallet-explorer-csv",
        default=None,
        help=(
            "Optional WalletExplorer CSV to import into the DB before local enrichment. "
            "Use this to expand the DB to the full transaction set from the CSV."
        ),
    )
    parser.add_argument(
        "--wallet-explorer-api-topup",
        dest="wallet_explorer_api_topup",
        action="store_true",
        help=(
            "After importing --wallet-explorer-csv, continue with the WalletExplorer "
            "wallet API until the imported history reaches already-known pages."
        ),
    )
    parser.add_argument(
        "--no-wallet-explorer-api-topup",
        dest="wallet_explorer_api_topup",
        action="store_false",
        help="Disable the WalletExplorer wallet API top-up after CSV import.",
    )
    parser.add_argument(
        "--wallet-explorer-wallet-id",
        default=None,
        help=(
            "WalletExplorer wallet id for the API top-up. Defaults to the id inferred "
            "from --wallet-explorer-csv, for example 0050fa30353702a9."
        ),
    )
    parser.add_argument(
        "--wallet-explorer-api-page-size",
        type=int,
        default=100,
        help="Page size for the WalletExplorer wallet API top-up. Defaults to 100.",
    )
    parser.add_argument(
        "--include-all-txs",
        action="store_true",
        help="Reprocess every txid already present in the DB, not just ones missing inputs/outputs.",
    )
    parser.add_argument(
        "--engine",
        choices=["bulk", "legacy"],
        default="bulk",
        help="Augment engine to use. Defaults to bulk.",
    )
    parser.add_argument(
        "--sqlite-profile",
        choices=["balanced", "aggressive", "conservative"],
        default="balanced",
        help="SQLite tuning profile for the augment connection. Defaults to balanced.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="HTTP worker count used only for WalletExplorer API fallback. Defaults to 8.",
    )
    parser.add_argument(
        "--rebuild-player-tables",
        action="store_true",
        help="Recompute player_wallets after enrichment.",
    )
    parser.add_argument(
        "--rebuild-top-tables",
        action="store_true",
        help="Recompute top_player_wallets after enrichment.",
    )
    parser.add_argument(
        "--top-limit",
        type=int,
        default=50,
        help="Limit used when rebuilding top_player_wallets. Defaults to 50.",
    )
    parser.add_argument(
        "--api-fallback",
        dest="api_fallback",
        action="store_true",
        help="Allow WalletExplorer API fallback for txids missing from filteredDice.",
    )
    parser.add_argument(
        "--no-api-fallback",
        dest="api_fallback",
        action="store_false",
        help="Disable WalletExplorer API fallback and skip txids missing from filteredDice.",
    )
    parser.add_argument(
        "--fallback-log",
        default=None,
        help="CSV path for WalletExplorer fallback occurrences. Defaults to <db>.api_fallback_log.csv.",
    )
    parser.add_argument(
        "--skip-wager-events",
        action="store_true",
        help="Skip rebuilding wager_events after local enrichment.",
    )
    parser.set_defaults(api_fallback=True, wallet_explorer_api_topup=True)
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()

    print(f"DB path: {args.db}", flush=True)
    print(f"filteredDice path: {args.filtered_dice}", flush=True)
    if args.secret_key_path:
        print(f"Secret key path: {args.secret_key_path}", flush=True)
    if args.wallet_explorer_csv:
        print(f"WalletExplorer CSV: {args.wallet_explorer_csv}", flush=True)
        print(f"WalletExplorer API top-up: {args.wallet_explorer_api_topup}", flush=True)
    print(f"Augment engine: {args.engine}", flush=True)
    print(f"SQLite profile: {args.sqlite_profile}", flush=True)
    print(f"API fallback workers: {args.workers}", flush=True)
    helper = HelperInterface(
        args.db,
        args.filtered_dice,
        api_fallback=args.api_fallback,
        fallback_log_path=args.fallback_log,
    )
    print(f"API fallback enabled: {args.api_fallback}", flush=True)
    print(f"Fallback CSV log: {helper.fallback_log_path}", flush=True)
    try:
        if args.wallet_explorer_csv:
            helper.load_satoshi_csv_to_db(args.wallet_explorer_csv)
            if args.wallet_explorer_api_topup:
                wallet_id = args.wallet_explorer_wallet_id or helper.infer_wallet_id_from_csv(args.wallet_explorer_csv)
                if not wallet_id:
                    raise ValueError(
                        "Could not infer WalletExplorer wallet id from the CSV. "
                        "Pass --wallet-explorer-wallet-id explicitly."
                    )
                print(f"WalletExplorer wallet id: {wallet_id}", flush=True)
                helper.top_up_wallet_explorer_wallet(
                    wallet_id,
                    page_size=max(1, int(args.wallet_explorer_api_page_size)),
                )
        enriched = helper.augment_db_from_filtered_dice(
            dice_chances,
            include_all_txs=args.include_all_txs,
            rebuild_player_tables=args.rebuild_player_tables,
            rebuild_top_tables=args.rebuild_top_tables,
            top_limit=args.top_limit,
            engine=args.engine,
            sqlite_profile=args.sqlite_profile,
            workers=args.workers,
        )
        wager_events = None
        if not args.skip_wager_events:
            wager_events = helper.build_wager_dataset(secret_key_path=args.secret_key_path)
        augment_summary = helper.last_augment_summary
    finally:
        helper.close()

    print(f"Enriched {enriched} txids from local filteredDice data.")
    if augment_summary:
        print("Augment timing summary:")
        for phase_name, duration in augment_summary.get("phase_times", {}).items():
            print(f"  {phase_name}: {duration:.1f}s")
    if wager_events is not None:
        print(f"Rebuilt {wager_events} wager_events rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
