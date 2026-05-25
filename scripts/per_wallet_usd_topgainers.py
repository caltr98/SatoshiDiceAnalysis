"""Compute per-wallet wager-date-priced USD figures for the top gainers/losers
tables in the paper.

For each of the 6 wallets per strategy table (3 gainers + 3 losers), this script:
  1. Pulls all bets from wager_events for that wallet, grouped by dice address.
  2. Runs the actual strategy class (FlatBet / Martingale / AlembertConsLoss) to
     identify the strategy streaks of length >= 6.
  3. For each bet inside a detected streak, converts:
        bet_USD     = bet_amount * BTC/USD price on bet_date
        win_USD     = win ? (bet_amount * mult - bet_amount) * price : 0
        loss_USD    = !win ? bet_amount * price : 0
  4. Aggregates per wallet:
        Wagered USD  = sum(bet_USD)
        Wins USD     = sum(win_USD)
        Losses USD   = sum(loss_USD)
        Net USD      = Wins USD - Losses USD

Uses CryptoCompare daily-close prices from btc_daily_prices.csv. Prices are
indexed by date (YYYY-MM-DD); if a bet's date is outside the cached range we
fall back to the nearest available date.
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from SatoshiDice.strategies import FlatBet, Martingale, AlembertConsLoss
from SatoshiDice.core.dice_dict import dice_chances


DB_PATH    = PROJECT_ROOT / "my_wallet_data.db"
PRICE_PATH = PROJECT_ROOT / "Analysis_Results" / "btc_daily_prices.csv"

TOP_WALLETS = {
    "FlatBet": [
        # top gainers
        "00e38501eb04a305", "2eef37dd870cd125", "adbdc6ae6e8db179",
        # top losers
        "0007647890766c67", "004a6bba033a1fc7", "6819688371680df4",
    ],
    "Martingale": [
        "00e38501eb04a305", "7e7e9f348c794c2e", "2eef37dd870cd125",
        "0007647890766c67", "004a6bba033a1fc7", "6819688371680df4",
    ],
    "AlembertConsLoss": [
        "86f6a225f76fb810", "0263403fd9e9c8f1", "e51597c31b26f1af",
        "0007606ab0b3c5d6", "204f52169c6ba9ed", "01a722551bfe1653",
    ],
}


def load_prices() -> dict[str, float]:
    prices: dict[str, float] = {}
    with open(PRICE_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            prices[row["date"]] = float(row["price_usd"])
    return prices


def price_for(prices: dict[str, float], date_str: str) -> float:
    """Return price for YYYY-MM-DD. Fall back to nearest if missing."""
    day = date_str[:10]
    if day in prices:
        return prices[day]
    # nearest fallback
    keys = sorted(prices.keys())
    if day < keys[0]:
        return prices[keys[0]]
    if day > keys[-1]:
        return prices[keys[-1]]
    # binary-ish nearest
    import bisect
    i = bisect.bisect_left(keys, day)
    candidates = []
    if i > 0:           candidates.append(keys[i-1])
    if i < len(keys):   candidates.append(keys[i])
    nearest = min(candidates, key=lambda k: abs((k > day) - (k < day)))
    return prices[nearest]


# --- Stub PlayerDiceProfile that just captures streaks --------------------- #

class _StubProfile:
    def __init__(self, wallet_id: str):
        self.wallet_id = wallet_id
        self.total_bets_analyzed = 0
        self.captured_streaks: list[list[tuple]] = []   # list of streaks; each streak is list of bet tuples
        # FlatBet keeps per-address tx tuples (6 fields). Mixed-address strategies use 8 fields.
        self.streak_stats = {}

    def record_bet(self, cur, dice_address, current_win, sent_amount, block_height, block_pos):
        pass

    def record_streak(self, cur, address_or_label, streaks, metadata=None):
        for streak in streaks:
            self.captured_streaks.append(streak)


def _query_per_address_bets(cur, wallet_id: str) -> dict[str, list[tuple]]:
    """Return a {dice_address: [(tx_date, bet_amount, txid, win_bool, block_height, block_pos), ...]} map.

    Matches secret_key_helper.get_wager_table_bets exactly (same JOIN + ORDER BY).
    """
    cur.execute(
        """
        SELECT we.dice_address, we.bet_date, we.bet_amount, we.bet_txid,
               we.blockchain_win,
               COALESCE(we.block_height, st.block_height) AS block_height,
               st.block_pos
        FROM wager_events we
        LEFT JOIN satoshi_tx_received st ON st.txid = we.bet_txid
        WHERE we.wallet_id = ?
        ORDER BY
            we.bet_date ASC,
            COALESCE(we.block_height, st.block_height) ASC,
            COALESCE(st.block_pos, -1) ASC,
            we.bet_txid ASC
        """,
        (wallet_id,),
    )
    by_addr: dict[str, list[tuple]] = defaultdict(list)
    for addr, date, amount, txid, win, block_height, block_pos in cur.fetchall():
        by_addr[addr].append((date, amount, txid, bool(win), block_height, block_pos))
    return by_addr


def compute_for_wallet(con, wallet_id: str, strategy_obj, prices: dict[str, float]) -> dict:
    """Run the strategy on the wallet's bets and aggregate USD figures over streak bets."""
    cur = con.cursor()
    preloaded = _query_per_address_bets(cur, wallet_id)
    if not preloaded:
        return _empty_aggregate()

    profile = _StubProfile(wallet_id)
    is_mixed = getattr(strategy_obj, "uses_mixed_address_sequences", False)

    if is_mixed:
        # Martingale & AlembertConsLoss take preloaded_tx_map keyed by address;
        # they sort & merge across addresses internally.
        strategy_obj.analyze(
            profile, cur, secret_key_helper=None,
            min_length=6, address_list=list(preloaded.keys()),
            outcome_mode="wager_table",
            preloaded_tx_map=preloaded,
        )
    else:
        # FlatBet: per-address invocation
        for dice_address, tx_info in preloaded.items():
            strategy_obj.analyze(
                profile, cur, secret_key_helper=None,
                min_length=6, dice_address=dice_address,
                outcome_mode="wager_table",
                preloaded_tx_map={dice_address: tx_info},
            )

    # FlatBet streak entries don't carry (address, mult); build a lookup by txid.
    txid_to_mult: dict[str, float] = {}
    if not is_mixed:
        for addr, tx_list in preloaded.items():
            mult_for_addr = float(dice_chances.get(addr, {}).get("mult", 2.0))
            for _date, _amount, txid, _win, _bh, _bp in tx_list:
                txid_to_mult[txid] = mult_for_addr

    # Aggregate over captured strategy bets
    wagered_btc = wagered_usd = 0.0
    wins_btc    = wins_usd    = 0.0
    losses_btc  = losses_usd  = 0.0
    bet_count   = 0

    for streak in profile.captured_streaks:
        for entry in streak:
            # FlatBet entry shape: (tx_date, amount, txid, win, block_height, block_pos)
            # Mixed   entry shape: (tx_date, amount, txid, win, block_height, block_pos, address, mult)
            tx_date  = entry[0]
            amount   = entry[1]
            win_flag = bool(entry[3])
            mult     = float(entry[7]) if len(entry) >= 8 else txid_to_mult.get(entry[2], 2.0)

            price = price_for(prices, tx_date)
            wagered_btc += amount
            wagered_usd += amount * price
            bet_count   += 1
            if win_flag:
                gain_btc  = amount * (mult - 1.0)
                wins_btc += gain_btc
                wins_usd += gain_btc * price
            else:
                losses_btc += amount
                losses_usd += amount * price

    net_btc = wins_btc - losses_btc
    net_usd = wins_usd - losses_usd

    return {
        "bets":          bet_count,
        "wagered_btc":   wagered_btc,
        "wagered_usd":   wagered_usd,
        "wins_btc":      wins_btc,
        "wins_usd":      wins_usd,
        "losses_btc":    losses_btc,
        "losses_usd":    losses_usd,
        "net_btc":       net_btc,
        "net_usd":       net_usd,
    }


def _empty_aggregate() -> dict:
    return {k: 0 for k in [
        "bets", "wagered_btc", "wagered_usd", "wins_btc", "wins_usd",
        "losses_btc", "losses_usd", "net_btc", "net_usd",
    ]}


def fmt_usd(x: float) -> str:
    a = abs(x)
    sign = "-" if x < 0 else ""
    if a >= 1_000_000:
        return f"{sign}${a/1_000_000:.2f}M"
    if a >= 1_000:
        return f"{sign}${a/1_000:.1f}K"
    return f"{sign}${a:,.0f}"


def main() -> int:
    prices = load_prices()
    con = sqlite3.connect(str(DB_PATH))

    strategies = {
        "FlatBet":          FlatBet(),
        "Martingale":       Martingale(),
        "AlembertConsLoss": AlembertConsLoss(),
    }

    for strat_name, wallets in TOP_WALLETS.items():
        strat = strategies[strat_name]
        print(f"\n=== {strat_name} ===")
        print(f"{'wallet':<22} {'bets':>6} {'Net BTC':>12} {'Net USD':>14} "
              f"{'Wins BTC':>12} {'Wins USD':>14} {'Wagered BTC':>14} {'Wagered USD':>14}")
        for wid in wallets:
            res = compute_for_wallet(con, wid, strat, prices)
            print(f"{wid:<22} {res['bets']:>6} "
                  f"{res['net_btc']:>12.2f} {fmt_usd(res['net_usd']):>14} "
                  f"{res['wins_btc']:>12.2f} {fmt_usd(res['wins_usd']):>14} "
                  f"{res['wagered_btc']:>14.2f} {fmt_usd(res['wagered_usd']):>14}")

    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
