from __future__ import annotations

import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
import os
import sqlite3
import sys
try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - optional dependency
    tqdm = None

from SatoshiDice.core import PlayerDiceProfile, SatoshiDiceLogic


DETAIL_HEADERS = [
    'Wallet ID',
    'Address',
    'Chance',
    'Multiplier',
    'Less Than',
    'Expected Win Rate',
    'General Total Bets',
    'General Win Rate',
    'Strategy Total Bets',
    'Strategy Win Rate',
    'Deviation From Expected',
    'Wins',
    'Losses',
    'Net BTC',
    'BTC Wagered',
    'Longest Win Streak',
    'Longest Loss Streak',
    'Total Streaks',
    'Longest Bet Streak',
    'Avg Streak Length',
    'Streaks Started Win',
    'Streaks Started Loss',
    'Streaks Ended Win',
    'Streaks Ended Loss',
    'Streaks With Profit',
    'Streaks With Loss',
    'Address Changes',
    'Same Block Bets',
]

ADDRESS_CHANGE_HEADERS = [
    'Wallet ID',
    'Strategy Total Bets',
    'Total Streaks',
    'Address Changes',
]

WALLET_LEADERBOARD_HEADERS = [
    'Rank',
    'Wallet ID',
    'Net BTC',
    'BTC Wagered',
    'BTC Wins',
    'Strategy Total Bets',
    'Total Streaks',
]

WALLET_LEADERBOARD_PLOT_ROWS = 50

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

OBSOLETE_PROFITABILITY_PLOT_BASENAMES = (
    '{strategy_name}_profit_per_bet_scatter',
    '{strategy_name}_profit_per_bet_binned_summary',
)


def _remove_low_level_plot_outputs(output_dir, strategy_name):
    for template in LOW_LEVEL_PLOT_BASENAMES:
        base_name = template.format(strategy_name=strategy_name)
        for suffix in ('.html', '.pdf'):
            path = os.path.join(output_dir, f'{base_name}{suffix}')
            if os.path.exists(path):
                os.remove(path)


def _remove_obsolete_profitability_plot_outputs(output_dir, strategy_name):
    for template in OBSOLETE_PROFITABILITY_PLOT_BASENAMES:
        base_name = template.format(strategy_name=strategy_name)
        for suffix in ('.html', '.pdf'):
            path = os.path.join(output_dir, f'{base_name}{suffix}')
            if os.path.exists(path):
                os.remove(path)


def _make_tqdm(total=None, desc="", unit="it"):
    if tqdm is None:
        return None
    return tqdm(
        total=total,
        desc=desc,
        unit=unit,
        dynamic_ncols=True,
        file=sys.stdout,
        disable=False,
    )


class GlobalRunAccumulator:
    def __init__(self, strategy_name, output_dir, include_detail_csv=False, generate_wallet_winrates=False,
                 filename_prefix='strategy_stats'):
        self.strategy_name = strategy_name
        self.output_dir = output_dir
        self.include_detail_csv = include_detail_csv
        self.generate_wallet_winrates = generate_wallet_winrates
        self.filename_prefix = filename_prefix

        self.total_wallets_analyzed = 0
        self.global_total_bets_analyzed = 0
        self.global_strategy_bets = 0
        self.global_total_wins = 0
        self.global_total_losses = 0
        self.global_total_wagered = 0.0
        self.global_net_btc = 0.0
        self.global_total_streaks = 0
        self.global_streaks_profit = 0
        self.global_streaks_loss = 0
        self.global_streaks_started_win = 0
        self.global_streaks_started_loss = 0
        self.global_streaks_ended_win = 0
        self.global_streaks_ended_loss = 0
        self.global_general_wins = 0
        self.global_general_bets = 0
        self.global_address_changes = 0
        self.bot_wallets = 0
        self.human_wallets = 0
        self.bot_detection_counts = {
            'bets_only': 0,
            'streaks_only': 0,
            'both': 0,
            'humans': 0,
        }
        self.bot_heatmap_matrix = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
        self.address_change_counts = Counter()
        self.address_change_bot_counts = {
            'Not Bot': Counter(),
            'Bot': Counter(),
        }
        self.wallet_profit_leaderboard = []

        self.address_streak_lengths = defaultdict(Counter)
        self.address_base_bets = defaultdict(Counter)
        self.address_outcomes = defaultdict(lambda: {
            'ended_win': 0,
            'ended_loss': 0,
            'profit': 0,
            'loss': 0,
        })
        self.expected_win_rates = {}
        self.winrate_comparison = defaultdict(lambda: {
            'wallet_ids': [],
            'general': [],
            'strategy': [],
        })
        self.wallet_winrate_records = defaultdict(lambda: {
            'wallet_ids': [],
            'win_rates': [],
            'total_bets': [],
            'wins': [],
            'losses': [],
        })
        self.bet_block_pos_distances = Counter()
        self.streak_block_pos_distances = Counter()
        self.bet_block_height_distances = Counter()
        self.streak_block_height_distances = Counter()
        self.bet_same_block_height_run_lengths = Counter()
        self.streak_same_block_height_run_lengths = Counter()
        self.streak_profit_samples = []
        self.streak_loss_samples = []
        self.has_streak_data = False
        self.has_mixed_address_sequences = False

        self._detail_handle = None
        self._detail_writer = None
        os.makedirs(self.output_dir, exist_ok=True)
        address_change_path = os.path.join(
            self.output_dir,
            f'{self.filename_prefix}_{self.strategy_name}_address_changes.csv',
        )
        self._address_change_handle = open(address_change_path, 'w', newline='', encoding='utf-8')
        self._address_change_writer = csv.DictWriter(self._address_change_handle, fieldnames=ADDRESS_CHANGE_HEADERS)
        self._address_change_writer.writeheader()
        if include_detail_csv:
            csv_path = os.path.join(
                self.output_dir,
                f'{self.filename_prefix}_{self.strategy_name}_details.csv',
            )
            self._detail_handle = open(csv_path, 'w', newline='', encoding='utf-8')
            self._detail_writer = csv.DictWriter(self._detail_handle, fieldnames=DETAIL_HEADERS)
            self._detail_writer.writeheader()

    def update_profile(self, wallet_profile):
        if not wallet_profile.visit_stats and not wallet_profile.streak_stats:
            return

        self.total_wallets_analyzed += 1
        self.global_total_bets_analyzed += wallet_profile.total_bets_analyzed

        strategy_stats = (
            wallet_profile.visit_stats
            if self.strategy_name == 'WinrateFinder'
            else wallet_profile.strategy_stats
        )
        has_detected_strategy_streaks = any(
            getattr(stats, 'streak_history', None)
            for stats in strategy_stats.values()
            if hasattr(stats, 'streak_history')
        )

        def _matrix_x(status):
            if status is True:
                return 0
            if status is False:
                return 1
            return 2

        def _matrix_y(status):
            if status is None:
                return 0
            if status is False:
                return 1
            return 2

        in_bets = wallet_profile.is_bot_in_bets
        in_streaks = wallet_profile.is_bot_in_streaks
        if in_streaks and in_bets:
            self.bot_detection_counts['both'] += 1
        elif in_streaks:
            self.bot_detection_counts['streaks_only'] += 1
        elif in_bets:
            self.bot_detection_counts['bets_only'] += 1
        else:
            self.bot_detection_counts['humans'] += 1
        self.bot_heatmap_matrix[_matrix_y(in_bets)][_matrix_x(in_streaks)] += 1

        if wallet_profile.streak_stats:
            self.has_streak_data = True
            if wallet_profile.is_bot:
                self.bot_wallets += 1
            else:
                self.human_wallets += 1

        if has_detected_strategy_streaks:
            for stats in wallet_profile.visit_stats.values():
                self.global_general_wins += stats.total_wins
                self.global_general_bets += stats.total_win_loss
                self.bet_block_pos_distances.update(stats.block_pos_distances)
                self.bet_block_height_distances.update(stats.block_height_distances)
                self.bet_same_block_height_run_lengths.update(stats.same_block_height_run_lengths)

        wallet_total_strategy_bets = 0
        wallet_total_streaks = 0
        wallet_address_changes = 0
        wallet_total_wagered = 0.0
        wallet_total_gain = 0.0
        wallet_total_net_btc = 0.0

        for dice_address, stats in strategy_stats.items():
            total_bets = stats.total_win_loss
            if total_bets == 0:
                continue

            is_mixed = getattr(stats, 'uses_mixed_addresses', False)
            wins = stats.total_wins
            losses = stats.total_losses
            win_rate = wins / total_bets
            net_btc = stats.net_btc_gain
            if not is_mixed and stats.chance is not None:
                self.expected_win_rates[dice_address] = stats.chance

            if is_mixed:
                general_total_bets = sum(general_stats.total_win_loss for general_stats in wallet_profile.visit_stats.values())
                general_total_wins = sum(general_stats.total_wins for general_stats in wallet_profile.visit_stats.values())
                general_win_rate = (
                    general_total_wins / general_total_bets
                    if general_total_bets > 0 else None
                )
                self.has_mixed_address_sequences = True
            else:
                general_stats = wallet_profile.visit_stats.get(dice_address)
                general_win_rate = (
                    general_stats.total_wins / general_stats.total_win_loss
                    if general_stats and general_stats.total_win_loss > 0 else None
                )
                general_total_bets = general_stats.total_win_loss if general_stats else 'N/A'

            self.global_strategy_bets += total_bets
            self.global_total_wins += wins
            self.global_total_losses += losses
            self.global_total_wagered += stats.btc_wagered
            self.global_net_btc += net_btc
            wallet_total_strategy_bets += total_bets
            wallet_total_wagered += stats.btc_wagered
            wallet_total_gain += stats.total_gain_btc
            wallet_total_net_btc += net_btc

            has_streaks = hasattr(stats, 'streak_history')
            total_streaks = (stats.streaks_ended_with_win + stats.streaks_ended_with_loss) if has_streaks else 'N/A'
            streaks_profit = stats.streaks_with_profit if has_streaks else 'N/A'
            streaks_loss = stats.streaks_with_loss if has_streaks else 'N/A'
            streaks_started_win = stats.streaks_started_with_win if has_streaks else 'N/A'
            streaks_started_loss = stats.streaks_started_with_loss if has_streaks else 'N/A'
            streaks_ended_win = stats.streaks_ended_with_win if has_streaks else 'N/A'
            streaks_ended_loss = stats.streaks_ended_with_loss if has_streaks else 'N/A'
            longest_streak = stats.longest_bet_streak if has_streaks else 'N/A'
            avg_streak = (
                sum(len(streak) for streak in stats.streak_history) / len(stats.streak_history)
                if has_streaks and stats.streak_history else 'N/A'
            )
            address_changes = getattr(stats, 'address_changes', 0) if has_streaks else 'N/A'
            same_block = stats.same_block_bets if has_streaks else 'N/A'

            if general_win_rate is not None and self.strategy_name != 'WinrateFinder' and not is_mixed:
                self.winrate_comparison[dice_address]['wallet_ids'].append(wallet_profile.wallet_id[:12])
                self.winrate_comparison[dice_address]['general'].append(general_win_rate * 100)
                self.winrate_comparison[dice_address]['strategy'].append(win_rate * 100)

            if self.generate_wallet_winrates and total_bets >= 50 and not is_mixed:
                self.wallet_winrate_records[dice_address]['wallet_ids'].append(wallet_profile.wallet_id[:12])
                self.wallet_winrate_records[dice_address]['win_rates'].append(win_rate * 100)
                self.wallet_winrate_records[dice_address]['total_bets'].append(total_bets)
                self.wallet_winrate_records[dice_address]['wins'].append(wins)
                self.wallet_winrate_records[dice_address]['losses'].append(losses)

            if has_streaks:
                self.global_total_streaks += total_streaks if isinstance(total_streaks, int) else 0
                self.global_streaks_profit += streaks_profit if isinstance(streaks_profit, int) else 0
                self.global_streaks_loss += streaks_loss if isinstance(streaks_loss, int) else 0
                self.global_streaks_started_win += streaks_started_win if isinstance(streaks_started_win, int) else 0
                self.global_streaks_started_loss += streaks_started_loss if isinstance(streaks_started_loss, int) else 0
                self.global_streaks_ended_win += streaks_ended_win if isinstance(streaks_ended_win, int) else 0
                self.global_streaks_ended_loss += streaks_ended_loss if isinstance(streaks_ended_loss, int) else 0
                self.global_address_changes += address_changes if isinstance(address_changes, int) else 0
                wallet_total_streaks += total_streaks if isinstance(total_streaks, int) else 0
                wallet_address_changes += address_changes if isinstance(address_changes, int) else 0
                self.address_streak_lengths[dice_address].update(len(streak) for streak in stats.streak_history)
                self.address_base_bets[dice_address].update(stats.base_bet_amounts)
                self.address_outcomes[dice_address]['ended_win'] += stats.streaks_ended_with_win
                self.address_outcomes[dice_address]['ended_loss'] += stats.streaks_ended_with_loss
                self.address_outcomes[dice_address]['profit'] += stats.streaks_with_profit
                self.address_outcomes[dice_address]['loss'] += stats.streaks_with_loss
                self.streak_block_pos_distances.update(stats.block_pos_distances)
                self.streak_block_height_distances.update(stats.block_height_distances)
                self.streak_same_block_height_run_lengths.update(stats.same_block_height_run_lengths)
                for streak in stats.streak_history:
                    streak_profit = stats.calculate_streak_profit(streak)
                    if streak_profit > 0:
                        self.streak_profit_samples.append(streak_profit)
                    elif streak_profit < 0:
                        self.streak_loss_samples.append(abs(streak_profit))

            if self._detail_writer is not None:
                self._detail_writer.writerow({
                    'Wallet ID': wallet_profile.wallet_id,
                    'Address': dice_address,
                    'Chance': stats.chance if not is_mixed else 'N/A',
                    'Multiplier': stats.mult if not is_mixed else 'N/A',
                    'Less Than': stats.less_than if not is_mixed else 'N/A',
                    'Expected Win Rate': f'{stats.chance:.2%}' if not is_mixed and stats.chance is not None else 'N/A',
                    'General Total Bets': general_total_bets,
                    'General Win Rate': f'{general_win_rate:.2%}' if isinstance(general_win_rate, float) else 'N/A',
                    'Strategy Total Bets': total_bets,
                    'Strategy Win Rate': f'{win_rate:.2%}',
                    'Deviation From Expected': (
                        f'{(win_rate - stats.chance):.2%}'
                        if not is_mixed and stats.chance is not None else 'N/A'
                    ),
                    'Wins': wins,
                    'Losses': losses,
                    'Net BTC': f'{net_btc:.8f}',
                    'BTC Wagered': f'{stats.btc_wagered:.8f}',
                    'Longest Win Streak': stats.longest_win_streak,
                    'Longest Loss Streak': stats.longest_loss_streak,
                    'Total Streaks': total_streaks,
                    'Longest Bet Streak': longest_streak,
                    'Avg Streak Length': f'{avg_streak:.2f}' if isinstance(avg_streak, float) else avg_streak,
                    'Streaks Started Win': streaks_started_win,
                    'Streaks Started Loss': streaks_started_loss,
                    'Streaks Ended Win': streaks_ended_win,
                    'Streaks Ended Loss': streaks_ended_loss,
                    'Streaks With Profit': streaks_profit,
                    'Streaks With Loss': streaks_loss,
                    'Address Changes': address_changes,
                    'Same Block Bets': same_block,
                })

        self._address_change_writer.writerow({
            'Wallet ID': wallet_profile.wallet_id,
            'Strategy Total Bets': wallet_total_strategy_bets,
            'Total Streaks': wallet_total_streaks,
            'Address Changes': wallet_address_changes,
        })
        if wallet_total_streaks > 0:
            self.address_change_counts[wallet_address_changes] += 1
            bot_key = 'Bot' if wallet_profile.is_bot else 'Not Bot'
            self.address_change_bot_counts[bot_key][wallet_address_changes] += 1
            self.wallet_profit_leaderboard.append({
                'Wallet ID': wallet_profile.wallet_id,
                'Net BTC': wallet_total_net_btc,
                'BTC Wagered': wallet_total_wagered,
                'BTC Gained': wallet_total_gain,
                'Strategy Total Bets': wallet_total_strategy_bets,
                'Total Streaks': wallet_total_streaks,
            })

    def _sorted_wallet_profit_leaderboard(self):
        ranked_rows = sorted(
            self.wallet_profit_leaderboard,
            key=lambda row: (
                -row['Net BTC'],
                -row['BTC Wagered'],
                -row['Strategy Total Bets'],
                row['Wallet ID'],
            ),
        )
        return [
            {
                'Rank': index,
                **row,
            }
            for index, row in enumerate(ranked_rows, start=1)
        ]

    def _wallet_net_btc_series(self):
        total_bets = []
        net_btc = []
        for row in self.wallet_profit_leaderboard:
            bets = int(row['Strategy Total Bets'])
            if bets <= 0:
                continue
            total_bets.append(bets)
            net_btc.append(row['Net BTC'])
        return total_bets, net_btc

    def write_wallet_profit_leaderboard(self):
        leaderboard_rows = self._sorted_wallet_profit_leaderboard()
        csv_path = os.path.join(
            self.output_dir,
            f'{self.filename_prefix}_{self.strategy_name}_wallet_profit_leaderboard.csv',
        )
        with open(csv_path, 'w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=WALLET_LEADERBOARD_HEADERS)
            writer.writeheader()
            for row in leaderboard_rows:
                writer.writerow({
                    'Rank': row['Rank'],
                    'Wallet ID': row['Wallet ID'],
                    'Net BTC': f'{row["Net BTC"]:.8f}',
                    'BTC Wagered': f'{row["BTC Wagered"]:.8f}',
                    'BTC Wins': f'{row["BTC Gained"]:.8f}',
                    'Strategy Total Bets': row['Strategy Total Bets'],
                    'Total Streaks': row['Total Streaks'],
                })
        print(f"Wallet leaderboard written to '{csv_path}'.")
        return leaderboard_rows

    def write_summary(self):
        os.makedirs(self.output_dir, exist_ok=True)
        txt_path = os.path.join(
            self.output_dir,
            f'{self.filename_prefix}_{self.strategy_name}_summary.txt',
        )

        global_general_win_rate = (
            self.global_general_wins / self.global_general_bets
            if self.global_general_bets > 0 else 0.0
        )
        global_win_rate = (
            self.global_total_wins / self.global_strategy_bets
            if self.global_strategy_bets > 0 else 0.0
        )
        global_streak_profit_rate = (
            self.global_streaks_profit / self.global_total_streaks
            if self.global_total_streaks > 0 else 0.0
        )

        with open(txt_path, 'w', encoding='utf-8') as handle:
            handle.write(f'=== {self.strategy_name} Analysis Summary ===\n')
            handle.write(f'Total Wallets Analyzed           : {self.total_wallets_analyzed}\n')
            handle.write(f'Total Bets Analyzed              : {self.global_total_bets_analyzed}\n')
            handle.write(f'Global General Bets              : {self.global_general_bets}\n')
            handle.write(f'Global General Win Rate          : {global_general_win_rate:.2%}\n')
            handle.write(f'==============================================\n')
            handle.write(f'Total {self.strategy_name} Bets       : {self.global_strategy_bets}\n')
            handle.write(f'Global {self.strategy_name} Wins      : {self.global_total_wins}\n')
            handle.write(f'Global {self.strategy_name} Losses    : {self.global_total_losses}\n')
            handle.write(f'Global {self.strategy_name} Win Rate  : {global_win_rate:.2%}\n')
            handle.write(f'Total BTC Wagered                : {self.global_total_wagered:.8f}\n')
            handle.write(f'Global Net BTC                   : {self.global_net_btc:.8f}\n')
            handle.write(f'==============================================\n')
            handle.write(f'Total Streaks                    : {self.global_total_streaks}\n')
            handle.write(f'Streaks Started With Win         : {self.global_streaks_started_win}\n')
            handle.write(f'Streaks Started With Loss        : {self.global_streaks_started_loss}\n')
            handle.write(f'Streaks Ended With Win           : {self.global_streaks_ended_win}\n')
            handle.write(f'Streaks Ended With Loss          : {self.global_streaks_ended_loss}\n')
            handle.write(f'Streaks With Profit              : {self.global_streaks_profit}\n')
            handle.write(f'Streaks With Loss                : {self.global_streaks_loss}\n')
            handle.write(f'Address Changes                 : {self.global_address_changes}\n')
            handle.write(f'Streak Profit Rate               : {global_streak_profit_rate:.2%}\n')
            handle.write(f'==============================================\n')

        print(f"Summary written to '{txt_path}'.")

    def _plot_payload_path(self):
        os.makedirs(self.output_dir, exist_ok=True)
        return os.path.join(
            self.output_dir,
            f'{self.filename_prefix}_{self.strategy_name}_plot_payload.json',
        )

    def export_plot_payload(self):
        leaderboard_rows = self._sorted_wallet_profit_leaderboard()
        wallet_total_bets_series, wallet_net_btc_series = self._wallet_net_btc_series()
        payload = {
            "strategy_name": self.strategy_name,
            "filename_prefix": self.filename_prefix,
            "total_wallets_analyzed": self.total_wallets_analyzed,
            "global_total_bets_analyzed": self.global_total_bets_analyzed,
            "global_strategy_bets": self.global_strategy_bets,
            "global_total_wins": self.global_total_wins,
            "global_total_losses": self.global_total_losses,
            "global_total_wagered": self.global_total_wagered,
            "global_net_btc": self.global_net_btc,
            "global_total_streaks": self.global_total_streaks,
            "global_streaks_profit": self.global_streaks_profit,
            "global_streaks_loss": self.global_streaks_loss,
            "global_streaks_started_win": self.global_streaks_started_win,
            "global_streaks_started_loss": self.global_streaks_started_loss,
            "global_streaks_ended_win": self.global_streaks_ended_win,
            "global_streaks_ended_loss": self.global_streaks_ended_loss,
            "global_general_wins": self.global_general_wins,
            "global_general_bets": self.global_general_bets,
            "global_address_changes": self.global_address_changes,
            "bot_wallets": self.bot_wallets,
            "human_wallets": self.human_wallets,
            "bot_detection_counts": dict(self.bot_detection_counts),
            "bot_heatmap_matrix": [list(row) for row in self.bot_heatmap_matrix],
            "address_change_counts": {
                str(change_count): wallet_count
                for change_count, wallet_count in self.address_change_counts.items()
            },
            "address_change_bot_counts": {
                bot_key: {
                    str(change_count): wallet_count
                    for change_count, wallet_count in counter.items()
                }
                for bot_key, counter in self.address_change_bot_counts.items()
            },
            "wallet_profit_leaderboard_top_rows": leaderboard_rows[:WALLET_LEADERBOARD_PLOT_ROWS],
            "wallet_profit_leaderboard_total_rows": len(leaderboard_rows),
            "wallet_total_bets_series": wallet_total_bets_series,
            "wallet_net_btc_series": wallet_net_btc_series,
            "has_streak_data": self.has_streak_data,
            "has_mixed_address_sequences": self.has_mixed_address_sequences,
            "expected_win_rates": dict(self.expected_win_rates),
            "address_streak_lengths": {
                address: dict(counter)
                for address, counter in self.address_streak_lengths.items()
            },
            "address_base_bets": {
                address: {str(amount): count for amount, count in counter.items()}
                for address, counter in self.address_base_bets.items()
            },
            "address_outcomes": {
                address: dict(counts)
                for address, counts in self.address_outcomes.items()
            },
            "winrate_comparison": {
                address: dict(data)
                for address, data in self.winrate_comparison.items()
            },
            "wallet_winrate_records": {
                address: dict(data)
                for address, data in self.wallet_winrate_records.items()
            },
            "bet_block_pos_distances": {str(distance): count for distance, count in self.bet_block_pos_distances.items()},
            "streak_block_pos_distances": {str(distance): count for distance, count in self.streak_block_pos_distances.items()},
            "bet_block_height_distances": {str(distance): count for distance, count in self.bet_block_height_distances.items()},
            "streak_block_height_distances": {str(distance): count for distance, count in self.streak_block_height_distances.items()},
            "bet_same_block_height_run_lengths": {
                str(length): count for length, count in self.bet_same_block_height_run_lengths.items()
            },
            "streak_same_block_height_run_lengths": {
                str(length): count for length, count in self.streak_same_block_height_run_lengths.items()
            },
            "streak_profit_samples": list(self.streak_profit_samples),
            "streak_loss_samples": list(self.streak_loss_samples),
        }
        payload_path = self._plot_payload_path()
        with open(payload_path, 'w', encoding='utf-8') as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
        print(f"Plot payload written to '{payload_path}'.")
        return payload_path

    def create_global_plots(self, style=None):
        _remove_obsolete_profitability_plot_outputs(self.output_dir, self.strategy_name)
        try:
            from PlotFunctions import (
                plot_aggregated_streak_length_histogram_from_counts,
                plot_aggregated_base_bet_amount_histogram_from_counts,
                plot_aggregated_streaks_outcome_summary_from_counts,
                plot_global_avg_streak_profit_loss_from_samples,
                plot_streak_gain_boxplot_from_samples,
                create_bot_or_human_histogram_from_counts,
                plot_bot_detection_overview_from_counts,
                plot_bot_human_heatmap_from_matrix,
                plot_address_change_histogram_from_counts,
                plot_address_change_bot_heatmap_from_counts,
                plot_consecutive_block_pos_histogram_from_counts,
                plot_block_height_distance_histogram_from_counts,
                plot_block_height_distance_cumulative_thresholds_from_counts,
                plot_same_block_height_run_length_histogram_from_counts,
                plot_same_block_height_run_length_cumulative_thresholds_from_counts,
                plot_winrate_vs_strategy_from_records,
                plot_wallet_winrates_from_records,
                plot_wallet_profit_leaderboard_from_rows,
                plot_net_btc_scatter_from_series,
                plot_net_btc_binned_summary_from_series,
            )
        except ModuleNotFoundError as exc:  # pragma: no cover - optional dependency
            if exc.name == 'plotly':
                raise ModuleNotFoundError(
                    "plotly is required to generate global plots. "
                    "Install it with `python3 -m pip install plotly`, "
                    "or rerun with `--no-generate-global-plots`."
                ) from exc
            raise

        if self.has_streak_data:
            plot_aggregated_streak_length_histogram_from_counts(
                self.address_streak_lengths,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_aggregated_base_bet_amount_histogram_from_counts(
                self.address_base_bets,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_aggregated_streaks_outcome_summary_from_counts(
                self.address_outcomes,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_global_avg_streak_profit_loss_from_samples(
                self.streak_profit_samples,
                self.streak_loss_samples,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_streak_gain_boxplot_from_samples(
                self.streak_profit_samples,
                self.streak_loss_samples,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            create_bot_or_human_histogram_from_counts(
                self.human_wallets,
                self.bot_wallets,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_bot_detection_overview_from_counts(
                self.bot_detection_counts,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_bot_human_heatmap_from_matrix(
                self.bot_heatmap_matrix,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_address_change_histogram_from_counts(
                self.address_change_counts,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_address_change_bot_heatmap_from_counts(
                self.address_change_bot_counts,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_wallet_profit_leaderboard_from_rows(
                self._sorted_wallet_profit_leaderboard()[:WALLET_LEADERBOARD_PLOT_ROWS],
                self.strategy_name,
                self.output_dir,
                style=style,
                total_rows=len(self.wallet_profit_leaderboard),
            )
            wallet_total_bets_series, wallet_net_btc_series = self._wallet_net_btc_series()
            plot_net_btc_scatter_from_series(
                wallet_total_bets_series,
                wallet_net_btc_series,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_net_btc_binned_summary_from_series(
                wallet_total_bets_series,
                wallet_net_btc_series,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_consecutive_block_pos_histogram_from_counts(
                self.bet_block_pos_distances,
                self.streak_block_pos_distances,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_block_height_distance_histogram_from_counts(
                self.bet_block_height_distances,
                self.streak_block_height_distances,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_block_height_distance_cumulative_thresholds_from_counts(
                self.bet_block_height_distances,
                self.streak_block_height_distances,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_same_block_height_run_length_histogram_from_counts(
                self.bet_same_block_height_run_lengths,
                self.streak_same_block_height_run_lengths,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            plot_same_block_height_run_length_cumulative_thresholds_from_counts(
                self.bet_same_block_height_run_lengths,
                self.streak_same_block_height_run_lengths,
                self.strategy_name,
                self.output_dir,
                style=style,
            )
            if self.strategy_name != 'WinrateFinder' and not self.has_mixed_address_sequences:
                plot_winrate_vs_strategy_from_records(
                    self.winrate_comparison,
                    self.strategy_name,
                    self.output_dir,
                    style=style,
                )

        if self.generate_wallet_winrates and not self.has_mixed_address_sequences:
            plot_wallet_winrates_from_records(
                self.wallet_winrate_records,
                self.expected_win_rates,
                self.strategy_name,
                self.output_dir,
                style=style,
            )

    def close(self):
        if self._detail_handle is not None:
            self._detail_handle.close()
            self._detail_handle = None
        if self._address_change_handle is not None:
            self._address_change_handle.close()
            self._address_change_handle = None


class SatoshiDiceFullRunAnalyzer:
    def __init__(self, db_name, strategy, base_save_path, secret_key_path=None, filtered_dice_path="filteredDice.txt"):
        self.conn = sqlite3.connect(db_name, timeout=30)
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.cur = self.conn.cursor()
        self._ensure_analysis_indexes()
        self.strategy = strategy
        self.base_save_path = base_save_path
        self.db_name = db_name
        self.filtered_dice_path = filtered_dice_path
        self.secret_key_path = secret_key_path
        self.secret_key_helper = None

    def _ensure_analysis_indexes(self):
        existing_indexes = {
            row[0]
            for row in self.cur.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'index'
                  AND name IN (
                    'idx_wager_events_wallet_address_date',
                    'idx_wager_events_address_wallet_date',
                    'idx_wager_events_wallet_date',
                    'idx_wager_wallet_counts_address_wallet',
                    'idx_wager_wallet_counts_wallet'
                  )
                """
            )
        }
        existing_tables = {
            row[0]
            for row in self.cur.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name IN ('wager_wallet_counts')
                """
            )
        }
        missing_objects = (
            len(existing_indexes) < 5 or
            'wager_wallet_counts' not in existing_tables
        )
        if missing_objects:
            print("Preparing analysis indexes...", flush=True)

        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_events_wallet_address_date
            ON wager_events (wallet_id, dice_address, bet_date, bet_txid)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_events_address_wallet_date
            ON wager_events (dice_address, wallet_id, bet_date, bet_txid)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_events_wallet_date
            ON wager_events (wallet_id, bet_date, bet_txid)
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wager_wallet_counts (
                wallet_id TEXT,
                dice_address TEXT,
                bet_count INTEGER NOT NULL,
                PRIMARY KEY (wallet_id, dice_address)
            )
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_wallet_counts_address_wallet
            ON wager_wallet_counts (dice_address, wallet_id, bet_count)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_wallet_counts_wallet
            ON wager_wallet_counts (wallet_id, bet_count)
            """
        )
        self.conn.commit()
        self._ensure_wager_wallet_counts()

    def _ensure_wager_wallet_counts(self):
        wager_events_count = self.cur.execute(
            "SELECT COUNT(*) FROM wager_events"
        ).fetchone()[0]
        counts_rows = self.cur.execute(
            "SELECT COUNT(*) FROM wager_wallet_counts"
        ).fetchone()[0]
        if wager_events_count > 0 and counts_rows == 0:
            print("Refreshing wager_wallet_counts from wager_events...", flush=True)
            self.conn.execute("DELETE FROM wager_wallet_counts")
            self.conn.execute(
                """
                INSERT INTO wager_wallet_counts (
                    wallet_id,
                    dice_address,
                    bet_count
                )
                SELECT
                    wallet_id,
                    dice_address,
                    COUNT(*) AS bet_count
                FROM wager_events
                WHERE wallet_id IS NOT NULL
                GROUP BY wallet_id, dice_address
                """
            )
            self.conn.commit()

    @property
    def _output_dir(self):
        return os.path.join(self.base_save_path, self.strategy.__class__.__name__)

    def _ensure_secret_key_helper(self):
        if self.secret_key_helper is None:
            self.secret_key_helper = SatoshiDiceLogic(
                self.db_name,
                self.secret_key_path,
                self.filtered_dice_path,
            )
        return self.secret_key_helper

    def _address_where_clause(self, column_name, address_list):
        if not address_list:
            return "", []
        placeholders = ",".join("?" for _ in address_list)
        return f" AND {column_name} IN ({placeholders})", list(address_list)

    def count_candidate_wallets(self, address_list=None, outcome_mode='wager_table', limit=None, offset=0):
        if outcome_mode == 'wager_table':
            address_clause, params = self._address_where_clause("dice_address", address_list)
            total = self.cur.execute(
                f"""
                SELECT COUNT(*)
                FROM (
                    SELECT wallet_id
                    FROM wager_wallet_counts
                    WHERE wallet_id IS NOT NULL
                    {address_clause}
                    GROUP BY wallet_id
                )
                """,
                tuple(params),
            ).fetchone()[0]
        else:
            wallet_ids = self.strategy.get_interesting_wallets(
                self.cur,
                None,
                address_list=address_list or [],
                offset=offset,
            )
            total = len(wallet_ids)

        total = max(total - max(int(offset or 0), 0), 0) if outcome_mode == 'wager_table' else total
        if limit is not None:
            return min(int(limit), total)
        return total

    def iter_wager_wallet_maps(self, address_list=None, limit=None, offset=0, fetch_size=50_000, wallet_chunk_size=500):
        offset = max(int(offset or 0), 0)
        wallet_clause, wallet_params = self._address_where_clause("dice_address", address_list)
        row_clause, row_params = self._address_where_clause("we.dice_address", address_list)
        limit_clause = ""
        wallet_limit_params = []
        if limit is not None:
            limit_clause = "LIMIT ? OFFSET ?"
            wallet_limit_params.extend([int(limit), offset])
        elif offset:
            limit_clause = "LIMIT -1 OFFSET ?"
            wallet_limit_params.append(offset)

        wallet_cur = self.conn.cursor()
        wallet_cur.execute(
            f"""
            SELECT wallet_id
            FROM wager_wallet_counts
            WHERE wallet_id IS NOT NULL
            {wallet_clause}
            GROUP BY wallet_id
            ORDER BY wallet_id ASC
            {limit_clause}
            """,
            tuple(wallet_params + wallet_limit_params),
        )

        wallet_rank = offset
        while True:
            wallet_rows = wallet_cur.fetchmany(wallet_chunk_size)
            if not wallet_rows:
                break

            wallet_ids = [row[0] for row in wallet_rows]
            wallet_rank_map = {}
            for wallet_id in wallet_ids:
                wallet_rank += 1
                wallet_rank_map[wallet_id] = wallet_rank

            placeholders = ",".join("?" for _ in wallet_ids)
            stream_cur = self.conn.cursor()
            stream_cur.execute(
                f"""
                SELECT
                    we.wallet_id,
                    we.dice_address,
                    we.bet_date,
                    we.bet_amount,
                    we.bet_txid,
                    we.blockchain_win,
                    COALESCE(we.block_height, st.block_height) AS block_height,
                    st.block_pos
                FROM wager_events we
                LEFT JOIN satoshi_tx_received st ON st.txid = we.bet_txid
                WHERE we.wallet_id IN ({placeholders})
                {row_clause}
                ORDER BY
                    we.wallet_id ASC,
                    we.dice_address ASC,
                    we.bet_date ASC,
                    COALESCE(we.block_height, st.block_height) ASC,
                    COALESCE(st.block_pos, -1) ASC,
                    we.bet_txid ASC
                """,
                tuple(wallet_ids + row_params),
            )

            current_wallet = None
            current_map = defaultdict(list)

            while True:
                rows = stream_cur.fetchmany(fetch_size)
                if not rows:
                    break

                for wallet_id, dice_address, bet_date, bet_amount, bet_txid, blockchain_win, block_height, block_pos in rows:
                    if current_wallet is None:
                        current_wallet = wallet_id
                    elif wallet_id != current_wallet:
                        yield wallet_rank_map[current_wallet], current_wallet, dict(current_map)
                        current_wallet = wallet_id
                        current_map = defaultdict(list)

                    current_map[dice_address].append(
                        (
                            bet_date,
                            bet_amount,
                            bet_txid,
                            bool(blockchain_win),
                            block_height,
                            block_pos,
                        )
                    )

            if current_wallet is not None:
                yield wallet_rank_map[current_wallet], current_wallet, dict(current_map)

    def _iter_legacy_wallet_profiles(self, address_list=None, limit=None, offset=0):
        wallet_ids = self.strategy.get_interesting_wallets(
            self.cur,
            limit,
            address_list=address_list or [],
            offset=offset,
        )
        for wallet_id in wallet_ids:
            wallet_profile = PlayerDiceProfile(wallet_id)
            if self.strategy.__class__.__name__ == 'WinrateFinder':
                self.strategy.analyze(
                    wallet_profile,
                    self.cur,
                    self._ensure_secret_key_helper(),
                    outcome_mode='hash',
                )
            elif getattr(self.strategy, 'uses_mixed_address_sequences', False):
                self.strategy.analyze(
                    wallet_profile,
                    self.cur,
                    self._ensure_secret_key_helper(),
                    dice_address=None,
                    address_list=address_list or None,
                    outcome_mode='hash',
                )
            else:
                for address in address_list or [None]:
                    self.strategy.analyze(
                        wallet_profile,
                        self.cur,
                        self._ensure_secret_key_helper(),
                        dice_address=address,
                        outcome_mode='hash',
                    )
            yield wallet_profile

    def run_full_analysis(self, limit=None, offset=0, min_length=6, address_list=None, outcome_mode='wager_table',
                          generate_global_plots=True, include_detail_csv=False,
                          generate_wallet_winrates=False, filename_prefix='strategy_stats',
                          total_wallets=None):
        if tqdm is None:
            print("warning: tqdm not installed, running full analysis without progress bars")

        address_list = address_list or []
        accumulator = GlobalRunAccumulator(
            self.strategy.__class__.__name__,
            self._output_dir,
            include_detail_csv=include_detail_csv,
            generate_wallet_winrates=generate_wallet_winrates,
            filename_prefix=filename_prefix,
        )

        try:
            if outcome_mode == 'wager_table':
                if total_wallets is None:
                    total_wallets = self.count_candidate_wallets(
                        address_list=address_list,
                        outcome_mode=outcome_mode,
                        limit=limit,
                        offset=offset,
                    )
                progress_bar = _make_tqdm(total=total_wallets, desc=self.strategy.__class__.__name__, unit="wallet")

                for _, wallet_id, preloaded_tx_map in self.iter_wager_wallet_maps(
                        address_list=address_list,
                        limit=limit,
                        offset=offset,
                ):
                    wallet_profile = PlayerDiceProfile(wallet_id)
                    if self.strategy.__class__.__name__ == 'WinrateFinder':
                        self.strategy.analyze(
                            wallet_profile,
                            self.cur,
                            None,
                            preloaded_tx_map=preloaded_tx_map,
                            outcome_mode=outcome_mode,
                        )
                    elif getattr(self.strategy, 'uses_mixed_address_sequences', False):
                        self.strategy.analyze(
                            wallet_profile,
                            self.cur,
                            None,
                            dice_address=None,
                            address_list=address_list or list(preloaded_tx_map.keys()),
                            outcome_mode=outcome_mode,
                            min_length=min_length,
                            preloaded_tx_map=preloaded_tx_map,
                        )
                    else:
                        addresses_to_process = address_list or list(preloaded_tx_map.keys())
                        for address in addresses_to_process:
                            if address not in preloaded_tx_map:
                                continue
                            self.strategy.analyze(
                                wallet_profile,
                                self.cur,
                                None,
                                dice_address=address,
                                outcome_mode=outcome_mode,
                                min_length=min_length,
                                preloaded_tx_map=preloaded_tx_map,
                            )
                    accumulator.update_profile(wallet_profile)
                    if progress_bar is not None:
                        progress_bar.update(1)

                if progress_bar is not None:
                    progress_bar.close()
            else:
                wallet_ids = self.strategy.get_interesting_wallets(
                    self.cur,
                    limit,
                    address_list=address_list,
                    offset=offset,
                )
                progress_bar = _make_tqdm(total=len(wallet_ids), desc=self.strategy.__class__.__name__, unit="wallet")
                helper = self._ensure_secret_key_helper()

                for wallet_id in wallet_ids:
                    wallet_profile = PlayerDiceProfile(wallet_id)
                    if self.strategy.__class__.__name__ == 'WinrateFinder':
                        self.strategy.analyze(
                            wallet_profile,
                            self.cur,
                            helper,
                            outcome_mode=outcome_mode,
                        )
                    elif getattr(self.strategy, 'uses_mixed_address_sequences', False):
                        self.strategy.analyze(
                            wallet_profile,
                            self.cur,
                            helper,
                            dice_address=None,
                            address_list=address_list or None,
                            outcome_mode=outcome_mode,
                            min_length=min_length,
                        )
                    else:
                        for address in address_list or [None]:
                            self.strategy.analyze(
                                wallet_profile,
                                self.cur,
                                helper,
                                dice_address=address,
                                outcome_mode=outcome_mode,
                                min_length=min_length,
                            )
                    accumulator.update_profile(wallet_profile)
                    if progress_bar is not None:
                        progress_bar.update(1)

                if progress_bar is not None:
                    progress_bar.close()

            accumulator.write_summary()
            accumulator.write_wallet_profit_leaderboard()
            accumulator.export_plot_payload()
            if generate_global_plots:
                accumulator.create_global_plots()
        finally:
            accumulator.close()

        return accumulator

    def close(self):
        if self.secret_key_helper is not None:
            self.secret_key_helper.close()
        self.conn.close()
