#!/usr/bin/env python3
"""Run Martingale, consecutive-loss d'Alembert, and FlatBet in one wallet-streamed pass."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from SatoshiDice.analysis.full_run_context import (
    GlobalRunAccumulator,
    SatoshiDiceFullRunAnalyzer,
    _make_tqdm,
)
from SatoshiDice.core import PlayerDiceProfile
from SatoshiDice.core.dice_dict import dice_chances
from SatoshiDice.strategies.alembert_consloss_strat import AlembertConsLoss
from SatoshiDice.strategies.flatbet_strat import FlatBet
from SatoshiDice.strategies.martingale_strat import Martingale


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run Martingale, consecutive-loss d'Alembert, and FlatBet over the full wallet population "
            "in one wager_table-backed pass, with a single wallet-level progress bar."
        )
    )
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "my_wallet_data.db"),
        help="Path to the SQLite DB. Defaults to SatoshiDiceAnalysis/my_wallet_data.db.",
    )
    parser.add_argument(
        "--save-path",
        default=str(PROJECT_ROOT / "Analysis_Results" / "Global_Results"),
        help="Base output directory for global analysis results.",
    )
    parser.add_argument(
        "--outcome-mode",
        choices=["wager_table"],
        default="wager_table",
        help="Combined progression runs currently support only wager_table mode.",
    )
    parser.add_argument(
        "--address",
        action="append",
        help="Analyze only this dice address. Repeat to pass multiple addresses. Defaults to all dice addresses.",
    )
    parser.add_argument(
        "--min-length",
        type=int,
        default=None,
        help="Shared streak-length override for all three strategies.",
    )
    parser.add_argument(
        "--martingale-min-length",
        type=int,
        default=6,
        help="Martingale minimum streak length. Defaults to 6 to match the notebook.",
    )
    parser.add_argument(
        "--alembert-min-length",
        type=int,
        default=6,
        help="d'Alembert minimum streak length. Defaults to 6.",
    )
    parser.add_argument(
        "--flatbet-min-length",
        type=int,
        default=6,
        help="FlatBet minimum streak length. Defaults to 6.",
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
        help="Generate thesis-style global plots for all three strategies. Enabled by default.",
    )
    parser.add_argument(
        "--no-generate-global-plots",
        dest="generate_global_plots",
        action="store_false",
        help="Disable global plot generation and export only summaries.",
    )
    parser.add_argument(
        "--include-detail-csv",
        action="store_true",
        help="Also export full per-wallet detail CSVs for all three strategies. Off by default.",
    )
    parser.add_argument(
        "--generate-wallet-winrates",
        action="store_true",
        help="Also generate wallet winrate plots for all three strategies. Off by default.",
    )
    parser.add_argument(
        "--export-prefix",
        default="progression_stats",
        help="Filename prefix for summary/details exports.",
    )
    parser.set_defaults(generate_global_plots=True)
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    address_list = args.address or list(dice_chances.keys())
    strategy_min_lengths = {
        "Martingale": args.martingale_min_length,
        "AlembertConsLoss": args.alembert_min_length,
        "FlatBet": args.flatbet_min_length,
    }
    if args.min_length is not None:
        strategy_min_lengths = {name: args.min_length for name in strategy_min_lengths}

    print("Counting candidate wallets...", flush=True)
    analyzer = SatoshiDiceFullRunAnalyzer(
        db_name=args.db,
        strategy=Martingale(),
        base_save_path=args.save_path,
    )

    strategies = [
        Martingale(),
        AlembertConsLoss(),
        FlatBet(),
    ]
    accumulators = {
        strategy.__class__.__name__: GlobalRunAccumulator(
            strategy.__class__.__name__,
            os.path.join(args.save_path, strategy.__class__.__name__),
            include_detail_csv=args.include_detail_csv,
            generate_wallet_winrates=args.generate_wallet_winrates,
            filename_prefix=args.export_prefix,
        )
        for strategy in strategies
    }

    progress_bar = None
    try:
        total_wallets = analyzer.count_candidate_wallets(
            address_list=address_list,
            outcome_mode=args.outcome_mode,
            limit=args.limit,
            offset=args.offset,
        )
        print(f"Candidate wallets for the selected dice addresses: {total_wallets}", flush=True)

        progress_bar = _make_tqdm(
            total=total_wallets,
            desc="ProgressionSuite",
            unit="wallet",
        )

        for _, wallet_id, preloaded_tx_map in analyzer.iter_wager_wallet_maps(
            address_list=address_list,
            limit=args.limit,
            offset=args.offset,
        ):
            addresses_to_process = address_list or list(preloaded_tx_map.keys())

            for strategy in strategies:
                wallet_profile = PlayerDiceProfile(wallet_id)
                if getattr(strategy, 'uses_mixed_address_sequences', False):
                    strategy.analyze(
                        wallet_profile,
                        analyzer.cur,
                        None,
                        dice_address=None,
                        address_list=addresses_to_process,
                        outcome_mode=args.outcome_mode,
                        min_length=strategy_min_lengths[strategy.__class__.__name__],
                        preloaded_tx_map=preloaded_tx_map,
                    )
                else:
                    for address in addresses_to_process:
                        if address not in preloaded_tx_map:
                            continue
                        strategy.analyze(
                            wallet_profile,
                            analyzer.cur,
                            None,
                            dice_address=address,
                            outcome_mode=args.outcome_mode,
                            min_length=strategy_min_lengths[strategy.__class__.__name__],
                            preloaded_tx_map=preloaded_tx_map,
                        )
                accumulators[strategy.__class__.__name__].update_profile(wallet_profile)

            if progress_bar is not None:
                progress_bar.update(1)
    finally:
        if progress_bar is not None:
            progress_bar.close()
        analyzer.close()

    try:
        for strategy in strategies:
            accumulator = accumulators[strategy.__class__.__name__]
            accumulator.write_summary()
            accumulator.write_wallet_profit_leaderboard()
            accumulator.export_plot_payload()
            if args.generate_global_plots:
                accumulator.create_global_plots()
    finally:
        for accumulator in accumulators.values():
            accumulator.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
