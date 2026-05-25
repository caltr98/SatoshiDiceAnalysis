"""Compute strategy-aggregate USD totals at wager-date pricing.

For each strategy (FlatBet, Martingale, AlembertConsLoss), iterate the
leaderboard CSV (every wallet that produced at least one valid streak),
re-run the strategy classifier per wallet using the same code path as the
published analysis, and sum:
  - Total bets in streaks
  - Total wagered USD = sum(bet_amount * price_on_bet_date)
  - Total wins USD    = sum_{win} (bet_amount * (mult - 1)) * price_on_bet_date
  - Total losses USD  = sum_{loss}  bet_amount * price_on_bet_date
  - Net USD = Total wins USD - Total losses USD

Outputs a CSV with one row per strategy.
"""

from __future__ import annotations
import csv
import sqlite3
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.per_wallet_usd_topgainers import (
    load_prices, compute_for_wallet,
)
from SatoshiDice.strategies import FlatBet, Martingale, AlembertConsLoss

DB_PATH = PROJECT_ROOT / "my_wallet_data.db"
OUT_PATH = PROJECT_ROOT / "Analysis_Results" / "monetary_significance_wager_date.csv"

LEADERBOARDS = {
    "FlatBet":          PROJECT_ROOT / "Analysis_Results" / "Global_Results" / "FlatBet"          / "progression_stats_FlatBet_wallet_profit_leaderboard.csv",
    "Martingale":       PROJECT_ROOT / "Analysis_Results" / "Global_Results" / "Martingale"       / "progression_stats_Martingale_wallet_profit_leaderboard.csv",
    "AlembertConsLoss": PROJECT_ROOT / "Analysis_Results" / "Global_Results" / "AlembertConsLoss" / "progression_stats_AlembertConsLoss_wallet_profit_leaderboard.csv",
}


def main() -> int:
    prices = load_prices()
    con = sqlite3.connect(str(DB_PATH))
    strategies = {
        "FlatBet":          FlatBet(),
        "Martingale":       Martingale(),
        "AlembertConsLoss": AlembertConsLoss(),
    }

    rows = []
    for strat_name, lb_path in LEADERBOARDS.items():
        wallet_ids = []
        with open(lb_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                wallet_ids.append(r["Wallet ID"])
        print(f"\n[{strat_name}]  {len(wallet_ids)} wallets to process")

        strat = strategies[strat_name]
        agg = dict(bets=0, wagered_btc=0.0, wagered_usd=0.0,
                   wins_btc=0.0, wins_usd=0.0,
                   losses_btc=0.0, losses_usd=0.0,
                   net_btc=0.0,   net_usd=0.0)
        t0 = time.time()
        for i, wid in enumerate(wallet_ids, 1):
            res = compute_for_wallet(con, wid, strat, prices)
            for k in agg:
                agg[k] += res[k]
            if i % 500 == 0:
                elapsed = time.time() - t0
                eta = elapsed * (len(wallet_ids) - i) / i
                print(f"  {strat_name}: {i:,}/{len(wallet_ids):,}  "
                      f"net_btc so far: {agg['net_btc']:+,.2f}  "
                      f"net_usd: {agg['net_usd']:+,.0f}  "
                      f"elapsed {elapsed:.0f}s  eta {eta:.0f}s", flush=True)
        elapsed = time.time() - t0
        print(f"  done in {elapsed:.0f}s")
        print(f"  {strat_name} aggregate:")
        for k, v in agg.items():
            print(f"    {k:<13} = {v:,.4f}" if isinstance(v, float) else f"    {k:<13} = {v}")

        rows.append({"strategy": strat_name, **agg})

    con.close()

    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print(f"\nWrote: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
