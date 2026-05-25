#!/usr/bin/env python3
"""Generate all paper-quality plots from Global_Results data.

Reads the wallet leaderboard CSVs and the SQLite database to produce:

  1. wallet_profit_distribution.pdf  — histogram of net BTC per wallet (per strategy)
  2. cumulative_concentration.pdf    — Lorenz curve: top-N wallets vs % of total profit
  3. wagered_vs_profit.pdf           — scatter: BTC wagered vs net BTC per wallet
  4. daily_activity_btc.pdf          — daily wagered + daily net BTC (time series)
  5. daily_activity_usd.pdf          — same but each day converted at real BTC/USD price
  6. cumulative_profit_timeline.pdf  — cumulative net profit in BTC and USD over time

Figures 5 and 6 implement the "USD by wager date" version: each day's BTC
amounts are multiplied by the actual CryptoCompare closing price for that day,
not a single snapshot.  The price cache from generate_monetary_table.py is
reused if present; otherwise prices are fetched automatically.

Usage
-----
  python generate_global_plots.py [--db PATH]
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from SatoshiDice.core.dice_dict import dice_chances

GLOBAL_DIR  = PROJECT_ROOT / "Analysis_Results" / "Global_Results"
OUT_DIR     = PROJECT_ROOT / "Analysis_Results" / "Global_Plots"
PRICE_CACHE = PROJECT_ROOT / "Analysis_Results" / "btc_daily_prices.csv"

STRATEGIES = {
    "Martingale":      GLOBAL_DIR / "Martingale"      / "progression_stats_Martingale_wallet_profit_leaderboard.csv",
    "Flat Betting":    GLOBAL_DIR / "FlatBet"          / "progression_stats_FlatBet_wallet_profit_leaderboard.csv",
    "D'Alembert":      GLOBAL_DIR / "AlembertConsLoss" / "progression_stats_AlembertConsLoss_wallet_profit_leaderboard.csv",
}
COLORS = {"Martingale": "steelblue", "Flat Betting": "darkorange", "D'Alembert": "mediumseagreen"}

MULT_MAP = {addr: float(v.get("mult", 2.0)) for addr, v in dice_chances.items()}

# ── helpers ────────────────────────────────────────────────────────────────────

def load_leaderboard(path: Path) -> list[dict]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                net   = float(r["Net BTC"])
                wager = float(r["BTC Wagered"])
                streaks = int(r["Total Streaks"])
                bets  = int(r["Strategy Total Bets"])
            except (ValueError, KeyError):
                continue
            if streaks < 1:
                continue
            rows.append({"net": net, "wagered": wager, "streaks": streaks, "bets": bets,
                         "wallet": r.get("Wallet ID", "")})
    return rows


def load_prices(db_path: Path) -> dict[str, float]:
    if PRICE_CACHE.exists():
        prices = {}
        with open(PRICE_CACHE, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                prices[row["date"]] = float(row["price_usd"])
        return prices

    # fetch from CryptoCompare
    conn = sqlite3.connect(str(db_path))
    cur  = conn.cursor()
    cur.execute("SELECT DATE(MIN(bet_date)), DATE(MAX(bet_date)) FROM wager_events WHERE bet_date IS NOT NULL")
    start_date, end_date = cur.fetchone()
    conn.close()

    URL = "https://min-api.cryptocompare.com/data/v2/histoday?fsym=BTC&tsym=USD&limit={limit}&toTs={to_ts}"
    start_ts = int(datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    end_ts   = int(datetime.strptime(end_date,   "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    pairs, to_ts = [], end_ts
    while to_ts >= start_ts:
        limit = min((to_ts - start_ts) // 86400 + 1, 2000)
        with urllib.request.urlopen(URL.format(limit=int(limit), to_ts=to_ts), timeout=20) as resp:
            data = json.loads(resp.read())
        entries = data["Data"]["Data"]
        if not entries:
            break
        for e in entries:
            if e["close"] > 0 and e["time"] >= start_ts:
                dt = datetime.fromtimestamp(e["time"], tz=timezone.utc).strftime("%Y-%m-%d")
                pairs.append((dt, float(e["close"])))
        earliest = min(e["time"] for e in entries)
        to_ts = earliest - 86400
        if earliest <= start_ts:
            break

    seen, unique = set(), []
    for d, p in sorted(pairs):
        if d not in seen:
            seen.add(d); unique.append((d, p))
    PRICE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(PRICE_CACHE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["date", "price_usd"]); w.writerows(unique)
    return {d: p for d, p in unique}


def load_daily_timeseries(db_path: Path) -> dict[str, dict]:
    """Query wager_events for daily (wagered_btc, net_btc) grouped by date."""
    conn = sqlite3.connect(str(db_path))
    cur  = conn.cursor()
    cur.execute("""
        SELECT DATE(bet_date) AS day,
               dice_address,
               SUM(bet_amount)                                          AS wagered,
               SUM(CASE WHEN blockchain_win=1 THEN bet_amount ELSE 0 END) AS win_amt,
               SUM(CASE WHEN blockchain_win=0 THEN bet_amount ELSE 0 END) AS loss_amt
        FROM wager_events
        WHERE bet_amount IS NOT NULL AND bet_date IS NOT NULL
        GROUP BY day, dice_address
        ORDER BY day
    """)
    rows = cur.fetchall()
    conn.close()

    by_day: dict[str, dict] = {}
    for day, addr, wagered, win_amt, loss_amt in rows:
        if day is None:
            continue
        mult = MULT_MAP.get(addr, 2.0)
        net  = win_amt * (mult - 1.0) - loss_amt
        if day not in by_day:
            by_day[day] = {"wagered": 0.0, "net": 0.0}
        by_day[day]["wagered"] += wagered or 0.0
        by_day[day]["net"]     += net
    return by_day


# ── plot functions ─────────────────────────────────────────────────────────────

def plot_wallet_profit_distribution(data: dict[str, list]) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    for ax, (sname, rows) in zip(axes, data.items()):
        nets = np.array([r["net"] for r in rows])
        pos  = nets[nets > 0]
        neg  = nets[nets < 0]
        bins = np.linspace(nets.min(), max(nets.max(), 1), 60)
        ax.hist(neg, bins=bins, color="firebrick",  alpha=0.7, label=f"Loss ({len(neg):,})")
        ax.hist(pos, bins=bins, color=COLORS[sname], alpha=0.7, label=f"Profit ({len(pos):,})")
        ax.axvline(0, color="black", linewidth=0.9, linestyle="--")
        ax.set_title(sname, fontsize=11)
        ax.set_xlabel("Net BTC per wallet")
        ax.set_ylabel("Number of wallets")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        total = nets.sum()
        ax.text(0.97, 0.97, f"Total: {total:+,.1f} BTC",
                transform=ax.transAxes, ha="right", va="top", fontsize=8,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.7))
    fig.suptitle("Wallet-Level Net BTC Distribution by Strategy", fontsize=13, fontweight="bold")
    plt.tight_layout()
    p = OUT_DIR / "wallet_profit_distribution.pdf"
    plt.savefig(str(p), bbox_inches="tight"); plt.close()
    print(f"  Saved {p.name}")


def plot_cumulative_concentration(data: dict[str, list]) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    for sname, rows in data.items():
        nets = np.array(sorted([r["net"] for r in rows], reverse=True))
        total = nets.sum()
        if total <= 0:
            continue
        cum = np.cumsum(nets) / total * 100
        x   = np.arange(1, len(nets) + 1) / len(nets) * 100
        ax.plot(x, cum, color=COLORS[sname], linewidth=2, label=sname)
    ax.plot([0, 100], [0, 100], "k--", linewidth=1, alpha=0.5, label="Perfect equality")
    ax.set_xlabel("Cumulative % of wallets (ranked by profit)")
    ax.set_ylabel("Cumulative % of total net profit")
    ax.set_title("Profit Concentration — Lorenz Curve", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)
    ax.set_xlim(0, 100); ax.set_ylim(0, 110)
    plt.tight_layout()
    p = OUT_DIR / "cumulative_concentration.pdf"
    plt.savefig(str(p), bbox_inches="tight"); plt.close()
    print(f"  Saved {p.name}")


def plot_wagered_vs_profit(data: dict[str, list]) -> None:
    plot_strategies = {k: v for k, v in data.items() if k != "D'Alembert"}
    fig, axes = plt.subplots(1, len(plot_strategies), figsize=(12, 5))
    if len(plot_strategies) == 1:
        axes = [axes]
    for ax, (sname, rows) in zip(axes, plot_strategies.items()):
        wagered = np.array([r["wagered"] for r in rows])
        nets    = np.array([r["net"]     for r in rows])
        pos_mask = nets >= 0
        ax.scatter(wagered[pos_mask],  nets[pos_mask],  c=COLORS[sname], alpha=0.4,
                   s=8, label="Profit", rasterized=True)
        ax.scatter(wagered[~pos_mask], nets[~pos_mask], c="firebrick",   alpha=0.4,
                   s=8, label="Loss",   rasterized=True)
        ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
        ax.set_xscale("log")
        ax.set_xlabel("BTC Wagered (log scale)")
        ax.set_ylabel("Net BTC")
        ax.set_title(sname, fontsize=11)
        ax.legend(fontsize=8, markerscale=3)
        ax.grid(alpha=0.3)
    fig.suptitle("BTC Wagered vs. Net Profit per Wallet", fontsize=13, fontweight="bold")
    plt.tight_layout()
    p = OUT_DIR / "wagered_vs_profit.pdf"
    plt.savefig(str(p), bbox_inches="tight"); plt.close()
    print(f"  Saved {p.name}")


def plot_daily_activity_btc(ts: dict[str, dict]) -> None:
    dates    = sorted(ts.keys())
    date_obj = [datetime.strptime(d, "%Y-%m-%d") for d in dates]
    wagered  = [ts[d]["wagered"] for d in dates]
    net      = [ts[d]["net"]     for d in dates]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    ax1.fill_between(date_obj, wagered, alpha=0.6, color="steelblue")
    ax1.set_ylabel("Daily BTC Wagered")
    ax1.set_title("Daily Betting Activity — BTC", fontsize=11)
    ax1.grid(alpha=0.3)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))

    colors_net = ["steelblue" if v >= 0 else "firebrick" for v in net]
    ax2.bar(date_obj, net, color=colors_net, width=1.0, alpha=0.8)
    ax2.axhline(0, color="black", linewidth=0.8)
    ax2.set_ylabel("Daily Net BTC (player perspective)")
    ax2.set_xlabel("Date")
    ax2.grid(alpha=0.3)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+,.0f}"))

    fig.suptitle("SatoshiDice Daily Activity in BTC", fontsize=13, fontweight="bold")
    plt.tight_layout()
    p = OUT_DIR / "daily_activity_btc.pdf"
    plt.savefig(str(p), bbox_inches="tight"); plt.close()
    print(f"  Saved {p.name}")


def plot_daily_activity_usd(ts: dict[str, dict], prices: dict[str, float]) -> None:
    """Each day's BTC amounts are multiplied by that day's actual closing price."""
    dates     = sorted(d for d in ts if d in prices)
    date_obj  = [datetime.strptime(d, "%Y-%m-%d") for d in dates]
    wagered_u = [ts[d]["wagered"] * prices[d] for d in dates]
    net_u     = [ts[d]["net"]     * prices[d] for d in dates]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    ax1.fill_between(date_obj, wagered_u, alpha=0.6, color="darkorange")
    ax1.set_ylabel("Daily USD Wagered")
    ax1.set_title("Daily Betting Activity — USD at Wager Date Price", fontsize=11)
    ax1.grid(alpha=0.3)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda v, _: f"${v/1e6:.1f}M" if v >= 1e6 else f"${v/1e3:.0f}K"))

    colors_net = ["steelblue" if v >= 0 else "firebrick" for v in net_u]
    ax2.bar(date_obj, net_u, color=colors_net, width=1.0, alpha=0.8)
    ax2.axhline(0, color="black", linewidth=0.8)
    ax2.set_ylabel("Daily Net USD (player perspective)")
    ax2.set_xlabel("Date")
    ax2.grid(alpha=0.3)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda v, _: f"${v/1e6:+.1f}M" if abs(v) >= 1e6 else f"${v/1e3:+.0f}K"))

    fig.suptitle("SatoshiDice Daily Activity — USD at Each Day's BTC Price\n"
                 "(source: CryptoCompare daily close)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    p = OUT_DIR / "daily_activity_usd.pdf"
    plt.savefig(str(p), bbox_inches="tight"); plt.close()
    print(f"  Saved {p.name}")


def plot_cumulative_profit_timeline(ts: dict[str, dict], prices: dict[str, float]) -> None:
    """Cumulative net profit in BTC (left axis) and USD at wager date (right axis)."""
    dates    = sorted(ts.keys())
    date_obj = [datetime.strptime(d, "%Y-%m-%d") for d in dates]
    cum_btc  = np.cumsum([ts[d]["net"] for d in dates])
    cum_usd  = np.cumsum([ts[d]["net"] * prices.get(d, 0.0) for d in dates])

    fig, ax1 = plt.subplots(figsize=(12, 5))
    ax2 = ax1.twinx()

    ax1.plot(date_obj, cum_btc, color="steelblue",  linewidth=2, label="Cumulative net BTC")
    ax2.plot(date_obj, cum_usd, color="darkorange", linewidth=2, linestyle="--",
             label="Cumulative net USD (at wager-date price)")

    ax1.axhline(0, color="black", linewidth=0.7, linestyle=":")
    ax1.set_ylabel("Cumulative Net BTC", color="steelblue")
    ax1.tick_params(axis="y", labelcolor="steelblue")
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+,.0f}"))

    ax2.set_ylabel("Cumulative Net USD (at wager-date price)", color="darkorange")
    ax2.tick_params(axis="y", labelcolor="darkorange")
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda v, _: f"${v/1e6:+.1f}M" if abs(v) >= 1e6 else f"${v/1e3:+.0f}K"))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, fontsize=9, loc="upper left")

    ax1.set_xlabel("Date")
    ax1.grid(alpha=0.3)
    fig.suptitle("Cumulative Net Profit Over Time — All SatoshiDice Activity\n"
                 "USD line uses each day's actual BTC/USD closing price",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    p = OUT_DIR / "cumulative_profit_timeline.pdf"
    plt.savefig(str(p), bbox_inches="tight"); plt.close()
    print(f"  Saved {p.name}")


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(PROJECT_ROOT / "my_wallet_data.db"))
    args = parser.parse_args()
    db_path = Path(args.db)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading leaderboard CSVs...", flush=True)
    leaderboard_data = {sname: load_leaderboard(path)
                        for sname, path in STRATEGIES.items()}
    for sname, rows in leaderboard_data.items():
        total = sum(r["net"] for r in rows)
        print(f"  {sname}: {len(rows):,} wallets with streaks, total net {total:+,.1f} BTC")

    print("\nLoading BTC price data...", flush=True)
    prices = load_prices(db_path)
    print(f"  {len(prices):,} daily price records loaded.")

    print("\nQuerying DB for daily time series...", flush=True)
    ts = load_daily_timeseries(db_path)
    print(f"  {len(ts):,} distinct days in dataset.")

    print("\nGenerating plots...", flush=True)
    plot_wallet_profit_distribution(leaderboard_data)
    plot_cumulative_concentration(leaderboard_data)
    plot_wagered_vs_profit(leaderboard_data)
    plot_daily_activity_btc(ts)
    plot_daily_activity_usd(ts, prices)
    plot_cumulative_profit_timeline(ts, prices)

    print(f"\nAll plots saved to '{OUT_DIR}'.")


if __name__ == "__main__":
    main()
