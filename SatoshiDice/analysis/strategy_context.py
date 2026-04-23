import csv
import os
import sqlite3
import sys
try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - optional dependency
    tqdm = None

# core
from SatoshiDice.core import PlayerDiceProfile, HelperInterface, SatoshiDiceLogic


LOW_LEVEL_PLOT_BASENAMES = (
    'bot_vs_human',
    '{strategy_name}_bot_detection_overview',
    '{strategy_name}_bot_human_heatmap',
    '{strategy_name}_block_pos_distances',
    '{strategy_name}_block_height_distances',
    '{strategy_name}_block_height_distance_cumulative_thresholds',
    '{strategy_name}_block_height_zero_run_lengths',
    '{strategy_name}_block_height_zero_run_length_cumulative_thresholds',
)

class SatoshiDiceAnalyzer:
    """
    The main context class. It glues together the database connection,
    the specific analysis strategy (e.g., WheelPatternFinder), and the
    cryptographic verification logic. It manages the batch execution of
    wallet analysis and handles all global data aggregation and exporting.
    """

    def __init__(self, db_name, strategy, base_save_path, secret_key_path=None, filtered_dice_path="filteredDice.txt"):
        # Open a persistent SQLite connection for all DB queries in this session
        self.conn = sqlite3.connect(db_name)
        self.cur = self.conn.cursor()
        self.strategy = strategy
        self.base_save_path = base_save_path

        # Helpers for processing raw TXs and verifying bet hashes
        self.satoshi_helper = HelperInterface(db_name, filtered_dice_path, api_fallback=False)
        self.secret_key_helper = SatoshiDiceLogic(db_name, secret_key_path, filtered_dice_path)

        # Central storage for all completed analyses, mapped by wallet_id
        self.wallet_profiles = {}

    @property
    def strategy(self):
        return self._strategy

    @strategy.setter
    def strategy(self, strategy):
        """
        Allows swapping strategies at runtime.
        Clears the cached wallet profiles when a new strategy is set
        to prevent mixing metrics from different analytical models.
        """
        self._strategy = strategy
        self.wallet_profiles = {}

    @property
    def _output_dir(self):
        # Build a strategy-specific output path under the global results folder
        return os.path.join('Analysis_Results', 'Global_Results', self._strategy.__class__.__name__)

    def _remove_low_level_plot_outputs(self):
        strategy_name = self._strategy.__class__.__name__
        for template in LOW_LEVEL_PLOT_BASENAMES:
            base_name = template.format(strategy_name=strategy_name)
            for suffix in ('.html', '.pdf'):
                path = os.path.join(self._output_dir, f'{base_name}{suffix}')
                if os.path.exists(path):
                    os.remove(path)

    def fill_player_profile(self, limit=50, **kwargs):
        """
        Batch analysis runner. Queries the database for the top targets,
        runs the current strategy over them, and generates individual plots.
        """
        # Ask the current strategy which wallets it wants to analyze
        wallet_ids = self._strategy.get_interesting_wallets(self.cur, limit, **kwargs)
        address_list = kwargs.get('address_list', [None])
        generate_plots = kwargs.get('generate_plots', True)
        show_progress = kwargs.get('show_progress', True)

        # Reset counters so they don't carry over from a previous run
        self.secret_key_helper.reset_internal_counters()

        iterator = wallet_ids
        if show_progress and tqdm is not None:
            iterator = tqdm(
                wallet_ids,
                desc=f"Analyzing {self._strategy.__class__.__name__}",
                unit="wallet",
                dynamic_ncols=True,
                file=sys.stdout,
                disable=False,
            )

        for wallet_id in iterator:
            wallet_profile = PlayerDiceProfile(wallet_id)

            if getattr(self._strategy, 'uses_mixed_address_sequences', False):
                self._strategy.analyze(
                    wallet_profile,
                    self.cur,
                    self.secret_key_helper,
                    dice_address=None,
                    address_list=list(address_list) if address_list != [None] else None,
                    **kwargs,
                )
            else:
                # Run the strategy for every dice address (or once with None if no list provided)
                for address in address_list:
                    self._strategy.analyze(wallet_profile, self.cur, self.secret_key_helper, dice_address=address, **kwargs)

            # Skip saving if the strategy found no valid bets for this wallet
            if not wallet_profile.visit_stats and not wallet_profile.streak_stats:
                continue

            # Save the successful profile and trigger the strategy's per-wallet visual exports
            self.wallet_profiles[wallet_id] = wallet_profile
            if generate_plots:
                self._strategy.plot_binomial(wallet_profile, self._strategy.__class__.__name__, self.base_save_path)
                self._strategy.create_graph(wallet_profile, self._strategy.__class__.__name__, self.base_save_path)

        return self.wallet_profiles

    def fill_one_profile(self, target_wallet, **kwargs):
        """Targeted runner for investigating a single wallet."""
        wallet_profile = PlayerDiceProfile(target_wallet)

        self._strategy.analyze(wallet_profile, self.cur, self.secret_key_helper, **kwargs)
        self._strategy.create_graph(wallet_profile, self.base_save_path)

        return wallet_profile

    def compare_winrate_vs_strategy(self, address_list=None):
        """
        Compares each wallet's overall win rate (all bets) against its
        strategy-specific win rate (streak bets only), then plots the result.
        """
        from PlotFunctions import plot_winrate_vs_strategy

        # Build a map of (wallet_id, address) -> overall win rate from visit_stats
        general_winrates = {}
        for wallet_id, profile in self.wallet_profiles.items():
            for address, stats in profile.visit_stats.items():
                if stats.total_win_loss > 0:
                    general_winrates[(wallet_id, address)] = stats.total_wins / stats.total_win_loss

        # Build the same map using strategy-filtered bets from streak_stats
        strategy_winrates = {}
        for wallet_id, profile in self.wallet_profiles.items():
            for address, stats in profile.streak_stats.items():
                if stats.total_win_loss > 0:
                    strategy_winrates[(wallet_id, address)] = stats.total_wins / stats.total_win_loss

        if address_list is None:
            address_list = sorted({address for _, address in strategy_winrates.keys()})

        output_dir = os.path.join(rf'Analysis_Results\Strategy_Comparison', self._strategy.__class__.__name__)
        plot_winrate_vs_strategy(
            general_winrates,
            strategy_winrates,
            self._strategy.__class__.__name__,
            address_list,
            output_dir
        )

    # --- Global Data Aggregation Methods ---
    # Each method below delegates to a PlotFunctions helper, passing the full
    # wallet_profiles dict and strategy name so plots are consistently labeled.

    def create_global_streak_length_histogram(self):
        """Aggregates streak lengths across all analyzed wallets."""
        from PlotFunctions import plot_streak_length_histogram

        plot_streak_length_histogram(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_global_base_bet_amount_histogram(self):
        """Aggregates initial wager amounts to show the most common starting bets globally."""
        from PlotFunctions import plot_base_bet_amount_histogram

        plot_base_bet_amount_histogram(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_avg_streak_profit_loss_graph(self):
        """Plots the average profitable vs losing streak yield across all analyzed wallets."""
        from PlotFunctions import plot_global_avg_streak_profit_loss

        plot_global_avg_streak_profit_loss(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_avg_streak_profit_loss_boxplot(self):
        """Plots the profitable and losing streak distributions as a boxplot."""
        from PlotFunctions import plot_streak_gain_boxplot

        plot_streak_gain_boxplot(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_streaks_outcome_histogram(self):
        """Plots how many streak_stats entries ended with a win vs. a loss on the final bet."""
        from PlotFunctions import plot_streaks_outcome_summary

        plot_streaks_outcome_summary(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_bot_wallets_histogram(self):
        """Plots how many wallets were flagged as automated bots vs. human players."""
        from PlotFunctions import create_bot_or_human_histogram

        create_bot_or_human_histogram(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_bot_detection_overview(self):
        """Shows wallets flagged in the full-bet stream, strategy-bet stream, or both."""
        from PlotFunctions import plot_bot_detection_overview

        plot_bot_detection_overview(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_bot_human_heatmap(self):
        """Generates a 3x3 heatmap comparing full-bet and strategy-bet classifications."""
        from PlotFunctions import plot_bot_human_heatmap

        plot_bot_human_heatmap(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_consecutive_block_pos_histogram(self):
        """Histogram of within-block ordering gaps between consecutive bets."""
        from PlotFunctions import plot_consecutive_block_pos_histogram

        plot_consecutive_block_pos_histogram(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_block_height_distance_histogram(self):
        """Histogram of inter-block gaps between consecutive bets."""
        from PlotFunctions import plot_block_height_distance_histogram

        plot_block_height_distance_histogram(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_block_height_distance_cumulative_thresholds(self):
        """Cumulative thresholds for inter-block gaps between consecutive bets."""
        from PlotFunctions import plot_block_height_distance_cumulative_thresholds

        plot_block_height_distance_cumulative_thresholds(
            self.wallet_profiles,
            self._strategy.__class__.__name__,
            self._output_dir,
        )

    def create_same_block_height_run_length_histogram(self):
        """Histogram of same-block-height run lengths across all bets and detected streak bets."""
        from PlotFunctions import plot_same_block_height_run_length_histogram

        plot_same_block_height_run_length_histogram(
            self.wallet_profiles,
            self._strategy.__class__.__name__,
            self._output_dir,
        )

    def create_same_block_height_run_length_cumulative_thresholds(self):
        """Cumulative thresholds for same-block-height run lengths across all bets and detected streak bets."""
        from PlotFunctions import plot_same_block_height_run_length_cumulative_thresholds

        plot_same_block_height_run_length_cumulative_thresholds(
            self.wallet_profiles,
            self._strategy.__class__.__name__,
            self._output_dir,
        )

    def create_address_change_histogram(self):
        """Histogram of per-wallet address changes observed within detected strategy streaks."""
        from PlotFunctions import plot_address_change_histogram

        plot_address_change_histogram(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_address_change_bot_heatmap(self):
        """Heatmap comparing per-wallet address changes against the aggregate bot flag."""
        from PlotFunctions import plot_address_change_bot_heatmap

        plot_address_change_bot_heatmap(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def _build_wallet_profit_leaderboard_rows(self):
        rows = []
        for wallet_id, profile in self.wallet_profiles.items():
            total_streaks = sum(
                stats.streaks_ended_with_win + stats.streaks_ended_with_loss
                for stats in profile._active_stats.values()
                if hasattr(stats, 'streak_history')
            )
            if total_streaks <= 0:
                continue

            rows.append({
                'Wallet ID': wallet_id,
                'Net BTC': sum(stats.net_btc_gain for stats in profile._active_stats.values()),
                'BTC Wagered': sum(stats.btc_wagered for stats in profile._active_stats.values()),
                'BTC Gained': sum(stats.total_gain_btc for stats in profile._active_stats.values()),
                'Strategy Total Bets': sum(stats.total_win_loss for stats in profile._active_stats.values()),
                'Total Streaks': total_streaks,
            })

        rows.sort(
            key=lambda row: (
                -row['Net BTC'],
                -row['BTC Wagered'],
                -row['Strategy Total Bets'],
                row['Wallet ID'],
            )
        )
        return [
            {
                'Rank': index,
                **row,
            }
            for index, row in enumerate(rows, start=1)
        ]

    def create_wallet_profit_leaderboard(self, top_n=50):
        """Table leaderboard of wallets with detected streaks, ranked by total net BTC."""
        from PlotFunctions import plot_wallet_profit_leaderboard_from_rows

        rows = self._build_wallet_profit_leaderboard_rows()
        plot_wallet_profit_leaderboard_from_rows(
            rows[:max(int(top_n), 0)],
            self._strategy.__class__.__name__,
            self._output_dir,
            total_rows=len(rows),
        )

    def create_wallet_winrates_histogram(self):
        """Plots the distribution of per-wallet win rates across the entire analyzed set."""
        from PlotFunctions import plot_wallet_winrates

        plot_wallet_winrates(self.wallet_profiles, self._strategy.__class__.__name__, self._output_dir)

    def create_fee_histogram(self):
        """Plots the distribution of transaction fees for bets whose hash matched vs. mismatched."""
        from PlotFunctions import plot_fee_match_mismatch_histogram

        plot_fee_match_mismatch_histogram(self.secret_key_helper.match_fees, self.secret_key_helper.mismatch_fees,
                                          self._strategy.__class__.__name__, self._output_dir)

    def create_days_back_to_fix_histogram(self):
        """Plots how many days back the algorithm had to search to find the correct secret key."""
        from PlotFunctions import plot_days_back_to_fix_histogram

        plot_days_back_to_fix_histogram(self.secret_key_helper.days_back_to_fix, self._strategy.__class__.__name__,
                                        self._output_dir)

    def export_results(self, filename_prefix='strategy_stats'):
        """
        Aggregates metrics from all wallet profiles and writes two output files:
          - A .txt summary with global totals and rates.
          - A detailed .csv with one row per (wallet, address) pair.
        Wallets with fewer than 50 strategy bets are skipped to avoid
        statistically insignificant noise in the aggregate figures.
        """
        strategy_name = self._strategy.__class__.__name__

        # --- Initialise global accumulators ---
        global_total_bets_analyzed = sum(profile.total_bets_analyzed for profile in self.wallet_profiles.values())
        global_strategy_bets = 0
        global_total_wins = 0
        global_total_losses = 0
        global_total_wagered = 0.0
        global_net_btc = 0.0
        global_total_streaks = 0
        global_streaks_profit = 0
        global_streaks_loss = 0
        global_streaks_started_win = 0
        global_streaks_started_loss = 0
        global_streaks_ended_win = 0
        global_streaks_ended_loss = 0
        global_skipped_count = 0

        # Overall (non-strategy-filtered) win rate across all visit_stats
        global_general_wins = sum(
            stats.total_wins
            for profile in self.wallet_profiles.values()
            for stats in profile.visit_stats.values()
        )
        global_general_bets = sum(
            stats.total_win_loss
            for profile in self.wallet_profiles.values()
            for stats in profile.visit_stats.values()
        )
        global_general_win_rate = global_general_wins / global_general_bets if global_general_bets > 0 else 0.0
        global_address_changes = 0

        for wallet_id, profile in self.wallet_profiles.items():
            total_bets = sum(stats.total_win_loss for stats in profile._active_stats.values())

        # --- Build per-wallet rows for the CSV ---
        wallet_data = []

        for wallet_id, profile in self.wallet_profiles.items():

            for dice_address, stats in profile._active_stats.items():

                total_bets = stats.total_win_loss

                # Guard against zero-bet entries that slipped through
                if total_bets == 0:
                    continue

                wins = stats.total_wins
                losses = stats.total_losses
                win_rate = wins / total_bets
                net_btc = stats.net_btc_gain
                is_mixed = getattr(stats, 'uses_mixed_addresses', False)

                # Look up the unfiltered (general) stats for the same address for comparison
                if is_mixed:
                    general_total_bets = sum(general_stats.total_win_loss for general_stats in profile.visit_stats.values())
                    general_total_wins = sum(general_stats.total_wins for general_stats in profile.visit_stats.values())
                    general_win_rate = (
                        general_total_wins / general_total_bets
                    ) if general_total_bets > 0 else 'N/A'
                else:
                    general_stats = profile.visit_stats.get(dice_address)
                    general_win_rate = (
                        general_stats.total_wins / general_stats.total_win_loss
                    ) if general_stats and general_stats.total_win_loss > 0 else 'N/A'
                    general_total_bets = general_stats.total_win_loss if general_stats else 'N/A'

                # Streak-specific fields — only available when the stats object has streak_history
                has_streaks = hasattr(stats, 'streak_history')
                total_streaks    = (stats.streaks_ended_with_win + stats.streaks_ended_with_loss) if has_streaks else 'N/A'
                streaks_profit   = stats.streaks_with_profit        if has_streaks else 'N/A'
                streaks_loss     = stats.streaks_with_loss          if has_streaks else 'N/A'
                streaks_started_win  = stats.streaks_started_with_win   if has_streaks else 'N/A'
                streaks_started_loss = stats.streaks_started_with_loss  if has_streaks else 'N/A'
                streaks_ended_win  = stats.streaks_ended_with_win   if has_streaks else 'N/A'
                streaks_ended_loss = stats.streaks_ended_with_loss  if has_streaks else 'N/A'
                longest_streak   = stats.longest_bet_streak         if has_streaks else 'N/A'
                avg_streak = (
                    sum(len(s) for s in stats.streak_history) / len(stats.streak_history)
                ) if has_streaks and stats.streak_history else 'N/A'
                address_changes = getattr(stats, 'address_changes', 0) if has_streaks else 'N/A'
                same_block = stats.same_block_bets  if has_streaks else 'N/A'

                # Accumulate into global totals
                global_strategy_bets  += total_bets
                global_total_wins     += wins
                global_total_losses   += losses
                global_total_wagered  += stats.btc_wagered
                global_net_btc        += net_btc

                if has_streaks:
                    global_total_streaks     += total_streaks    if isinstance(total_streaks,    int) else 0
                    global_streaks_profit    += streaks_profit   if isinstance(streaks_profit,   int) else 0
                    global_streaks_loss      += streaks_loss     if isinstance(streaks_loss,     int) else 0
                    global_streaks_started_win += streaks_started_win if isinstance(streaks_started_win, int) else 0
                    global_streaks_started_loss += streaks_started_loss if isinstance(streaks_started_loss, int) else 0
                    global_streaks_ended_win += streaks_ended_win  if isinstance(streaks_ended_win,  int) else 0
                    global_streaks_ended_loss+= streaks_ended_loss if isinstance(streaks_ended_loss, int) else 0
                    global_address_changes   += address_changes   if isinstance(address_changes, int) else 0

                wallet_data.append({
                    'Wallet ID':             wallet_id,
                    'Address':               dice_address,
                    'Chance':                stats.chance if not is_mixed else 'N/A',
                    'Multiplier':            stats.mult if not is_mixed else 'N/A',
                    'Less Than':             stats.less_than if not is_mixed else 'N/A',
                    'Expected Win Rate':     f'{stats.chance:.2%}' if not is_mixed and stats.chance is not None else 'N/A',
                    'General Total Bets':    general_total_bets,
                    'General Win Rate':      f'{general_win_rate:.2%}' if isinstance(general_win_rate, float) else general_win_rate,
                    'Strategy Total Bets':   total_bets,
                    'Strategy Win Rate':     f'{win_rate:.2%}',
                    'Deviation From Expected': f'{(win_rate - stats.chance):.2%}' if not is_mixed and stats.chance is not None else 'N/A',
                    'Wins':                  wins,
                    'Losses':               losses,
                    'Net BTC':               net_btc,
                    'BTC Wagered':           stats.btc_wagered,
                    'Longest Win Streak':    stats.longest_win_streak,
                    'Longest Loss Streak':   stats.longest_loss_streak,
                    'Total Streaks':         total_streaks,
                    'Longest Bet Streak':    longest_streak,
                    'Avg Streak Length':     f'{avg_streak:.2f}' if isinstance(avg_streak, float) else avg_streak,
                    'Streaks Started Win':   streaks_started_win,
                    'Streaks Started Loss':  streaks_started_loss,
                    'Streaks Ended Win':     streaks_ended_win,
                    'Streaks Ended Loss':    streaks_ended_loss,
                    'Streaks With Profit':   streaks_profit,
                    'Streaks With Loss':     streaks_loss,
                    'Address Changes':       address_changes,
                    'Same Block Bets':       same_block
                })

        # Sort CSV rows by strategy win rate descending so the highest performers appear first
        wallet_data.sort(key=lambda x: x['Strategy Total Bets'], reverse=True)

        # Derived global rates (guard against zero-division)
        global_win_rate          = (global_total_wins    / global_strategy_bets) if global_strategy_bets  > 0 else 0.0
        global_streak_profit_rate= (global_streaks_profit / global_total_streaks) if global_total_streaks > 0 else 0.0

        # Writes the summary text file
        txt_path = os.path.join(self._output_dir, f'{filename_prefix}_{strategy_name}_summary.txt')

        os.makedirs(os.path.dirname(txt_path), exist_ok=True)

        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f'=== {strategy_name} Analysis Summary ===\n')
            f.write(f'Total Wallets Analyzed           : {len(self.wallet_profiles)}\n')
            f.write(f'Total Bets Analyzed              : {global_total_bets_analyzed}\n')
            f.write(f'Global General Bets              : {global_general_bets}\n')
            f.write(f'Global General Win Rate          : {global_general_win_rate:.2%}\n')
            f.write(f'==============================================\n')
            f.write(f'Total {strategy_name} Bets       : {global_strategy_bets}\n')
            f.write(f'Global {strategy_name} Wins      : {global_total_wins}\n')
            f.write(f'Global {strategy_name} Losses    : {global_total_losses}\n')
            f.write(f'Global {strategy_name} Win Rate  : {global_win_rate:.2%}\n')
            f.write(f'Total BTC Wagered                : {global_total_wagered:.8f}\n')
            f.write(f'Global Net BTC                   : {global_net_btc:.8f}\n')
            f.write(f'==============================================\n')
            f.write(f'Total Streaks                    : {global_total_streaks}\n')
            f.write(f'Streaks Started With Win         : {global_streaks_started_win}\n')
            f.write(f'Streaks Started With Loss        : {global_streaks_started_loss}\n')
            f.write(f'Streaks Ended With Win           : {global_streaks_ended_win}\n')
            f.write(f'Streaks Ended With Loss          : {global_streaks_ended_loss}\n')
            f.write(f'Streaks With Profit              : {global_streaks_profit}\n')
            f.write(f'Streaks With Loss                : {global_streaks_loss}\n')
            f.write(f'Address Changes                 : {global_address_changes}\n')
            f.write(f'Streak Profit Rate               : {global_streak_profit_rate:.2%}\n')
            f.write(f'==============================================\n')

        # --- Write the per-wallet detail CSV ---
        csv_path = os.path.join(self._output_dir, f'{filename_prefix}_{strategy_name}_details.csv')

        if wallet_data:
            headers = wallet_data[0].keys()
            with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=headers)
                writer.writeheader()
                for row in wallet_data:
                    # Format BTC values to 8 decimal places (satoshi precision) before writing
                    row['Net BTC']    = f"{row['Net BTC']:.8f}"
                    row['BTC Wagered']= f"{row['BTC Wagered']:.8f}"
                    writer.writerow(row)

        address_change_csv_path = os.path.join(self._output_dir, f'{filename_prefix}_{strategy_name}_address_changes.csv')
        with open(address_change_csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['Wallet ID', 'Strategy Total Bets', 'Total Streaks', 'Address Changes'],
            )
            writer.writeheader()
            for wallet_id, profile in self.wallet_profiles.items():
                total_strategy_bets = sum(stats.total_win_loss for stats in profile._active_stats.values())
                total_streaks = sum(
                    stats.streaks_ended_with_win + stats.streaks_ended_with_loss
                    for stats in profile._active_stats.values()
                    if hasattr(stats, 'streak_history')
                )
                total_address_changes = sum(
                    getattr(stats, 'address_changes', 0)
                    for stats in profile._active_stats.values()
                    if hasattr(stats, 'streak_history')
                )
                writer.writerow({
                    'Wallet ID': wallet_id,
                    'Strategy Total Bets': total_strategy_bets,
                    'Total Streaks': total_streaks,
                    'Address Changes': total_address_changes,
                })

        leaderboard_rows = self._build_wallet_profit_leaderboard_rows()
        leaderboard_csv_path = os.path.join(
            self._output_dir,
            f'{filename_prefix}_{strategy_name}_wallet_profit_leaderboard.csv',
        )
        with open(leaderboard_csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    'Rank',
                    'Wallet ID',
                    'Net BTC',
                    'BTC Wagered',
                    'BTC Wins',
                    'Strategy Total Bets',
                    'Total Streaks',
                ],
            )
            writer.writeheader()
            for row in leaderboard_rows:
                writer.writerow({
                    'Rank': row['Rank'],
                    'Wallet ID': row['Wallet ID'],
                    'Net BTC': f"{row['Net BTC']:.8f}",
                    'BTC Wagered': f"{row['BTC Wagered']:.8f}",
                    'BTC Wins': f"{row['BTC Gained']:.8f}",
                    'Strategy Total Bets': row['Strategy Total Bets'],
                    'Total Streaks': row['Total Streaks'],
                })

        print(f"\nResults successfully exported to '{self._output_dir}'.")

    def close(self):
        self.satoshi_helper.close()
        self.secret_key_helper.close()
        self.conn.close()
