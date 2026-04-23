from __future__ import annotations

import networkx as nx
from datetime import datetime
from dataclasses import dataclass, field
from collections import defaultdict, Counter
from abc import ABC, abstractmethod


BOT_MIN_SAMPLE_SIZE = 50
BOT_CONSECUTIVE_POSITION_RATIO_THRESHOLD = 0.4
BOT_SAME_BLOCK_RATIO_THRESHOLD = 0.6


def _extend_run_length_counter(counter: Counter, current_length: int) -> int:
    if current_length >= 2:
        counter[current_length] -= 1
        if counter[current_length] <= 0:
            del counter[current_length]
        new_length = current_length + 1
    else:
        new_length = 2
    counter[new_length] += 1
    return new_length


@dataclass
class BetResults :

    """
    Tracks the aggregated results for a wallet's bets to a 1dice address.
    Records win/loss wheel_bet_stats, wagered amounts, and overall profit/loss.
    """

    # 1dice parameters
    chance: float = 0.0 # Probability of winning
    mult: float = 0.0   # Payout multiplier on a win
    less_than: int = 0  # Threshold the roll must be less than

    # Streak tracking
    longest_win_streak: int = 0
    longest_loss_streak: int = 0
    total_wins: int = 0
    total_losses: int = 0

    # BTC flow tracking
    btc_wagered: float = 0.0
    total_gain_btc: float = 0.0
    total_loss_btc: float = 0.0

    # Used internally to correctly calculate the longest win/loss streak
    current_wins: int = 0
    current_losses: int = 0

    # Bot/timing metrics for all bets
    consecutive_block_pos_bets: int = 0
    same_block_bets: int = 0
    block_pos_distances: Counter = field(default_factory=Counter)
    block_height_distances: Counter = field(default_factory=Counter)
    same_block_height_run_lengths: Counter = field(default_factory=Counter)
    last_block_pos: int = None
    last_block_height: int = None
    current_same_block_height_run_length: int = 0


    
    @property
    def net_btc_gain(self) :
        """Calculates the net profit/loss in BTC."""
        return self.total_gain_btc - self.total_loss_btc

    @property
    def net_win_loss(self) :
        """Calculates the difference between total wins and total losses."""
        return self.total_wins - self.total_losses

    @property
    def total_win_loss(self) :
        """Calculates the total number of bets placed."""
        return self.total_wins + self.total_losses

    def calculate_longest(self, is_win) :
        """
        Updates the current streak counters and checks if a new
        longest win/loss streak record has been set.
        """

        if is_win :

            self.current_wins += 1
            self.current_losses = 0 # Resets loss streak on a win

            self.longest_win_streak = max(self.current_wins, self.longest_win_streak)

        else :

            self.current_losses += 1
            self.current_wins = 0 # Resets win streak on a loss

            self.longest_loss_streak = max(self.current_losses, self.longest_loss_streak)

    def update(self, is_win, amount, block_height=None, block_pos=None) :
        """
        Processes a single bet outcome, updating wagers, wheel_bet_stats, and financial totals.
        """
        self.btc_wagered += amount

        self.calculate_longest(is_win)

        if is_win :
            self.total_wins += 1
            # Profit is the total payout (amount * multiplier) minus the initial wager
            self.total_gain_btc += (amount * self.mult) - amount

        else :
            self.total_losses += 1
            # Loss is simply the amount wagered
            self.total_loss_btc += amount

        if self.last_block_height is not None and block_height is not None:
            block_height_distance = abs(block_height - self.last_block_height)
            self.block_height_distances[block_height_distance] += 1

            if block_height_distance == 0:
                self.same_block_bets += 1
                self.current_same_block_height_run_length = _extend_run_length_counter(
                    self.same_block_height_run_lengths,
                    self.current_same_block_height_run_length,
                )
            else:
                self.current_same_block_height_run_length = 0

            if (
                self.last_block_pos is not None
                and block_pos is not None
                and self.last_block_height == block_height
            ):
                bp_distance = abs(block_pos - self.last_block_pos)
                self.block_pos_distances[bp_distance] += 1

                if bp_distance == 1:
                    self.consecutive_block_pos_bets += 1
        else:
            self.current_same_block_height_run_length = 0

        self.last_block_height = block_height
        self.last_block_pos = block_pos

@dataclass
class WheelResult:
    """
    Acts as a container linking a blockchain transaction graph to its respective betting results.
    """
    initial_tx: str                     # The starting txid for the wheel
    wheel_graph: nx.MultiDiGraph              # The NetworkX graph representing the wheel

    # Maps a specific dice address (the key) to the player's stats (the value) for this session.
    # Structured as a dictionary so we can keep stats separate if the player switches
    # to a different 1dice address mid-wheel.
    wheel_bet_stats: dict[str, BetResults]

@dataclass
class StreakResults:
    """
    Advanced tracking for betting strategies such as Martingale, Alembert... .
    Analyzes wheel_bet_stats, calculates various metrics (like time between bets),
    and flags potential bot activity based on standard deviation of bet timings.
    """

    # 1dice Parameters
    chance: float | None = 0.0
    mult: float | None = 0.0
    less_than: int | None = 0
    uses_mixed_addresses: bool = False
    address_changes: int = 0

    # Contains the different wheel_bet_stats for this address
    streak_history: list = field(default_factory=list)
    # Collects the initial tx amount for each streak
    base_bet_amounts: list = field(default_factory=Counter)

    # Streak Tracking
    longest_bet_streak: int = 0 # The longest valid betting streak that matches the strategy.
    longest_win_streak: int = 0
    longest_loss_streak: int = 0

    total_wins: int = 0
    total_losses: int = 0

    # BTC flow tracking
    btc_wagered: float = 0.0
    total_gain_btc: float = 0.0
    total_loss_btc: float = 0.0

    # Streak outcome metrics
    streaks_started_with_win: int = 0
    streaks_started_with_loss: int = 0
    streaks_ended_with_win: int = 0 # Streaks that were broken by a win
    streaks_ended_with_loss: int = 0 # by a loss
    streaks_with_profit: int = 0 # Streaks that brought a gain to a user
    streaks_with_loss: int = 0 # Streaks that lost money
    total_streak_profit_btc: float = 0.0
    total_streak_loss_btc: float = 0.0

    # Bot detection metrics
    block_height_distances: Counter = field(default_factory=Counter)
    block_pos_distances: Counter = field(default_factory=Counter)  # distance between consecutive block positions
    same_block_height_run_lengths: Counter = field(default_factory=Counter)
    consecutive_block_pos_bets: int = 0  # bets with distance == 1
    same_block_bets: int = 0    # bets in same block (distance == 0)
    total_streak_seconds: float = 0.0
    measured_streaks: int = 0

    @property
    def net_btc_gain(self) :
        """Calculates overall net profit/loss in BTC across all wheel_bet_stats."""
        return self.total_gain_btc - self.total_loss_btc

    @property
    def net_win_loss(self) :
        """Calculates the net difference between wins and losses."""
        return self.total_wins - self.total_losses

    @property
    def total_win_loss(self) :
        """Calculates the total number of bets across all wheel_bet_stats."""
        return self.total_wins + self.total_losses

    @property
    def avg_streak_duration(self) -> float:
        if self.measured_streaks == 0:
            return 0.0
        return self.total_streak_seconds / self.measured_streaks

    @staticmethod
    def _entry_address(entry):
        return entry[6] if len(entry) > 6 else None

    @staticmethod
    def _entry_mult(entry, default_mult):
        if len(entry) > 7 and entry[7] is not None:
            return entry[7]
        return default_mult

    def update(self, is_win, amount, mult=None) :
        """Updates aggregate wager and profit/loss totals for a single bet."""
        self.btc_wagered += amount
        payout_mult = self.mult if mult is None else mult
        payout_mult = float(payout_mult if payout_mult is not None else 1.0)

        if is_win :
            self.total_wins += 1
            self.total_gain_btc += (amount * payout_mult) - amount
        else:
            self.total_losses += 1
            self.total_loss_btc += amount

    def calculate_streak_profit(self, streak) :
        """
        Calculates the net profit/loss for a specific streak.
        """

        profit = 0.0

        for entry in streak :
            _, amount, _, is_win, *_ = entry
            payout_mult = float(self._entry_mult(entry, self.mult) if self._entry_mult(entry, self.mult) is not None else 1.0)

            if is_win :
                profit += (amount * payout_mult) - amount

            else :
                profit -= amount

        return profit

    def _update_timestamp_metrics(self, streak_list):
        """
        Analyzes only the newly added streaks to determine same-block and
        consecutive block-position patterns without recounting historical data.
        """
        streak_durations = []

        for streak in streak_list:
            current_same_block_height_run_length = 0
            timestamps = [entry[0] for entry in streak]
            block_heights = [entry[4] if len(entry) > 4 else None for entry in streak]
            block_positions = [entry[5] if len(entry) > 5 else None for entry in streak]

            parsed = [datetime.strptime(ts, '%Y-%m-%d %H:%M:%S') for ts in timestamps]

            duration = (parsed[-1] - parsed[0]).total_seconds()
            streak_durations.append(duration)

            for j in range(1, len(streak)):

                bh_prev = block_heights[j - 1]
                bh_curr = block_heights[j]
                bp_prev = block_positions[j - 1]
                bp_curr = block_positions[j]

                if bh_prev is not None and bh_curr is not None:
                    block_height_distance = abs(bh_curr - bh_prev)
                    self.block_height_distances[block_height_distance] += 1

                    if block_height_distance == 0:
                        self.same_block_bets += 1
                        current_same_block_height_run_length = _extend_run_length_counter(
                            self.same_block_height_run_lengths,
                            current_same_block_height_run_length,
                        )
                    else:
                        current_same_block_height_run_length = 0

                    if bh_prev == bh_curr:
                        if bp_prev is not None and bp_curr is not None:
                            distance = abs(bp_curr - bp_prev)
                            self.block_pos_distances[distance] += 1

                            if distance == 1:
                                self.consecutive_block_pos_bets += 1
                else:
                    current_same_block_height_run_length = 0

        if streak_durations:
            total_duration = self.total_streak_seconds + sum(streak_durations)
            self.measured_streaks += len(streak_durations)
            self.total_streak_seconds = total_duration

    def update_streak_stats(self, streak_list):
        """
        Processes a list of new wheel_bet_stats, updating all historical records, counts,
        financials, and triggering at the end the timestamp metrics calculations.
        """
        self.streak_history.extend(streak_list)

        for streak in streak_list:
            current_wins = 0
            current_losses = 0

            addresses = [self._entry_address(entry) for entry in streak]
            self.address_changes += sum(
                1 for prev_address, curr_address in zip(addresses, addresses[1:])
                if prev_address is not None and curr_address is not None and prev_address != curr_address
            )

            # Finds the longest consecutive sequence of bets
            self.longest_bet_streak = max(len(streak), self.longest_bet_streak)

            # Record the initial bet amount of the streak
            self.base_bet_amounts[streak[0][1]] += 1

            _, _, _, first_win, *_ = streak[0]
            if first_win:
                self.streaks_started_with_win += 1
            else:
                self.streaks_started_with_loss += 1

            # Gets the final bet in the streak to see if the session ended on a win/loss
            last_bet = streak[-1]
            _, _, _, last_win, *_ = last_bet
            if last_win :
                self.streaks_ended_with_win += 1
            else :
                self.streaks_ended_with_loss += 1

            # Determine if the streak was profitable
            streak_profit = self.calculate_streak_profit(streak)
            if streak_profit > 0 :
                self.streaks_with_profit += 1
                self.total_streak_profit_btc += streak_profit
            elif streak_profit < 0:
                self.streaks_with_loss += 1
                self.total_streak_loss_btc += streak_profit

            # Process individual bets within the streak
            for entry in streak :
                _, received_amount, _, current_win, *_ = entry
                self.update(current_win, received_amount, mult=self._entry_mult(entry, self.mult))

                # Update consecutive win/loss stats
                if current_win :
                    current_wins += 1
                    current_losses = 0
                    self.longest_win_streak = max(current_wins, self.longest_win_streak)

                else :
                    current_losses += 1
                    current_wins = 0
                    self.longest_loss_streak = max(current_losses, self.longest_loss_streak)

        # Update timestamp metrics only for the newly added streaks.
        self._update_timestamp_metrics(streak_list)

class PlayerDiceProfile:
    """
    Acts as the profile for a single player (identified by their wallet_id).
    It aggregates all their gambling activity, separating the data by the specific
    dice game addresses they interacted with.
    """
    def __init__(self, wallet_id):
        self.wallet_id = wallet_id

        # Dictionaries mapping a dice address (str) to its respective stats object.
        # Note: Even though these use defaultdict, the record_* methods manually
        # check for key existence to fetch the proper game rules from the DB first.
        self.visit_stats = defaultdict(BetResults)
        self.streak_stats = defaultdict(StreakResults)

        self.total_bets_analyzed = 0
        # Stores a list of wheels found for this player
        self.wheels: list[WheelResult] = []

        # Tracks other wallet IDs that likely belong to the same user, but missed by WalletExplorer
        # (e.g., change addresses discovered during the BFS traversal)
        self.other_possible_wallets = []

    @property
    def _active_stats(self) :
        """
        Helper property to determine which dataset to aggregate.
        Defaults to streak_stats if available, otherwise falls back to visit_stats.
        """
        return self.streak_stats if self.streak_stats else self.visit_stats

    @property
    def strategy_stats(self):
        """
        Returns only confirmed strategy detections for the wallet.

        Unlike ``_active_stats``, this never falls back to ``visit_stats``,
        so global strategy summaries can exclude wallets that were analyzed but
        did not produce any matching streaks.
        """
        return self.streak_stats

    @property
    def total_win_loss(self) :
        # Sums the total number of bets placed across all games the player played
        return sum(stats.total_win_loss for stats in self._active_stats.values())

    @property
    def total_wins(self) :
        # Sums the total winning bets across all games
        return sum(stats.total_wins for stats in self._active_stats.values())

    @property
    def total_losses(self) :
        # Sums the total losing bets across all games
        return sum(stats.total_losses for stats in self._active_stats.values())

    @property
    def is_bot(self):
        """
        Determines if this wallet exhibits bot-like behavior based on
        block position data aggregated across all addresses and streaks.
        """
        return bool(self.is_bot_in_bets or self.is_bot_in_streaks)

    @property
    def is_bot_in_bets(self):
        if not self.visit_stats:
            return None

        total_bets = sum(s.total_win_loss for s in self.visit_stats.values())
        total_consecutive = sum(s.consecutive_block_pos_bets for s in self.visit_stats.values())
        total_same_block = sum(s.same_block_bets for s in self.visit_stats.values())

        if total_bets < BOT_MIN_SAMPLE_SIZE:
            return None

        consecutive_ratio = total_consecutive / total_bets
        same_block_ratio = total_same_block / total_bets
        return (
            consecutive_ratio > BOT_CONSECUTIVE_POSITION_RATIO_THRESHOLD
            or same_block_ratio > BOT_SAME_BLOCK_RATIO_THRESHOLD
        )

    @property
    def is_bot_in_streaks(self):
        if not self.streak_stats:
            return None

        total_bets = sum(s.total_win_loss for s in self.streak_stats.values())
        total_consecutive = sum(s.consecutive_block_pos_bets for s in self.streak_stats.values())
        total_same_block = sum(s.same_block_bets for s in self.streak_stats.values())

        if total_bets < BOT_MIN_SAMPLE_SIZE:
            return None

        consecutive_ratio = total_consecutive / total_bets
        same_block_ratio = total_same_block / total_bets
        return (
            consecutive_ratio > BOT_CONSECUTIVE_POSITION_RATIO_THRESHOLD
            or same_block_ratio > BOT_SAME_BLOCK_RATIO_THRESHOLD
        )

    # general totals — always from visit_stats regardless of strategy
    @property
    def general_total_win_loss(self):
        return sum(stats.total_win_loss for stats in self.visit_stats.values())

    @property
    def general_total_wins(self):
        return sum(stats.total_wins for stats in self.visit_stats.values())

    @property
    def general_total_losses(self):
        return sum(stats.total_losses for stats in self.visit_stats.values())

    def record_bet(self, cur, dice_address, is_win, amount, block_height=None, block_pos=None):
        """
        Logs a single bet into the player's visit_stats.
        If the player is interacting with a new dice_address for the first time,
        it queries the DB for that specific game's odds before recording the bet.
        """
        stats = self._get_or_create_bet_results(cur, self.visit_stats, dice_address)
        stats.update(is_win, amount, block_height, block_pos)

    def _get_or_create_bet_results(self, cur, stats_map, dice_address):
        if dice_address not in stats_map:
            row = cur.execute(
                "SELECT chance, mult, less_than FROM dice_chances WHERE address = ?",
                (dice_address,)
            ).fetchone()

            stats_map[dice_address] = BetResults(
                chance=row[0],
                mult=row[1],
                less_than=row[2],
            )

        return stats_map[dice_address]

    def record_streak(self, cur, dice_address, streak, metadata=None):
        """
        Logs an entire sequence of valid wheel_bet_stats into the player's streak_stats.
        Similar to record_bet, it initializes the 1dice data from the DB on the first encounter.
        """
        if dice_address not in self.streak_stats:
            if metadata is not None:
                self.streak_stats[dice_address] = StreakResults(
                    chance=metadata.get('chance'),
                    mult=metadata.get('mult'),
                    less_than=metadata.get('less_than'),
                    uses_mixed_addresses=metadata.get('uses_mixed_addresses', False),
                )
            else:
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
    Abstract Base Class defining the required interface for any analysis strategy.
    This enforces a strict contract: any new strategy added to the codebase MUST implement
    these methods.
    """

    uses_mixed_address_sequences = False
    mixed_sequence_label = "mixed_addresses"

    def _get_ranked_wallets(self, cur, limit, address_list=None, offset=0):
        """
        Ranks wallets directly from the DB using filteredDice-enriched address
        links in satoshi_addresses instead of relying on the cached
        top_player_wallets table.
        """
        offset = max(int(offset or 0), 0)
        limit_clause = ""
        params = []
        if limit is not None:
            limit = int(limit)
            if limit <= 0:
                return []
            limit_clause = "LIMIT ? OFFSET ?"
            params.extend([limit, offset])
        elif offset:
            limit_clause = "LIMIT -1 OFFSET ?"
            params.append(offset)

        if address_list:
            placeholders = ",".join("?" for _ in address_list)
            cur.execute(
                f"""
                SELECT st.received_from AS wallet_id
                FROM satoshi_tx_received st
                JOIN satoshi_addresses sa ON st.txid = sa.txid
                WHERE st.received_from IS NOT NULL
                  AND sa.address IN ({placeholders})
                GROUP BY st.received_from
                ORDER BY COUNT(*) DESC, st.received_from ASC
                {limit_clause}
                """,
                (*address_list, *params),
            )
        else:
            cur.execute(
                f"""
                SELECT received_from AS wallet_id
                FROM satoshi_tx_received
                WHERE received_from IS NOT NULL
                GROUP BY received_from
                ORDER BY COUNT(*) DESC, received_from ASC
                {limit_clause}
                """,
                tuple(params),
            )

        return [row[0] for row in cur.fetchall()]

    @abstractmethod
    def get_interesting_wallets(self, cur, limit, **kwargs) :
        """Queries the database to find target wallets to analyze based on strategy-specific criteria."""
        pass

    @abstractmethod
    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs) :
        """The core engine of the strategy. Processes the blockchain data and populates the wallet_profile."""
        pass

    @abstractmethod
    def create_graph(self, wallet_profile, strategy_name, base_save_path) :
        """Generates the visual network representation (e.g., NetworkX to HTML) of the player's behavior."""
        pass

    @abstractmethod
    def plot_binomial(self, wallet_profile, strategy_name, base_save_path) :
        """Generates statistical plots (like binomial distributions of win/loss wheel_bet_stats) for the analyzed data."""
        pass
