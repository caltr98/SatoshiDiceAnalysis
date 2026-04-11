#!/usr/bin/env python3
"""Shared CLI helpers for full-run strategy analysis."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from SatoshiDice.analysis.full_run_context import SatoshiDiceFullRunAnalyzer
from SatoshiDice.core.dice_dict import dice_chances


def build_arg_parser(description: str, default_export_prefix: str, needs_min_length: bool) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "my_wallet_data.db"),
        help="Path to the SQLite DB. Defaults to SatoshiDiceAnalysis/my_wallet_data.db.",
    )
    parser.add_argument(
        "--filtered-dice",
        default=str(WORKSPACE_ROOT / "filteredDice.txt"),
        help="Path to filteredDice.txt with real txids. Used only for blockchain/hash analysis modes. Defaults to ../filteredDice.txt.",
    )
    parser.add_argument(
        "--secret-keys",
        default=None,
        help="Optional keys.csv path. Required when --outcome-mode hash is used.",
    )
    parser.add_argument(
        "--save-path",
        default=str(PROJECT_ROOT / "Analysis_Results" / "Global_Results"),
        help="Base output directory for global analysis results.",
    )
    parser.add_argument(
        "--outcome-mode",
        choices=["wager_table", "blockchain", "hash"],
        default="wager_table",
        help="Outcome rule to use. Defaults to wager_table.",
    )
    parser.add_argument(
        "--address",
        action="append",
        help="Analyze only this dice address. Repeat to pass multiple addresses. Defaults to all dice addresses.",
    )
    if needs_min_length:
        parser.add_argument(
            "--min-length",
            type=int,
            default=6,
            help="Minimum streak length. Defaults to 6.",
        )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional debug/sample limit on how many ranked wallets to analyze.",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Skip this many ranked wallets before analysis starts.",
    )
    parser.add_argument(
        "--generate-global-plots",
        dest="generate_global_plots",
        action="store_true",
        help="Generate thesis-style global plots. Enabled by default.",
    )
    parser.add_argument(
        "--no-generate-global-plots",
        dest="generate_global_plots",
        action="store_false",
        help="Disable global plot generation and export only the global summary.",
    )
    parser.add_argument(
        "--include-detail-csv",
        action="store_true",
        help="Also export a full per-wallet detail CSV. Off by default.",
    )
    parser.add_argument(
        "--generate-wallet-winrates",
        action="store_true",
        help="Also generate the per-wallet win rate plots. Off by default.",
    )
    parser.add_argument(
        "--export-prefix",
        default=default_export_prefix,
        help="Filename prefix for summary/details exports.",
    )
    parser.set_defaults(generate_global_plots=True)
    return parser


def run_strategy_cli(strategy_factory, description: str, default_export_prefix: str, needs_min_length: bool) -> int:
    args = build_arg_parser(description, default_export_prefix, needs_min_length).parse_args()
    address_list = args.address or list(dice_chances.keys())

    if args.outcome_mode == "hash" and not args.secret_keys:
        raise SystemExit("--secret-keys is required when --outcome-mode hash is used.")

    print("Counting candidate wallets...", flush=True)
    analyzer_kwargs = {
        "db_name": args.db,
        "strategy": strategy_factory(),
        "base_save_path": args.save_path,
        "secret_key_path": args.secret_keys,
    }
    if args.outcome_mode != "wager_table":
        analyzer_kwargs["filtered_dice_path"] = args.filtered_dice

    analyzer = SatoshiDiceFullRunAnalyzer(**analyzer_kwargs)
    try:
        total_wallets = analyzer.count_candidate_wallets(
            address_list=address_list,
            outcome_mode=args.outcome_mode,
            limit=args.limit,
            offset=args.offset,
        )
        print(f"Candidate wallets for the selected dice addresses: {total_wallets}", flush=True)
        analyzer.run_full_analysis(
            limit=args.limit,
            offset=args.offset,
            min_length=getattr(args, "min_length", 0),
            address_list=address_list,
            outcome_mode=args.outcome_mode,
            generate_global_plots=args.generate_global_plots,
            include_detail_csv=args.include_detail_csv,
            generate_wallet_winrates=args.generate_wallet_winrates,
            filename_prefix=args.export_prefix,
            total_wallets=total_wallets,
        )
    finally:
        analyzer.close()

    return 0
