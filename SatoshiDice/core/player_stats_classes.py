from __future__ import annotations

import networkx as nx
import math
from datetime import datetime
from dataclasses import dataclass, field
from collections import defaultdict, Counter
from abc import ABC, abstractmethod

@dataclass
class BetResults:
    """
    Aggregated results for a single wallet's bets against one dice address.
    Tracks wins/losses, BTC flow, streak lengths, and bot detection metrics.
    """

    # 1dice address parameters
    chance: float = 0.0     # probability of winning
    mult: float = 0.0       # payout multiplier on a win
    less_than: int = 0      # roll threshold

    # Streak tracking
    longest_win_streak: int = 0
    longest_loss_streak: int = 0
    total_wins: int = 0
    total_losses: int = 0

    # BTC flow
    btc_wagered: float = 0.0
    total_gain_btc: float = 0.0
    total_loss_btc: float = 0.0

    # Running counters for calculate_longest — not meaningful as standalone values
    current_wins: int = 0
    current_losses: int = 0

    # Bot detection — mirrors the fields in StreakResults but uses running counters
    # instead of iterating a history list, since BetResults has no streak_history
    consecutive_block_pos_bets: int = 0
    same_block_bets: int = 0
    block_pos_distances: Counter = field(default_factory=Counter)
    block_height_distances: Counter = field(default_factory=Counter)
    last_block_pos: int = None
    last_block_height: int = None

    @property
    def net_btc_gain(self):
        return self.total_gain_btc - self.total_loss_btc

    @property
    def net_win_loss(self):
        return self.total_wins - self.total_losses

    @property
    def total_win_loss(self):
        return self.total_wins + self.total_losses

    def calculate_longest(self, is_win):
        """Updates running streak counters and records a new longest if needed."""
        if is_win:
            self.current_wins += 1
            self.current_losses = 0
            self.longest_win_streak = max(self.current_wins, self.longest_win_streak)
        else:
            self.current_losses += 1
            self.current_wins = 0
            self.longest_loss_streak = max(self.current_losses, self.longest_loss_streak)

    def update(self, is_win, amount, block_height=None, block_pos=None):
        self.btc_wagered += amount
        self.calculate_longest(is_win)

        if is_win:
            self.total_wins += 1
            self.total_gain_btc += (amount * self.mult) - amount
        else:
            self.total_losses += 1
            self.total_loss_btc += amount

        # Only compute block distances if we have a previous bet to compare against
        if all(v is not None for v in (self.last_block_height, self.last_block_pos, block_height, block_pos)):
            block_height_distance = abs(block_height - self.last_block_height)
            self.block_height_distances[block_height_distance] += 1

            if self.last_block_height == block_height:
                self.same_block_bets += 1
                bp_distance = abs(block_pos - self.last_block_pos)
                self.block_pos_distances[bp_distance] += 1

                if abs(block_pos - self.last_block_pos) == 1:
                    self.consecutive_block_pos_bets += 1

        self.last_block_height = block_height
        self.last_block_pos = block_pos

@dataclass
class WheelResult:
    """
    Links a blockchain transaction graph to its betting results for one wheel session.
    """
    initial_tx: str                         # starting txid for this wheel
    wheel_graph: nx.MultiDiGraph            # NetworkX graph of the wheel

    # Per-address stats for this session. Keyed by dice address so stats stay
    # separate if the player switches addresses mid-wheel.
    wheel_bet_stats: dict[str, BetResults]


@dataclass
class StreakResults:
    """
    Per-address strategy stats: streak history, BTC flow, outcome breakdowns,
    and bot detection metrics. Used by Martingale, D'Alembert, flat bet, etc.
    """

    # 1dice address parameters
    chance: float = 0.0
    mult: float = 0.0
    less_than: int = 0

    streak_history: list = field(default_factory=list)
    # Frequency count of the opening bet amount for each streak
    base_bet_amounts: Counter = field(default_factory=Counter)

    # Streak length records
    longest_bet_streak: int = 0
    longest_win_streak: int = 0
    longest_loss_streak: int = 0

    total_wins: int = 0
    total_losses: int = 0

    # BTC flow
    btc_wagered: float = 0.0
    total_gain_btc: float = 0.0
    total_loss_btc: float = 0.0

    # Streak outcome breakdown
    streaks_started_with_win: int = 0
    streaks_started_with_loss: int = 0
    streaks_ended_with_win: int = 0
    streaks_ended_with_loss: int = 0
    streaks_with_profit: int = 0
    streaks_with_loss: int = 0
    total_streak_profit_btc: float = 0.0
    total_streak_loss_btc: float = 0.0  # stored as negative (e.g. -0.5 BTC)

    # Bot detection
    block_height_distances: Counter = field(default_factory=Counter)
    block_pos_distances: Counter = field(default_factory=Counter)
    consecutive_block_pos_bets: int = 0
    same_block_bets: int = 0

    # Accumulators for avg_streak_duration
    total_streak_seconds: float = 0.0
    total_timed_streaks: int = 0

    @property
    def net_btc_gain(self) -> float:
        return self.total_gain_btc - self.total_loss_btc

    @property
    def net_win_loss(self) -> int:
        return self.total_wins - self.total_losses

    @property
    def total_win_loss(self) -> int:
        return self.total_wins + self.total_losses

    @property
    def avg_streak_duration(self) -> float:
        if self.total_timed_streaks == 0:
            return 0.0
        return self.total_streak_seconds / self.total_timed_streaks

    def update(self, is_win, amount):
        """Updates aggregate wager and profit/loss totals for a single bet."""
        self.btc_wagered += amount

        if is_win:
            self.total_wins += 1
            self.total_gain_btc += (amount * self.mult) - amount
        else:
            self.total_losses += 1
            self.total_loss_btc += amount

    def calculate_streak_profit(self, streak) -> float:
        """Returns the net BTC profit/loss for a single streak."""
        profit = 0.0
        for _, amount, _, is_win, *_ in streak:
            if is_win:
                profit += (amount * self.mult) - amount
            else:
                profit -= amount
        return profit

    def _calculate_timestamp_metrics(self, new_streaks):
        """
        Computes block distance and duration metrics for a batch of new streaks.
        Only called on newly added streaks to avoid double-counting.
        """
        for streak in new_streaks:
            if not streak:
                continue

            timestamps = [entry[0] for entry in streak]
            block_heights = [entry[4] if len(entry) > 4 else None for entry in streak]
            block_positions = [entry[5] if len(entry) > 5 else None for entry in streak]

            parsed = [datetime.strptime(ts, '%Y-%m-%d %H:%M:%S') for ts in timestamps]
            duration = (parsed[-1] - parsed[0]).total_seconds()

            self.total_streak_seconds += duration
            self.total_timed_streaks += 1

            for j in range(1, len(streak)):
                bh_prev = block_heights[j - 1]
                bh_curr = block_heights[j]
                bp_prev = block_positions[j - 1]
                bp_curr = block_positions[j]

                if bh_prev is not None and bh_curr is not None:
                    block_height_distance = abs(bh_curr - bh_prev)
                    self.block_height_distances[block_height_distance] += 1

                    if bh_prev == bh_curr:
                        self.same_block_bets += 1

                        if bp_prev is not None and bp_curr is not None:
                            distance = abs(bp_curr - bp_prev)
                            self.block_pos_distances[distance] += 1

                            if distance == 1:
                                self.consecutive_block_pos_bets += 1

    def update_streak_stats(self, streak_list):
        """Appends new streaks to history and updates all aggregate metrics."""
        self.streak_history.extend(streak_list)

        for streak in streak_list:
            if not streak:
                continue

            current_wins = 0
            current_losses = 0

            self.longest_bet_streak = max(len(streak), self.longest_bet_streak)
            self.base_bet_amounts[streak[0][1]] += 1

            _, _, _, first_win, *_ = streak[0]
            if first_win:
                self.streaks_started_with_win += 1
            else:
                self.streaks_started_with_loss += 1

            _, _, _, last_win, *_ = streak[-1]
            if last_win:
                self.streaks_ended_with_win += 1
            else:
                self.streaks_ended_with_loss += 1

            streak_profit = self.calculate_streak_profit(streak)
            if streak_profit > 0:
                self.streaks_with_profit += 1
                self.total_streak_profit_btc += streak_profit
            elif streak_profit < 0:
                self.streaks_with_loss += 1
                self.total_streak_loss_btc += streak_profit

            for _, received_amount, _, current_win, *_ in streak:
                self.update(current_win, received_amount)

                if current_win:
                    current_wins += 1
                    current_losses = 0
                    self.longest_win_streak = max(current_wins, self.longest_win_streak)
                else:
                    current_losses += 1
                    current_wins = 0
                    self.longest_loss_streak = max(current_losses, self.longest_loss_streak)

        # Pass only the new batch to avoid double-counting on repeated calls
        self._calculate_timestamp_metrics(streak_list)

class PlayerDiceProfile:
    """
    Full gambling profile for a single wallet. Aggregates activity across all
    dice addresses the wallet interacted with, separated by address.
    """
    def __init__(self, wallet_id):
        self.wallet_id = wallet_id

        # Both dicts are keyed by dice address. record_bet / record_streak
        # initialize entries manually (not via defaultdict auto-create) so the
        # correct odds can be fetched from the DB before the first update.
        self.visit_stats = defaultdict(BetResults)
        self.streak_stats = defaultdict(StreakResults)

        self.total_bets_analyzed = 0

        # Other wallet IDs likely belonging to the same user — change addresses
        # found during BFS that WalletExplorer didn't cluster with the primary wallet
        self.other_possible_wallets = []

    @property
    def _active_stats(self):
        """Returns streak_stats if populated, otherwise falls back to visit_stats."""
        return self.streak_stats if self.streak_stats else self.visit_stats

    @property
    def total_win_loss(self):
        return sum(stats.total_win_loss for stats in self._active_stats.values())

    @property
    def total_wins(self):
        return sum(stats.total_wins for stats in self._active_stats.values())

    @property
    def total_losses(self):
        return sum(stats.total_losses for stats in self._active_stats.values())

    @property
    def is_bot_in_bets(self):
        """
        Bot detection based on general bet patterns.

        Returns True if >40% of bets land consecutively in the same block position,
        or >60% land in the same block overall. Returns None if the wallet has
        fewer than 200 bets (not enough data).
        """
        if not self.visit_stats:
            return None

        total_bets = sum(s.total_win_loss for s in self.visit_stats.values())
        total_consecutive = sum(s.consecutive_block_pos_bets for s in self.visit_stats.values())
        total_same_block = sum(s.same_block_bets for s in self.visit_stats.values())

        if total_bets < 200:
            return None

        consecutive_ratio = total_consecutive / total_bets
        same_block_ratio = total_same_block / total_bets

        return consecutive_ratio > 0.4 or same_block_ratio > 0.6

    @property
    def is_bot_in_streaks(self):
        """
        Bot detection based on streak patterns. Same thresholds as is_bot_in_bets
        but the minimum sample size is 50 instead of 200 — streaks are less
        frequent than individual bets so the bar is lower.
        """
        if not self.streak_stats:
            return None

        total_bets = sum(s.total_win_loss for s in self.streak_stats.values())
        total_consecutive = sum(s.consecutive_block_pos_bets for s in self.streak_stats.values())
        total_same_block = sum(s.same_block_bets for s in self.streak_stats.values())

        if total_bets < 50:
            return None

        consecutive_ratio = total_consecutive / total_bets
        same_block_ratio = total_same_block / total_bets

        return consecutive_ratio > 0.4 or same_block_ratio > 0.6

    def record_bet(self, cur, dice_address, is_win, amount, block_height, block_pos):
        """
        Records a single bet into visit_stats.
        On first encounter with a dice address, fetches the odds from the DB
        before initializing the BetResults entry.
        """
        if dice_address not in self.visit_stats:
            row = cur.execute(
                "SELECT chance, mult, less_than FROM dice_chances WHERE address = ?",
                (dice_address,)
            ).fetchone()

            self.visit_stats[dice_address] = BetResults(
                chance=row[0],
                mult=row[1],
                less_than=row[2],
            )

        self.visit_stats[dice_address].update(is_win, amount, block_height, block_pos)

    def record_streak(self, cur, dice_address, streak):
        """
        Records a full streak into streak_stats.
        Same first-encounter DB lookup pattern as record_bet.
        """
        if dice_address not in self.streak_stats:
            row = cur.execute(
                "SELECT chance, mult, less_than FROM dice_chances WHERE address = ?",
                (dice_address,)
            ).fetchone()

            self.streak_stats[dice_address] = StreakResults(
                chance=row[0],
                mult=row[1],
                less_than=row[2],
            )

        self.streak_stats[dice_address].update_streak_stats(streak)

class Strategy(ABC):
    """
    Abstract base class for analysis strategies. Any new strategy must implement
    all four methods below.
    """

    @abstractmethod
    def get_interesting_wallets(self, cur, limit, **kwargs):
        """Queries the DB for target wallets based on strategy-specific criteria."""
        pass

    @abstractmethod
    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """Core analysis engine. Processes blockchain data and populates wallet_profile."""
        pass

    @abstractmethod
    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        """Generates the network graph visualization for this wallet's activity."""
        pass

    @abstractmethod
    def plot_binomial(self, wallet_profile, strategy_name, base_save_path):
        """Generates binomial distribution plots for the analyzed win/loss data."""
        pass