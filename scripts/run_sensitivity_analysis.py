#!/usr/bin/env python3
"""Analysis-based sensitivity analysis on the minimum streak length parameter.

Runs the full progression analysis (Martingale, D'Alembert consecutive-loss,
FlatBet) for each value of k in a configurable range and compiles a summary
table and figure showing how key outcome metrics vary with k.  This directly
addresses the reviewer concern that the choice of k = 6 is unjustified: if
the qualitative conclusions are stable across k ∈ {4, 5, 6, 7, 8, 10}, the
specific choice is a pragmatic one rather than one that drives the findings.

Usage
-----
python run_sensitivity_analysis.py --db path/to/my_wallet_data.db

Optional flags mirror those of run_progression_analyses.py:
  --save-path   base output directory  (default: Analysis_Results/Sensitivity)
  --thresholds  comma-separated k values to test  (default: 4,5,6,7,8,10)
  --limit       cap the number of wallets processed (for quick smoke tests)
  --offset      skip the first N ranked wallets
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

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

STRATEGY_DISPLAY = {
    "Martingale": "Martingale",
    "AlembertConsLoss": "D'Alembert",
    "FlatBet": "Flat Betting",
}

STRATEGY_ORDER = ["FlatBet", "Martingale"]

CSV_FIELDNAMES = [
    "strategy_display",
    "k",
    "strategy_bets",
    "pct_bets",
    "win_rate_pct",
    "net_btc",
    "total_streaks",
    "streak_profit_rate_pct",
]


def _run_one_threshold(
    k: int,
    db_path: Path,
    save_base: Path,
    address_list: list,
    limit: int | None,
    offset: int,
) -> dict:
    """Run the three-strategy analysis for a single minimum streak length k.

    Returns a dict keyed by strategy class name, each value being a flat
    metrics dict suitable for CSV output.
    """
    output_dir = save_base / f"k{k}"
    strategies = [Martingale(), AlembertConsLoss(), FlatBet()]

    accumulators = {
        s.__class__.__name__: GlobalRunAccumulator(
            s.__class__.__name__,
            str(output_dir / s.__class__.__name__),
            include_detail_csv=False,
            generate_wallet_winrates=False,
            filename_prefix="sensitivity",
        )
        for s in strategies
    }

    analyzer = SatoshiDiceFullRunAnalyzer(
        db_name=str(db_path),
        strategy=Martingale(),
        base_save_path=str(output_dir),
    )

    total_general_bets = analyzer.cur.execute(
        "SELECT COUNT(*) FROM wager_events"
    ).fetchone()[0]

    progress_bar = None
    try:
        total_wallets = analyzer.count_candidate_wallets(
            address_list=address_list,
            outcome_mode="wager_table",
            limit=limit,
            offset=offset,
        )
        progress_bar = _make_tqdm(
            total=total_wallets, desc=f"k={k}", unit="wallet"
        )
        for _, wallet_id, preloaded_tx_map in analyzer.iter_wager_wallet_maps(
            address_list=address_list,
            limit=limit,
            offset=offset,
        ):
            for strategy in strategies:
                wallet_profile = PlayerDiceProfile(wallet_id)
                if getattr(strategy, "uses_mixed_address_sequences", False):
                    strategy.analyze(
                        wallet_profile,
                        analyzer.cur,
                        None,
                        dice_address=None,
                        address_list=address_list,
                        outcome_mode="wager_table",
                        min_length=k,
                        preloaded_tx_map=preloaded_tx_map,
                    )
                else:
                    for address in address_list:
                        if address not in preloaded_tx_map:
                            continue
                        strategy.analyze(
                            wallet_profile,
                            analyzer.cur,
                            None,
                            dice_address=address,
                            outcome_mode="wager_table",
                            min_length=k,
                            preloaded_tx_map=preloaded_tx_map,
                        )
                accumulators[strategy.__class__.__name__].update_profile(
                    wallet_profile
                )
            if progress_bar is not None:
                progress_bar.update(1)
    finally:
        if progress_bar is not None:
            progress_bar.close()
        analyzer.close()

    results_k: dict = {}
    for s in strategies:
        sname = s.__class__.__name__
        acc = accumulators[sname]
        acc.write_summary()
        acc.close()

        sb = acc.global_strategy_bets
        ts = acc.global_total_streaks
        results_k[sname] = {
            "strategy": sname,
            "strategy_display": STRATEGY_DISPLAY[sname],
            "k": k,
            "strategy_bets": sb,
            "pct_bets": sb / total_general_bets * 100 if total_general_bets > 0 else 0.0,
            "win_rate_pct": (
                acc.global_total_wins / sb * 100 if sb > 0 else 0.0
            ),
            "net_btc": acc.global_net_btc,
            "total_streaks": ts,
            "streak_profit_rate_pct": (
                acc.global_streaks_profit / ts * 100 if ts > 0 else 0.0
            ),
        }

    return results_k


def _print_robustness_summary(all_results: list) -> None:
    """Print a concise robustness summary for use in the paper.

    For each strategy reports:
      - streak_profit_rate range and max absolute deviation from k=6
      - whether the net BTC sign is preserved at every threshold
      - whether the qualitative strategy ordering is preserved at every k

    These three checks directly answer the reviewer question "why k=6?":
    the specific value is justified because the qualitative conclusions are
    invariant to the choice within the tested range.
    """
    print("\n" + "=" * 60)
    print("ROBUSTNESS SUMMARY  (answers: why k = 6?)")
    print("=" * 60)

    by_strategy = {}
    for r in all_results:
        sname = r["strategy"]
        by_strategy.setdefault(sname, [])
        by_strategy[sname].append(r)

    k6_spr = {}
    for sname in STRATEGY_ORDER:
        rows = by_strategy.get(sname, [])
        r6 = next((r for r in rows if int(r["k"]) == 6), None)
        if r6:
            k6_spr[sname] = float(r6["streak_profit_rate_pct"])

    print("\n  Streak Profit Rate stability across k:")
    print(f"  {'Strategy':<18} {'min%':>7} {'max%':>7} {'k=6%':>7}  "
          f"{'MaxDev from k6':>16}  {'Net BTC sign stable':>20}")
    for sname in STRATEGY_ORDER:
        rows = sorted(by_strategy.get(sname, []), key=lambda r: int(r["k"]))
        sprs = [float(r["streak_profit_rate_pct"]) for r in rows]
        nets = [float(r["net_btc"]) for r in rows]
        ref = k6_spr.get(sname, 0.0)
        max_dev = max(abs(v - ref) for v in sprs) if sprs else 0.0
        net_signs = {("+" if n >= 0 else "-") for n in nets}
        sign_stable = "YES" if len(net_signs) == 1 else "NO (mixed)"
        print(
            f"  {STRATEGY_DISPLAY[sname]:<18} "
            f"{min(sprs):>7.2f} {max(sprs):>7.2f} {ref:>7.2f}  "
            f"{max_dev:>14.2f}pp  {sign_stable:>20}"
        )

    # Qualitative ordering check at every k
    print("\n  Strategy ordering (streak_profit_rate) at each k:")
    ks = sorted({int(r["k"]) for r in all_results})
    ordering_stable = True
    for k in ks:
        row_k = {r["strategy"]: float(r["streak_profit_rate_pct"])
                 for r in all_results if int(r["k"]) == k}
        order = sorted(STRATEGY_ORDER, key=lambda s: row_k.get(s, 0), reverse=True)
        label = " > ".join(STRATEGY_DISPLAY[s] for s in order)
        matches_k6 = (k == 6)
        print(f"    k={k}: {label}")
        if k != 6:
            order_k6 = sorted(STRATEGY_ORDER,
                               key=lambda s: k6_spr.get(s, 0), reverse=True)
            if order != order_k6:
                ordering_stable = False

    print(
        f"\n  Qualitative ordering preserved at all k: "
        f"{'YES' if ordering_stable else 'NO — see above'}"
    )
    print("=" * 60)


def _generate_plot(all_results: list, thresholds: list, save_base: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(9, 7), sharex=True)

    for col, sname in enumerate(STRATEGY_ORDER):
        rows = sorted(
            [r for r in all_results if r["strategy"] == sname],
            key=lambda r: r["k"],
        )
        ks = [r["k"] for r in rows]
        spr = [r["streak_profit_rate_pct"] for r in rows]
        ts = [r["total_streaks"] for r in rows]

        # Row 0: Streak Profit Rate
        ax0 = axes[0][col]
        ax0.plot(ks, spr, marker="o", linewidth=2, color="steelblue")
        ax0.axvline(6, color="firebrick", linestyle="--", linewidth=1.3,
                    label="k = 6 (paper)" if col == 0 else None)
        ax0.set_title(STRATEGY_DISPLAY[sname], fontsize=11)
        ax0.set_ylim(0, 100)
        ax0.yaxis.set_major_formatter(mticker.PercentFormatter())
        ax0.grid(True, alpha=0.35)
        if col == 0:
            ax0.set_ylabel("Streak Profit Rate")
            ax0.legend(fontsize=8)

        # Row 1: Total Streaks (log scale)
        ax1 = axes[1][col]
        ax1.plot(ks, ts, marker="s", linewidth=2, color="darkorange")
        ax1.axvline(6, color="firebrick", linestyle="--", linewidth=1.3)
        ax1.set_xlabel("Min. Streak Length (k)")
        ax1.set_yscale("log")
        ax1.grid(True, alpha=0.35)
        ax1.set_xticks(thresholds)
        if col == 0:
            ax1.set_ylabel("Total Streaks (log scale)")

    fig.suptitle(
        "Sensitivity Analysis: Minimum Streak Length Parameter",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout()
    pdf_path = save_base / "sensitivity_plot.pdf"
    plt.savefig(str(pdf_path), bbox_inches="tight")
    plt.close()
    print(f"Sensitivity plot saved to '{pdf_path}'.")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Analysis-based sensitivity analysis: re-run the progression "
            "analysis (Martingale, D'Alembert, FlatBet) for each value of the "
            "minimum streak length parameter k and compile a summary table and "
            "figure showing metric stability."
        )
    )
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "my_wallet_data.db"),
        help="Path to the SQLite DB. Defaults to SatoshiDiceAnalysis/my_wallet_data.db.",
    )
    parser.add_argument(
        "--save-path",
        default=str(PROJECT_ROOT / "Analysis_Results" / "Sensitivity"),
        help="Base output directory for sensitivity results.",
    )
    parser.add_argument(
        "--thresholds",
        default="4,5,6,7,8,10",
        help="Comma-separated list of min-streak-length values to test (default: 4,5,6,7,8,10).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on wallets processed per threshold (useful for smoke tests).",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Skip the first N ranked wallets before analysis starts.",
    )
    parser.add_argument(
        "--plot-only",
        action="store_true",
        default=False,
        help=(
            "Skip the full analysis rerun. Load the existing sensitivity_table.csv "
            "and regenerate the plot. Use this to rebuild the figure without "
            "re-running the full pipeline."
        ),
    )
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    thresholds = [int(x.strip()) for x in args.thresholds.split(",")]
    save_base = Path(args.save_path)
    save_base.mkdir(parents=True, exist_ok=True)
    address_list = list(dice_chances.keys())

    if args.plot_only:
        csv_path = save_base / "sensitivity_table.csv"
        if not csv_path.exists():
            print(f"ERROR: --plot-only requires '{csv_path}' to exist.", flush=True)
            return 1
        all_results = []
        with open(csv_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                row["strategy"] = {v: k for k, v in STRATEGY_DISPLAY.items()}.get(
                    row["strategy_display"], row["strategy_display"]
                )
                row["k"] = int(row["k"])
                row["strategy_bets"] = int(row["strategy_bets"])
                row["total_streaks"] = int(row["total_streaks"])
                for field in ("pct_bets", "win_rate_pct", "net_btc", "streak_profit_rate_pct"):
                    row[field] = float(row[field])
                all_results.append(row)
        loaded_ks = sorted({r["k"] for r in all_results})
        _print_robustness_summary(all_results)
        _generate_plot(all_results, loaded_ks, save_base)
        return 0

    all_results: list = []
    for k in thresholds:
        print(f"\n{'='*50}", flush=True)
        print(f"Running analysis for min_length = {k}", flush=True)
        print(f"{'='*50}", flush=True)
        results_k = _run_one_threshold(
            k, Path(args.db), save_base, address_list, args.limit, args.offset
        )
        all_results.extend(results_k.values())

    # Verify k=6 totals against Table 2 of the paper
    k6 = {r["strategy"]: r for r in all_results if r["k"] == 6}
    print("\n--- k=6 sanity check (should match Table 2) ---")
    for sname in STRATEGY_ORDER:
        if sname in k6:
            r = k6[sname]
            print(
                f"  {STRATEGY_DISPLAY[sname]:15s}  "
                f"bets={r['strategy_bets']:>9,}  "
                f"streaks={r['total_streaks']:>7,}  "
                f"streak_profit_rate={r['streak_profit_rate_pct']:.2f}%"
            )

    _print_robustness_summary(all_results)

    csv_path = save_base / "sensitivity_table.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(
            sorted(all_results, key=lambda r: (r["strategy"], r["k"]))
        )
    print(f"\nSensitivity table written to '{csv_path}'.")

    _generate_plot(all_results, thresholds, save_base)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
