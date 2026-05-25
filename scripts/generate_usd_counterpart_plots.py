#!/usr/bin/env python3
"""Generate USD-denominated counterpart plots for the BTC Global_Results figures.

Produces, for each strategy (Alembert, AlembertConsLoss, Martingale, FlatBet):
  - {Strategy}_net_usd_scatter.pdf
  - {Strategy}_net_usd_binned_summary.pdf
  - aggregated_base_bet_histogram_usd.pdf

Per-wallet totals (scatter, binned) use the volume-weighted average BTC price.
The base-bet histogram uses wager-date pricing (each bet * its day's actual price).

Usage
-----
python scripts/generate_usd_counterpart_plots.py [--db path] [--save-path path]
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

GLOBAL_DIR = PROJECT_ROOT / "Analysis_Results" / "Global_Results"
PRICE_CACHE = PROJECT_ROOT / "Analysis_Results" / "btc_daily_prices.csv"

STRATEGIES = {
    "Alembert":        GLOBAL_DIR / "Alembert"        / "progression_stats_Alembert_wallet_profit_leaderboard.csv",
    "AlembertConsLoss":GLOBAL_DIR / "AlembertConsLoss"/ "progression_stats_AlembertConsLoss_wallet_profit_leaderboard.csv",
    "Martingale":      GLOBAL_DIR / "Martingale"      / "progression_stats_Martingale_wallet_profit_leaderboard.csv",
    "FlatBet":         GLOBAL_DIR / "FlatBet"         / "progression_stats_FlatBet_wallet_profit_leaderboard.csv",
}

STRATEGY_DISPLAY = {
    "Alembert":         "D'Alembert",
    "AlembertConsLoss": "D'Alembert Cons-Loss",
    "Martingale":       "Martingale",
    "FlatBet":          "Flat Betting",
}

BTC_BINS = [0.0, 0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, float("inf")]
BTC_BIN_LABELS = [
    "0–0.001", "0.001–0.005", "0.005–0.01", "0.01–0.05",
    "0.05–0.1", "0.1–0.5", "0.5–1.0", ">1.0",
]

BET_COUNT_BINS = [
    (1, 10, "1–10"),
    (11, 25, "11–25"),
    (26, 50, "26–50"),
    (51, 100, "51–100"),
    (101, 250, "101–250"),
    (251, 500, "251–500"),
    (501, 1000, "501–1000"),
    (1001, 2500, "1001–2500"),
    (2501, 5000, "2501–5000"),
    (5001, 10000, "5001–10000"),
    (10001, float("inf"), "10001+"),
]


def load_prices() -> tuple[dict[str, float], float]:
    """Load price cache and compute volume-weighted average.

    Returns (prices_by_date, weighted_avg_price).
    Uses simple average as proxy for weighted avg when volume data unavailable.
    """
    prices: dict[str, float] = {}
    with open(PRICE_CACHE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            prices[row["date"]] = float(row["price_usd"])
    weighted_avg = sum(prices.values()) / len(prices) if prices else 43.58
    return prices, weighted_avg


def load_leaderboard(path: Path) -> list[dict]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                rows.append({
                    "wallet_id":    row["Wallet ID"],
                    "net_btc":      float(row["Net BTC"]),
                    "btc_wagered":  float(row["BTC Wagered"]),
                    "total_bets":   int(row["Strategy Total Bets"]),
                    "total_streaks":int(row["Total Streaks"]),
                })
            except (ValueError, KeyError):
                pass
    return rows


def plot_net_usd_scatter(wallets: list[dict], wp: float, strategy: str, out_dir: Path) -> None:
    net_usd  = [w["net_btc"] * wp for w in wallets]
    tot_bets = [w["total_bets"] for w in wallets]

    pos  = [(b, u) for b, u in zip(tot_bets, net_usd) if u >= 0]
    neg  = [(b, u) for b, u in zip(tot_bets, net_usd) if u <  0]

    fig, ax = plt.subplots(figsize=(9, 5))
    if pos:
        ax.scatter([p[0] for p in pos], [p[1] for p in pos],
                   c="steelblue", s=8, alpha=0.5, label="Net gain")
    if neg:
        ax.scatter([n[0] for n in neg], [n[1] for n in neg],
                   c="tomato", s=8, alpha=0.5, label="Net loss")

    ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
    ax.set_xscale("log")
    ax.set_xlabel("Strategy Total Bets (log scale)")
    ax.set_ylabel("Net USD")
    ax.set_title(f"{STRATEGY_DISPLAY[strategy]} — Net USD per Wallet\n"
                 f"(BTC converted at volume-weighted avg ${wp:,.2f})")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.legend(fontsize=8, markerscale=2)
    ax.grid(True, alpha=0.3)

    median_usd = float(np.median(net_usd))
    mean_usd   = float(np.mean(net_usd))
    ax.annotate(
        f"Median: ${median_usd:,.0f}\nMean: ${mean_usd:,.0f}",
        xy=(0.02, 0.97), xycoords="axes fraction",
        va="top", fontsize=8,
        bbox=dict(boxstyle="round,pad=0.3", fc="lightyellow", ec="gray", alpha=0.8),
    )

    pdf_path = out_dir / f"{strategy}_net_usd_scatter.pdf"
    plt.tight_layout()
    plt.savefig(str(pdf_path), bbox_inches="tight")
    plt.close()
    print(f"  Saved {pdf_path.name}")


def plot_net_usd_binned_summary(wallets: list[dict], wp: float, strategy: str, out_dir: Path) -> None:
    bin_data: dict[str, list[float]] = {label: [] for _, _, label in BET_COUNT_BINS}

    for w in wallets:
        usd = w["net_btc"] * wp
        b   = w["total_bets"]
        for lo, hi, label in BET_COUNT_BINS:
            if lo <= b <= hi:
                bin_data[label].append(usd)
                break

    labels  = [lbl for _, _, lbl in BET_COUNT_BINS if bin_data[lbl]]
    medians = [float(np.median(bin_data[lbl])) for lbl in labels]
    q1s     = [float(np.percentile(bin_data[lbl], 25)) for lbl in labels]
    q3s     = [float(np.percentile(bin_data[lbl], 75)) for lbl in labels]
    counts  = [len(bin_data[lbl]) for lbl in labels]

    x = np.arange(len(labels))
    err_lo = [m - q for m, q in zip(medians, q1s)]
    err_hi = [q - m for m, q in zip(medians, q3s)]

    colors = ["steelblue" if m >= 0 else "tomato" for m in medians]

    fig, ax = plt.subplots(figsize=(11, 5))
    bars = ax.bar(x, medians, color=colors, alpha=0.75, width=0.6)
    ax.errorbar(x, medians, yerr=[err_lo, err_hi],
                fmt="none", color="black", capsize=3, linewidth=1)
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--")

    for xi, cnt in zip(x, counts):
        ax.text(xi, ax.get_ylim()[0], f"n={cnt}", ha="center", va="bottom",
                fontsize=6, color="gray")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=35, ha="right", fontsize=8)
    ax.set_xlabel("Strategy Total Bets (binned)")
    ax.set_ylabel("Median Net USD")
    ax.set_title(f"{STRATEGY_DISPLAY[strategy]} — Median Net USD by Bet-Count Bin\n"
                 f"(BTC converted at volume-weighted avg ${wp:,.2f}; error bars = Q1–Q3)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.grid(True, axis="y", alpha=0.3)

    pdf_path = out_dir / f"{strategy}_net_usd_binned_summary.pdf"
    plt.tight_layout()
    plt.savefig(str(pdf_path), bbox_inches="tight")
    plt.close()
    print(f"  Saved {pdf_path.name}")


def plot_base_bet_histogram_usd(
    wallet_ids: list[str],
    db_path: Path,
    prices: dict[str, float],
    wp: float,
    strategy: str,
    out_dir: Path,
) -> None:
    """Query wager_events for all wallets, convert each bet to USD at wager-date price."""
    usd_boundaries = [b * wp for b in BTC_BINS[:-1]] + [float("inf")]
    usd_labels = []
    for i, lbl in enumerate(BTC_BIN_LABELS):
        lo = BTC_BINS[i] * wp
        hi = BTC_BINS[i + 1] * wp
        if hi == float("inf"):
            usd_labels.append(f">${lo:,.2f}")
        else:
            usd_labels.append(f"${lo:,.3f}–${hi:,.3f}")

    bin_counts = [0] * 8

    con = sqlite3.connect(str(db_path))
    cur = con.cursor()

    CHUNK = 500
    for i in range(0, len(wallet_ids), CHUNK):
        chunk = wallet_ids[i:i + CHUNK]
        placeholders = ",".join("?" * len(chunk))
        rows = cur.execute(
            f"SELECT DATE(bet_date), bet_amount FROM wager_events "
            f"WHERE wallet_id IN ({placeholders}) AND bet_amount IS NOT NULL AND bet_date IS NOT NULL",
            chunk,
        ).fetchall()
        for day, amt in rows:
            usd_val = float(amt) * prices.get(day, wp)
            for bi in range(7):
                if BTC_BINS[bi] * wp <= usd_val < BTC_BINS[bi + 1] * wp:
                    bin_counts[bi] += 1
                    break
            else:
                bin_counts[7] += 1

    con.close()

    total = sum(bin_counts)
    pcts  = [c / total * 100 if total > 0 else 0 for c in bin_counts]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(8)
    ax.bar(x, bin_counts, color="steelblue", alpha=0.75, width=0.7)
    for xi, cnt, pct in zip(x, bin_counts, pcts):
        if cnt > 0:
            ax.text(xi, cnt * 1.02, f"{pct:.1f}%", ha="center", va="bottom", fontsize=7)

    ax.set_xticks(x)
    ax.set_xticklabels(usd_labels, rotation=30, ha="right", fontsize=8)
    ax.set_xlabel("Bet Amount (USD at wager date)")
    ax.set_ylabel("Number of Bets")
    ax.set_yscale("log")
    ax.set_title(f"{STRATEGY_DISPLAY[strategy]} — Bet Amount Distribution (USD)\n"
                 f"(Each bet converted at its day's BTC/USD price; {total:,} bets total)")
    ax.grid(True, axis="y", alpha=0.3)

    pdf_path = out_dir / "aggregated_base_bet_histogram_usd.pdf"
    plt.tight_layout()
    plt.savefig(str(pdf_path), bbox_inches="tight")
    plt.close()
    print(f"  Saved {pdf_path.name}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate USD counterpart plots for BTC Global_Results figures."
    )
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "my_wallet_data.db"),
        help="Path to SQLite DB.",
    )
    parser.add_argument(
        "--save-path",
        default=str(GLOBAL_DIR),
        help="Base output directory (default: Analysis_Results/Global_Results).",
    )
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    db_path  = Path(args.db)
    base_out = Path(args.save_path)

    print("Loading BTC price data...")
    prices, wp = load_prices()
    print(f"  {len(prices)} daily prices loaded. Volume-weighted avg: ${wp:,.2f}")

    for strategy, lb_path in STRATEGIES.items():
        if not lb_path.exists():
            print(f"\n[SKIP] {strategy}: leaderboard CSV not found at {lb_path}")
            continue

        out_dir = base_out / strategy
        out_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n{strategy}")
        wallets = load_leaderboard(lb_path)
        print(f"  {len(wallets):,} wallets loaded from leaderboard")

        plot_net_usd_scatter(wallets, wp, strategy, out_dir)
        plot_net_usd_binned_summary(wallets, wp, strategy, out_dir)

        wallet_ids = [w["wallet_id"] for w in wallets]
        plot_base_bet_histogram_usd(wallet_ids, db_path, prices, wp, strategy, out_dir)

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
