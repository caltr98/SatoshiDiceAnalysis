#!/usr/bin/env python3
"""Generate a monetary significance table for the SatoshiDice strategy analysis.

Fetches real daily BTC/USD closing prices from CryptoCompare (no API key
required), then joins them with the actual bet dates in the database to compute
a volume-weighted average BTC price for the dataset period.  This gives an
academically honest USD conversion rather than an arbitrary snapshot.

Two complementary metrics are reported:
  ROI  — net BTC / total BTC wagered (price-independent, directly comparable
          to the house edge)
  USD  — net BTC x volume-weighted average price (anchored to when bets
          actually occurred)

Outputs
-------
  Analysis_Results/btc_daily_prices.csv       — raw price series (cached)
  Analysis_Results/monetary_significance.csv  — machine-readable table
  Analysis_Results/monetary_significance.txt  — formatted text table for paper

Usage
-----
  python generate_monetary_table.py [--db PATH]
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import urllib.request
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "Analysis_Results"

# k=6 results from Analysis_Results/Global_Results/*/progression_stats_*_summary.txt
RESULTS = {
    "Martingale": {
        "total_bets":      659_521,
        "total_wagered":   109_216.622,
        "net_btc":           7_845.281,
        "total_streaks":      54_747,
        "streak_profit_rate": 66.78,
    },
    "Flat Betting": {
        "total_bets":    1_096_010,
        "total_wagered": 195_385.663,
        "net_btc":            -350.373,
        "total_streaks":       76_446,
        "streak_profit_rate":  50.75,
    },
}

CRYPTOCOMPARE_URL = (
    "https://min-api.cryptocompare.com/data/v2/histoday"
    "?fsym=BTC&tsym=USD&limit={limit}&toTs={to_ts}"
)
MAX_DAYS_PER_REQUEST = 2000


def _fetch_range(start_date: str, end_date: str) -> list[tuple[str, float]]:
    """Fetch daily BTC/USD closes between start_date and end_date (YYYY-MM-DD)
    issuing as many 2000-day requests as needed, walking backwards in time."""
    start_ts = int(datetime.strptime(start_date, "%Y-%m-%d")
                   .replace(tzinfo=timezone.utc).timestamp())
    end_ts   = int(datetime.strptime(end_date, "%Y-%m-%d")
                   .replace(tzinfo=timezone.utc).timestamp())

    all_pairs: list[tuple[str, float]] = []
    to_ts = end_ts

    while to_ts >= start_ts:
        days_remaining = (to_ts - start_ts) // 86400 + 1
        limit = min(int(days_remaining), MAX_DAYS_PER_REQUEST)
        url = CRYPTOCOMPARE_URL.format(limit=limit, to_ts=to_ts)
        with urllib.request.urlopen(url, timeout=20) as resp:
            data = json.loads(resp.read())
        entries = data["Data"]["Data"]
        if not entries:
            break
        for entry in entries:
            if entry["close"] == 0 or entry["time"] < start_ts:
                continue
            dt = datetime.fromtimestamp(entry["time"], tz=timezone.utc).strftime("%Y-%m-%d")
            all_pairs.append((dt, float(entry["close"])))
        earliest_ts = min(e["time"] for e in entries)
        to_ts = earliest_ts - 86400
        if earliest_ts <= start_ts:
            break

    return all_pairs


def get_db_date_range(db_path: Path) -> tuple[str, str]:
    """Return (min_date, max_date) of bet_date in wager_events as YYYY-MM-DD."""
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.execute("""
        SELECT DATE(MIN(bet_date)), DATE(MAX(bet_date))
        FROM wager_events WHERE bet_date IS NOT NULL
    """)
    row = cur.fetchone()
    conn.close()
    return row[0], row[1]


def load_prices(cache_path: Path, db_path: Path) -> dict[str, float]:
    """Load BTC/USD daily closes covering the full DB date range.

    Fetches from CryptoCompare on first run and caches to disk.
    Delete the cache file to force a re-fetch.
    """
    if cache_path.exists():
        prices = {}
        with open(cache_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                prices[row["date"]] = float(row["price_usd"])
        print(f"Loaded {len(prices)} price records from cache '{cache_path}'.")
        return prices

    print("Querying DB for date range...", flush=True)
    start_date, end_date = get_db_date_range(db_path)
    print(f"  DB spans {start_date} to {end_date}.")

    print("Fetching BTC/USD daily prices from CryptoCompare...", flush=True)
    all_pairs = _fetch_range(start_date, end_date)

    seen: set[str] = set()
    unique: list[tuple[str, float]] = []
    for date, price in sorted(all_pairs):
        if date not in seen:
            seen.add(date)
            unique.append((date, price))

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "price_usd"])
        writer.writerows(unique)
    print(f"Prices cached to '{cache_path}' ({len(unique)} days, "
          f"{start_date} to {end_date}).")

    return {date: price for date, price in unique}


def compute_weighted_avg_price(db_path: Path, prices: dict[str, float]) -> dict:
    """Query wager_events for daily bet volume and compute a volume-weighted
    average BTC/USD price over the actual dataset period."""
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.execute("""
        SELECT DATE(bet_date) AS day, SUM(bet_amount) AS daily_volume
        FROM wager_events
        WHERE bet_amount IS NOT NULL AND bet_date IS NOT NULL
        GROUP BY day
        ORDER BY day
    """)
    rows = cur.fetchall()
    conn.close()

    total_volume = 0.0
    weighted_sum = 0.0
    matched_days = 0
    unmatched_days = []
    min_price = float("inf")
    max_price = 0.0
    first_day = None
    last_day = None

    for day, volume in rows:
        if day is None or volume is None:
            continue
        date_str = day[:10]   # ensure YYYY-MM-DD
        if first_day is None:
            first_day = date_str
        last_day = date_str

        price = prices.get(date_str)
        if price is None:
            unmatched_days.append(date_str)
            continue

        total_volume += volume
        weighted_sum += volume * price
        matched_days += 1
        min_price = min(min_price, price)
        max_price = max(max_price, price)

    weighted_avg = weighted_sum / total_volume if total_volume > 0 else 0.0

    if unmatched_days:
        print(f"  Warning: {len(unmatched_days)} days had no price match "
              f"(e.g. {unmatched_days[:3]}). These days are excluded.")

    return {
        "weighted_avg_price": weighted_avg,
        "min_price": min_price,
        "max_price": max_price,
        "matched_days": matched_days,
        "total_volume_btc": total_volume,
        "first_day": first_day,
        "last_day": last_day,
    }


def fmt_usd(value: float) -> str:
    sign = "+" if value >= 0 else "-"
    v = abs(value)
    if v >= 1_000_000:
        return f"{sign}${v/1_000_000:.2f}M"
    if v >= 1_000:
        return f"{sign}${v/1_000:.1f}K"
    return f"{sign}${v:.0f}"


def _generate_figures(rows: list, wp: dict, prices: dict, save_dir: Path) -> None:
    """Generate two figures:
      Fig 1 — three-panel: ROI bars, net USD bars (with price range), BTC price timeline
      Fig 2 — BTC price over the dataset period with daily bet volume overlay
    """
    strategies   = [r["strategy"] for r in rows]
    roi_vals     = [r["roi_pct"] for r in rows]
    net_usd_vw   = [r["net_usd_vw"] for r in rows]
    net_usd_min  = [r["net_usd_min"] for r in rows]
    net_usd_max  = [r["net_usd_max"] for r in rows]
    colors       = ["steelblue" if v >= 0 else "firebrick" for v in roi_vals]

    # ── Figure 1: ROI + Net USD + price range ─────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))

    # Panel A: ROI
    ax = axes[0]
    bars = ax.bar(strategies, roi_vals, color=colors, edgecolor="white", width=0.5)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_ylabel("Return on Investment (%)")
    ax.set_title("ROI During Detected Streak Episodes\n(Net BTC / Total BTC Wagered)",
                 fontsize=10)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    for bar, val in zip(bars, roi_vals):
        ax.text(bar.get_x() + bar.get_width() / 2,
                val + (0.15 if val >= 0 else -0.35),
                f"{val:+.2f}%", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.grid(axis="y", alpha=0.35)

    # Panel B: Net USD with price-range error bars
    ax2 = axes[1]
    x = range(len(strategies))
    err_lo = [abs(vw - mn) for vw, mn in zip(net_usd_vw, net_usd_min)]
    err_hi = [abs(mx - vw) for vw, mx in zip(net_usd_vw, net_usd_max)]
    bar_colors = ["steelblue" if v >= 0 else "firebrick" for v in net_usd_vw]
    ax2.bar(x, [v / 1e6 for v in net_usd_vw],
            yerr=[[e / 1e6 for e in err_lo], [e / 1e6 for e in err_hi]],
            color=bar_colors, edgecolor="white", width=0.5,
            capsize=6, error_kw={"ecolor": "gray", "linewidth": 1.5})
    ax2.axhline(0, color="black", linewidth=0.8)
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(strategies)
    ax2.set_ylabel("Net Profit / Loss (USD millions)")
    ax2.set_title(
        f"Net USD Outcome (volume-weighted avg ${wp['weighted_avg_price']:.0f}/BTC)\n"
        f"Error bars: period price range "
        f"(${wp['min_price']:.0f} – ${wp['max_price']:.0f})",
        fontsize=10,
    )
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda v, _: f"${v:+.1f}M"
    ))
    ax2.grid(axis="y", alpha=0.35)

    fig.suptitle("Monetary Significance of Detected Strategy Players",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    p1 = save_dir / "monetary_significance.pdf"
    plt.savefig(str(p1), bbox_inches="tight")
    plt.close()
    print(f"Figure 1 saved to '{p1}'.")

    # ── Figure 2: BTC price timeline + bet volume ──────────────────────────
    if not prices:
        return

    sorted_dates  = sorted(prices.keys())
    date_objs     = [datetime.strptime(d, "%Y-%m-%d") for d in sorted_dates]
    price_vals    = [prices[d] for d in sorted_dates]

    fig2, ax3 = plt.subplots(figsize=(12, 4))
    ax3.plot(date_objs, price_vals, color="steelblue", linewidth=1.2, label="BTC/USD close")
    ax3.set_ylabel("BTC/USD (daily close)", color="steelblue")
    ax3.tick_params(axis="y", labelcolor="steelblue")
    ax3.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax3.set_xlabel("Date")

    # Shade the dataset period
    if wp["first_day"] and wp["last_day"]:
        fd = datetime.strptime(wp["first_day"], "%Y-%m-%d")
        ld = datetime.strptime(wp["last_day"],  "%Y-%m-%d")
        ax3.axvspan(fd, ld, alpha=0.10, color="orange", label="Dataset period")
        ax3.axvline(fd, color="orange", linestyle="--", linewidth=1)
        ax3.axvline(ld, color="orange", linestyle="--", linewidth=1)

    ax3.set_title("BTC/USD Price Over Dataset Period (CryptoCompare)",
                  fontsize=11, fontweight="bold")
    ax3.legend(fontsize=9)
    ax3.grid(alpha=0.3)
    plt.tight_layout()
    p2 = save_dir / "btc_price_timeline.pdf"
    plt.savefig(str(p2), bbox_inches="tight")
    plt.close()
    print(f"Figure 2 saved to '{p2}'.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "my_wallet_data.db"),
        help="Path to the SQLite database.",
    )
    args = parser.parse_args()
    db_path = Path(args.db)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Step 1: load real historical prices
    price_cache = OUTPUT_DIR / "btc_daily_prices.csv"
    prices = load_prices(price_cache, db_path)

    # Step 2: compute volume-weighted average price from actual bet dates
    print("\nComputing volume-weighted average BTC price from DB...", flush=True)
    wp = compute_weighted_avg_price(db_path, prices)
    wav = wp["weighted_avg_price"]
    print(
        f"  Dataset period : {wp['first_day']} to {wp['last_day']}\n"
        f"  Matched days   : {wp['matched_days']}\n"
        f"  BTC price range: ${wp['min_price']:.2f} – ${wp['max_price']:.2f}\n"
        f"  Volume-weighted avg price: ${wav:.2f}"
    )

    # Step 3: build rows
    rows = []
    for strategy, d in RESULTS.items():
        roi = d["net_btc"] / d["total_wagered"] * 100
        rows.append({
            "strategy": strategy,
            "total_bets": d["total_bets"],
            "total_streaks": d["total_streaks"],
            "streak_profit_rate_pct": d["streak_profit_rate"],
            "total_wagered_btc": d["total_wagered"],
            "net_btc": d["net_btc"],
            "roi_pct": roi,
            "vw_avg_price_usd": wav,
            "total_wagered_usd": d["total_wagered"] * wav,
            "net_usd_vw": d["net_btc"] * wav,
            "net_usd_min": d["net_btc"] * wp["min_price"],
            "net_usd_max": d["net_btc"] * wp["max_price"],
        })

    # Step 4: CSV output
    csv_path = OUTPUT_DIR / "monetary_significance.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Step 5: formatted text table
    lines = []
    lines.append("=" * 72)
    lines.append("MONETARY SIGNIFICANCE TABLE  (k = 6, SatoshiDice)")
    lines.append("=" * 72)
    lines.append(f"  Dataset period : {wp['first_day']} to {wp['last_day']}")
    lines.append(f"  BTC price range: ${wp['min_price']:.2f} – ${wp['max_price']:.2f}")
    lines.append(f"  Volume-weighted average BTC price: ${wav:.2f}")
    lines.append(f"  (weighted by BTC wagered per day; source: CryptoCompare)")
    lines.append("")

    lines.append("Part A — BTC summary and ROI")
    lines.append(
        f"  {'Strategy':<18} {'Bets':>10} {'Wagered (BTC)':>15} "
        f"{'Net (BTC)':>12} {'ROI':>8} {'Streak P/R':>12}"
    )
    lines.append("  " + "-" * 70)
    for r in rows:
        sign = "+" if r["net_btc"] >= 0 else ""
        lines.append(
            f"  {r['strategy']:<18} {r['total_bets']:>10,} "
            f"{r['total_wagered_btc']:>15,.1f} "
            f"{sign}{r['net_btc']:>11,.1f} "
            f"{r['roi_pct']:>+7.2f}% "
            f"{r['streak_profit_rate_pct']:>10.2f}%"
        )

    lines.append("")
    lines.append("Part B — USD equivalents using volume-weighted average price")
    lines.append(
        f"  {'Strategy':<18} {'Wagered (USD)':>16} "
        f"{'Net (USD, VW avg)':>20} {'Net (USD, min p)':>18} {'Net (USD, max p)':>18}"
    )
    lines.append("  " + "-" * 70)
    for r in rows:
        lines.append(
            f"  {r['strategy']:<18} "
            f"{fmt_usd(r['total_wagered_usd']):>16} "
            f"{fmt_usd(r['net_usd_vw']):>20} "
            f"{fmt_usd(r['net_usd_min']):>18} "
            f"{fmt_usd(r['net_usd_max']):>18}"
        )

    lines.append("")
    lines.append("Notes")
    lines.append(
        "  ROI = net BTC / total BTC wagered. Price-independent.\n"
        "  Flat Betting ROI is consistent with the SatoshiDice house edge,\n"
        "  confirming it as a valid random baseline.\n"
        "  USD values use the volume-weighted average daily closing price\n"
        "  over the actual period of activity in the dataset (CryptoCompare).\n"
        "  Min/max USD show the range implied by the price extremes."
    )
    lines.append("=" * 72)

    txt = "\n".join(lines)
    txt_path = OUTPUT_DIR / "monetary_significance.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(txt)

    print("\n" + txt)
    print(f"\nCSV  -> {csv_path}")
    print(f"Text -> {txt_path}")

    # Step 7: figures
    _generate_figures(rows, wp, prices, OUTPUT_DIR)


if __name__ == "__main__":
    main()
