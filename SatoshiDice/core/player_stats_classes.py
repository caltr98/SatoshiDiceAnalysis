from __future__ import annotations

import networkx as nx
from datetime import datetime
from dataclasses import dataclass, field
from collections import defaultdict, Counter
from abc import ABC, abstractmethod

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

    # Bot detection metrics (mirrors StreakResults)
    consecutive_block_pos_bets: int = 0 # bets with distance == 1 within the same block
    same_block_bets: int = 0 # bets in same block (distance == 0)
    block_pos_distances: Counter = field(default_factory=Counter) # Counter to keep track of bet distances within the same block
    block_height_distances: Counter = field(default_factory=Counter) # Counter to keep track of block distances
    # As there is no list like StreakResults, internal counters are needed
    last_block_pos: int = None
    last_block_height: int = None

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

        if is_win:
            self.current_wins += 1
            self.current_losses = 0 # Resets loss streak on a win

            self.longest_win_streak = max(self.current_wins, self.longest_win_streak)

        else:
            self.current_losses += 1
            self.current_wins = 0 # Resets win streak on a loss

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

        # Bot detection
        # Checks that all values are not null
        if all(v is not None for v in (self.last_block_height, self.last_block_pos, block_height, block_pos)):
            block_height_distance = abs(block_height - self.last_block_height)
            self.block_height_distances[block_height_distance] += 1

            #If same block height, then check block position
            if self.last_block_height == block_height:
                self.same_block_bets += 1
                bp_distance = abs(block_pos - self.last_block_pos)
                self.block_pos_distances[bp_distance] += 1

                # Check if the tx are one after another
                if abs(block_pos - self.last_block_pos) == 1:
                    self.consecutive_block_pos_bets += 1

        # Updates internal variables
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
    chance: float = 0.0
    mult: float = 0.0
    less_than: int = 0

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
    streaks_started_with_win: int = 0 # Streaks that were started by a win
    streaks_started_with_loss: int = 0 # Started by a loss
    streaks_ended_with_win: int = 0 # Streaks that were broken by a win
    streaks_ended_with_loss: int = 0 # Broken by a loss
    streaks_with_profit: int = 0 # Streaks that brought a gain to a user
    streaks_with_loss: int = 0 # Streaks that lost money

    # Bot detection metrics
    block_height_distances: Counter = field(default_factory=Counter)
    block_pos_distances: Counter = field(default_factory=Counter)  # distance between consecutive block positions
    consecutive_block_pos_bets: int = 0  # bets with distance == 1 within the same block
    same_block_bets: int = 0    # bets in same block (distance == 0)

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

    def update(self, is_win, amount) :
        """Updates aggregate wager and profit/loss totals for a single bet."""
        self.btc_wagered += amount

        if is_win :
            self.total_wins += 1
            self.total_gain_btc += (amount * self.mult) - amount
        else:
            self.total_losses += 1
            self.total_loss_btc += amount

    def _calculate_streak_profit(self, streak) :
        """
        Calculates the net profit/loss for a specific streak.
        """

        profit = 0.0

        for _, amount, _, is_win, *_ in streak:
            if is_win:
                profit += (amount * self.mult) - amount

            else:
                profit -= amount

        return profit

    def _calculate_timestamp_metrics(self):
        """
        Analyzes the block position of bets within streaks to determine behavioral patterns.
        Uses block_height and block_pos stored in the streak tuples to accurately detect
        same-block bets and consecutive block position bets.
        """
        streak_durations = []

        for streak in self.streak_history:

            timestamps = [entry[0] for entry in streak]
            txids = [entry[2] for entry in streak]
            block_heights = [entry[4] if len(entry) > 4 else None for entry in streak]
            block_positions = [entry[5] if len(entry) > 5 else None for entry in streak]

            parsed = [datetime.strptime(ts, '%Y-%m-%d %H:%M:%S') for ts in timestamps]

            duration = (parsed[-1] - parsed[0]).total_seconds()
            streak_durations.append(duration)

            for j in range(1, len(txids)):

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

        if streak_durations:
            self.avg_streak_duration = sum(streak_durations) / len(streak_durations)

    def update_streak_stats(self, streak_list):
        """
        Processes a list of new wheel_bet_stats, updating all historical records, counts,
        financials, and triggering at the end the timestamp metrics calculations.
        """
        self.streak_history.extend(streak_list)

        current_wins = 0
        current_losses = 0

        for streak in streak_list:
            # Finds the longest consecutive sequence of bets
            self.longest_bet_streak = max(len(streak), self.longest_bet_streak)

            # Record the initial bet amount of the streak
            self.base_bet_amounts[streak[0][1]] += 1

            first_bet = streak[0]
            _, _, _, first_win, *_ = first_bet
            if first_win :
                self.streaks_started_with_win += 1
            else :
                self.streaks_started_with_loss += 1

            # Gets the final bet in the streak to see if the session ended on a win/loss
            last_bet = streak[-1]
            _, _, _, last_win, *_ = last_bet
            if last_win :
                self.streaks_ended_with_win += 1
            else :
                self.streaks_ended_with_loss += 1

            # Determine if the streak was profitable
            streak_profit = self._calculate_streak_profit(streak)
            if streak_profit > 0 :
                self.streaks_with_profit += 1
            else :
                self.streaks_with_loss += 1

            # Process individual bets within the streak
            for _, received_amount, _, current_win, *_ in streak :
                self.update(current_win, received_amount)

                # Update consecutive win/loss stats
                if current_win :
                    current_wins += 1
                    current_losses = 0
                    self.longest_win_streak = max(current_wins, self.longest_win_streak)

                else :
                    current_losses += 1
                    current_wins = 0
                    self.longest_loss_streak = max(current_losses, self.longest_loss_streak)

        # After all wheel_bet_stats are processed, calculate the timing metrics
        self._calculate_timestamp_metrics()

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
    def is_bot_in_bets(self):
        """
        Detects bot-like betting behavior based on general bet statistics.

        Bots tend to place bets in predictable patterns — either consecutively
        in the same block positions or repeatedly on the same block. This method
        flags users whose betting patterns exceed human-like randomness thresholds.

        Returns:
            bool: True if bot-like behavior is detected, False otherwise.
        """
        if not self.visit_stats:
            return False

        # Aggregate bet metrics across all visits
        total_bets = sum(s.total_win_loss for s in self.visit_stats.values())
        total_consecutive = sum(s.consecutive_block_pos_bets for s in self.visit_stats.values())
        total_same_block = sum(s.same_block_bets for s in self.visit_stats.values())

        # Require a minimum sample size to avoid false positives on low activity
        if total_bets < 500:
            return False

        # Calculate the proportion of suspicious bet patterns
        consecutive_ratio = total_consecutive / total_bets
        same_block_ratio = total_same_block / total_bets

        # Flag as bot if either pattern exceeds its threshold:
        #   - >40% of bets placed consecutively in the same block position
        #   - >60% of bets placed on the same block overall
        return consecutive_ratio > 0.4 or same_block_ratio > 0.6

    @property
    def is_bot_in_streaks(self):
        """
        Detects bot-like betting behavior based on streak statistics.

        mirrors is_bot_in_bets but operates on streak data rather than visit data,
        with a lower minimum sample threshold (50 vs 500) since streaks are less
        frequent than individual visits.

        Returns:
            bool: True if bot-like behavior is detected, False otherwise.
        """
        if not self.streak_stats:
            return False

        # Aggregate bet metrics across all streaks
        total_bets = sum(s.total_win_loss for s in self.streak_stats.values())
        total_consecutive = sum(s.consecutive_block_pos_bets for s in self.streak_stats.values())
        total_same_block = sum(s.same_block_bets for s in self.streak_stats.values())

        # Lower minimum threshold than visit stats — streaks are less frequent
        if total_bets < 50:
            return False

        # Calculate the proportion of suspicious bet patterns
        consecutive_ratio = total_consecutive / total_bets
        same_block_ratio = total_same_block / total_bets

        # Flag as bot if either pattern exceeds its threshold:
        #   - >40% of bets placed consecutively in the same block position
        #   - >60% of bets placed on the same block overall
        return consecutive_ratio > 0.4 or same_block_ratio > 0.6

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

    def record_bet(self, cur, dice_address, is_win, amount, block_height, block_pos):
        """
        Logs a single bet into the player's visit_stats.
        If the player is interacting with a new dice_address for the first time,
        it queries the DB for that specific game's odds before recording the bet.
        """
        if dice_address not in self.visit_stats:
            # Fetches the 1dice information from the db
            row = cur.execute(
                "SELECT chance, mult, less_than FROM dice_chances WHERE address = ?",
                (dice_address,)
            ).fetchone()

            # Initialize the tracker for this specific address with the correct data
            self.visit_stats[dice_address] = BetResults(
                chance=row[0],
                mult=row[1],
                less_than=row[2],
            )

        # Apply the bet outcome to the respective game's tracker
        self.visit_stats[dice_address].update(is_win, amount, block_height, block_pos)

    def record_streak(self, cur, dice_address, streak):
        """
        Logs an entire sequence of valid wheel_bet_stats into the player's streak_stats.
        Similar to record_bet, it initializes the 1dice data from the DB on the first encounter.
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
    Abstract Base Class defining the required interface for any analysis strategy.
    This enforces a strict contract: any new strategy added to the codebase MUST implement
    these methods.
    """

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