"""Generate BTC+USD augmented plots for the SatoshiDice paper.

For each strategy (FlatBet, Martingale, AlembertConsLoss), produce three new
figures that show the BTC view and the wager-date USD view in the SAME
figure via twin axes:

  - {Strategy}_aggregated_base_bet_histogram_augmented.pdf
      Bars: count of bets per BTC bin (left y).
      Line: mean wager-date USD value of bets in that BTC bin (right y).
      Source: every bet of every leaderboard wallet, priced at its bet date.

  - {Strategy}_net_btc_binned_summary_augmented.pdf
      Bars: median per-wallet net BTC per "strategy total bets" bin (left y).
      Line: median per-wallet net USD per same bin (right y).
      Source: per-wallet net_btc / net_usd from compute_for_wallet().

  - {Strategy}_net_btc_scatter_augmented.pdf
      Scatter (left y): per-wallet net BTC vs strategy total bets (log x).
      Scatter (right y): per-wallet net USD on the right y-axis.

USD = bet_amount * BTC/USD closing price on the bet's own date (CryptoCompare).
Per-wallet aggregation reuses the same Strategy.analyze() entry point as the
published BTC analysis.

A per-wallet cache CSV is written so re-runs (with --use-cache) skip the
full strategy sweep and just reload the cached numbers.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.per_wallet_usd_topgainers import load_prices, price_for, compute_for_wallet
from SatoshiDice.strategies import FlatBet, Martingale, AlembertConsLoss


DB_PATH = PROJECT_ROOT / "my_wallet_data.db"
GLOBAL_DIR = PROJECT_ROOT / "Analysis_Results" / "Global_Results"

LEADERBOARDS = {
    "FlatBet":          GLOBAL_DIR / "FlatBet"          / "progression_stats_FlatBet_wallet_profit_leaderboard.csv",
    "Martingale":       GLOBAL_DIR / "Martingale"       / "progression_stats_Martingale_wallet_profit_leaderboard.csv",
    "AlembertConsLoss": GLOBAL_DIR / "AlembertConsLoss" / "progression_stats_AlembertConsLoss_wallet_profit_leaderboard.csv",
}

STRATEGY_FACTORY = {
    "FlatBet":          FlatBet,
    "Martingale":       Martingale,
    "AlembertConsLoss": AlembertConsLoss,
}

STRATEGY_DISPLAY = {
    "FlatBet":          "Flat Betting",
    "Martingale":       "Martingale",
    "AlembertConsLoss": "D'Alembert",
}

BTC_BIN_EDGES  = [0.0, 0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, float("inf")]
BTC_BIN_LABELS = ["0–0.001", "0.001–0.005", "0.005–0.01", "0.01–0.05",
                  "0.05–0.1", "0.1–0.5", "0.5–1.0", ">1.0"]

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
    (10001, 10**9, "10001+"),
]


# --------------------------------------------------------------------------- #
# Per-wallet (cached) BTC + USD
# --------------------------------------------------------------------------- #

def load_leaderboard(path: Path) -> list[dict]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                rows.append({
                    "wallet_id":   r["Wallet ID"],
                    "net_btc":     float(r["Net BTC"]),
                    "total_bets":  int(r["Strategy Total Bets"]),
                })
            except (ValueError, KeyError):
                pass
    return rows


def per_wallet_usd_cache_path(strategy: str) -> Path:
    return GLOBAL_DIR / strategy / f"{strategy}_wallets_btc_usd.csv"


def compute_or_load_per_wallet(con, strategy: str, prices: dict[str, float],
                                use_cache: bool) -> list[dict]:
    """Return list of {wallet_id, total_bets, net_btc, net_usd} for a strategy."""
    cache = per_wallet_usd_cache_path(strategy)
    if use_cache and cache.exists():
        out = []
        with open(cache, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out.append({
                    "wallet_id":  r["wallet_id"],
                    "total_bets": int(r["total_bets"]),
                    "net_btc":    float(r["net_btc"]),
                    "net_usd":    float(r["net_usd"]),
                })
        print(f"  [{strategy}] loaded {len(out):,} wallets from cache: {cache.name}")
        return out

    lb_rows = load_leaderboard(LEADERBOARDS[strategy])
    print(f"  [{strategy}] computing wager-date USD for {len(lb_rows):,} wallets...")
    strat = STRATEGY_FACTORY[strategy]()

    out: list[dict] = []
    t0 = time.time()
    for i, lb in enumerate(lb_rows, 1):
        res = compute_for_wallet(con, lb["wallet_id"], strat, prices)
        out.append({
            "wallet_id":  lb["wallet_id"],
            "total_bets": res["bets"],
            "net_btc":    res["net_btc"],
            "net_usd":    res["net_usd"],
        })
        if i % 1000 == 0:
            elapsed = time.time() - t0
            eta = elapsed * (len(lb_rows) - i) / i
            print(f"    [{strategy}] {i:,}/{len(lb_rows):,}  "
                  f"elapsed {elapsed:.0f}s  eta {eta:.0f}s", flush=True)

    cache.parent.mkdir(parents=True, exist_ok=True)
    with open(cache, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["wallet_id", "total_bets", "net_btc", "net_usd"])
        w.writeheader()
        for r in out:
            w.writerow(r)
    print(f"  [{strategy}] cached to {cache.name}")
    return out


# --------------------------------------------------------------------------- #
# Per-bet bin aggregation (for the base-bet histogram)
# --------------------------------------------------------------------------- #

def aggregate_bets_into_btc_bins(con, wallet_ids: list[str],
                                  prices: dict[str, float]) -> tuple[list[int], list[float]]:
    """Return (counts_per_btc_bin, mean_usd_per_btc_bin)."""
    counts   = [0] * 8
    usd_sums = [0.0] * 8

    CHUNK = 500
    for i in range(0, len(wallet_ids), CHUNK):
        chunk = wallet_ids[i:i+CHUNK]
        placeholders = ",".join("?" * len(chunk))
        rows = con.execute(
            f"SELECT DATE(bet_date), bet_amount FROM wager_events "
            f"WHERE wallet_id IN ({placeholders}) "
            f"AND bet_amount IS NOT NULL AND bet_date IS NOT NULL",
            chunk,
        ).fetchall()
        for day, amount in rows:
            price = price_for(prices, day)
            usd_val = float(amount) * price
            for bi in range(7):
                if BTC_BIN_EDGES[bi] <= float(amount) < BTC_BIN_EDGES[bi+1]:
                    counts[bi]   += 1
                    usd_sums[bi] += usd_val
                    break
            else:
                counts[7]   += 1
                usd_sums[7] += usd_val

    mean_usd = [s / c if c > 0 else 0.0 for s, c in zip(usd_sums, counts)]
    return counts, mean_usd


# --------------------------------------------------------------------------- #
# Plot 1: base-bet histogram augmented
# --------------------------------------------------------------------------- #

def plot_base_bet_histogram_augmented(counts: list[int], mean_usd: list[float],
                                       strategy: str, out_dir: Path) -> None:
    x = np.arange(8)

    fig, ax_btc = plt.subplots(figsize=(10, 5))
    bars = ax_btc.bar(x, counts, color="steelblue", alpha=0.75, width=0.65,
                       label="Bet count (BTC bin)")
    total = sum(counts)
    for xi, cnt in zip(x, counts):
        if cnt > 0 and total > 0:
            ax_btc.text(xi, cnt * 1.02, f"{cnt/total*100:.1f}%",
                         ha="center", va="bottom", fontsize=7, color="#1a2332")

    ax_btc.set_xticks(x)
    ax_btc.set_xticklabels(BTC_BIN_LABELS, rotation=30, ha="right", fontsize=8)
    ax_btc.set_xlabel("Bet amount (BTC)")
    ax_btc.set_ylabel("Number of bets", color="steelblue")
    ax_btc.tick_params(axis="y", labelcolor="steelblue")
    ax_btc.set_yscale("log")
    ax_btc.grid(True, axis="y", alpha=0.3)

    ax_usd = ax_btc.twinx()
    ax_usd.plot(x, mean_usd, color="darkorange", marker="o",
                 linewidth=1.8, markersize=6, label="Mean USD value of bets in bin")
    ax_usd.set_ylabel("Mean wager-date USD value of bets in BTC bin", color="darkorange")
    ax_usd.tick_params(axis="y", labelcolor="darkorange")
    ax_usd.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))

    lines_btc, labels_btc = ax_btc.get_legend_handles_labels()
    lines_usd, labels_usd = ax_usd.get_legend_handles_labels()
    ax_btc.legend(lines_btc + lines_usd, labels_btc + labels_usd,
                   loc="upper right", fontsize=8)

    ax_btc.set_title(f"{STRATEGY_DISPLAY[strategy]} — Bet Amount Distribution (BTC bins) "
                      f"with Mean Wager-Date USD Overlay\n"
                      f"({total:,} bets; each bet priced at its day's BTC/USD close, CryptoCompare)")

    out = out_dir / f"{strategy}_aggregated_base_bet_histogram_augmented.pdf"
    plt.tight_layout()
    plt.savefig(str(out), bbox_inches="tight")
    plt.close()
    print(f"  Saved {out.name}")


# --------------------------------------------------------------------------- #
# Plot 2: net BTC binned summary augmented
# --------------------------------------------------------------------------- #

def plot_net_btc_binned_summary_augmented(wallets: list[dict], strategy: str,
                                            out_dir: Path) -> None:
    bin_btc: dict[str, list[float]] = {lbl: [] for _, _, lbl in BET_COUNT_BINS}
    bin_usd: dict[str, list[float]] = {lbl: [] for _, _, lbl in BET_COUNT_BINS}

    for w in wallets:
        n = w["total_bets"]
        for lo, hi, lbl in BET_COUNT_BINS:
            if lo <= n <= hi:
                bin_btc[lbl].append(w["net_btc"])
                bin_usd[lbl].append(w["net_usd"])
                break

    labels  = [lbl for _, _, lbl in BET_COUNT_BINS if bin_btc[lbl]]
    med_btc = [float(np.median(bin_btc[lbl])) for lbl in labels]
    med_usd = [float(np.median(bin_usd[lbl])) for lbl in labels]
    counts  = [len(bin_btc[lbl]) for lbl in labels]

    x = np.arange(len(labels))
    colors = ["steelblue" if m >= 0 else "tomato" for m in med_btc]

    fig, ax_btc = plt.subplots(figsize=(11, 5))
    ax_btc.bar(x, med_btc, color=colors, alpha=0.75, width=0.6,
                label="Median net BTC (bars)")
    ax_btc.axhline(0, color="black", linewidth=0.8, linestyle="--")
    for xi, cnt in zip(x, counts):
        ax_btc.text(xi, ax_btc.get_ylim()[0], f"n={cnt}",
                     ha="center", va="bottom", fontsize=6, color="gray")
    ax_btc.set_xticks(x)
    ax_btc.set_xticklabels(labels, rotation=35, ha="right", fontsize=8)
    ax_btc.set_xlabel("Strategy total bets (binned)")
    ax_btc.set_ylabel("Median net BTC", color="#1a2332")
    ax_btc.grid(True, axis="y", alpha=0.3)

    ax_usd = ax_btc.twinx()
    ax_usd.plot(x, med_usd, color="darkorange", marker="o",
                 linewidth=2.0, markersize=6, label="Median net USD (line)")
    ax_usd.set_ylabel("Median net USD (wager-date)", color="darkorange")
    ax_usd.tick_params(axis="y", labelcolor="darkorange")
    ax_usd.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))

    lines_btc, labels_btc = ax_btc.get_legend_handles_labels()
    lines_usd, labels_usd = ax_usd.get_legend_handles_labels()
    ax_btc.legend(lines_btc + lines_usd, labels_btc + labels_usd,
                   loc="upper left", fontsize=8)
    ax_btc.set_title(f"{STRATEGY_DISPLAY[strategy]} — Median Net BTC by Bet-Count Bin\n"
                      f"with Median Net USD overlay (wager-date pricing)")

    out = out_dir / f"{strategy}_net_btc_binned_summary_augmented.pdf"
    plt.tight_layout()
    plt.savefig(str(out), bbox_inches="tight")
    plt.close()
    print(f"  Saved {out.name}")


# --------------------------------------------------------------------------- #
# Plot 3: net BTC scatter augmented
# --------------------------------------------------------------------------- #

def plot_net_btc_scatter_augmented(wallets: list[dict], strategy: str, out_dir: Path) -> None:
    n_bets  = [w["total_bets"] for w in wallets]
    net_btc = [w["net_btc"]    for w in wallets]
    net_usd = [w["net_usd"]    for w in wallets]

    fig, ax_btc = plt.subplots(figsize=(9, 5))
    ax_btc.scatter(n_bets, net_btc, c="steelblue", s=8, alpha=0.5, label="Net BTC (left axis)")
    ax_btc.axhline(0, color="black", linewidth=0.6, linestyle="--")
    ax_btc.set_xscale("log")
    ax_btc.set_xlabel("Strategy total bets (log scale)")
    ax_btc.set_ylabel("Net BTC", color="steelblue")
    ax_btc.tick_params(axis="y", labelcolor="steelblue")
    ax_btc.grid(True, alpha=0.3)

    ax_usd = ax_btc.twinx()
    ax_usd.scatter(n_bets, net_usd, c="darkorange", s=8, alpha=0.4,
                    marker="x", label="Net USD (right axis, wager-date)")
    ax_usd.set_ylabel("Net USD (wager-date)", color="darkorange")
    ax_usd.tick_params(axis="y", labelcolor="darkorange")
    ax_usd.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))

    lines_btc, labels_btc = ax_btc.get_legend_handles_labels()
    lines_usd, labels_usd = ax_usd.get_legend_handles_labels()
    ax_btc.legend(lines_btc + lines_usd, labels_btc + labels_usd,
                   loc="upper left", fontsize=8, markerscale=2)
    ax_btc.set_title(f"{STRATEGY_DISPLAY[strategy]} — Net BTC and Net USD per Wallet "
                      f"(twin-axis; {len(wallets):,} wallets)")

    out = out_dir / f"{strategy}_net_btc_scatter_augmented.pdf"
    plt.tight_layout()
    plt.savefig(str(out), bbox_inches="tight")
    plt.close()
    print(f"  Saved {out.name}")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Generate BTC+USD augmented plots per strategy.")
    p.add_argument("--db", default=str(DB_PATH), help="Path to SQLite DB.")
    p.add_argument("--use-cache", action="store_true",
                    help="Skip per-wallet USD recomputation if {Strategy}_wallets_btc_usd.csv exists.")
    p.add_argument("--strategies", nargs="*", default=list(LEADERBOARDS),
                    choices=list(LEADERBOARDS),
                    help="Which strategies to plot. Default: all.")
    return p


def main() -> int:
    args = build_arg_parser().parse_args()
    prices = load_prices()
    print(f"Loaded {len(prices):,} daily BTC prices.")
    con = sqlite3.connect(args.db)

    for strategy in args.strategies:
        print(f"\n=== {strategy} ===")
        out_dir = GLOBAL_DIR / strategy
        out_dir.mkdir(parents=True, exist_ok=True)

        wallets = compute_or_load_per_wallet(con, strategy, prices, args.use_cache)

        counts, mean_usd = aggregate_bets_into_btc_bins(
            con, [w["wallet_id"] for w in wallets], prices,
        )

        plot_base_bet_histogram_augmented(counts, mean_usd, strategy, out_dir)
        plot_net_btc_binned_summary_augmented(wallets, strategy, out_dir)
        plot_net_btc_scatter_augmented(wallets, strategy, out_dir)

    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
