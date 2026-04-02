import os

from SatoshiDice.core import Strategy
from PlotFunctions import plot_flat_bet_graph, plot_binomial_bet_graph


class FlatBet(Strategy):
    """
    Strategy implementation for detecting flat betting behaviour.

    A flat bettor wagers the same amount on every bet. This class identifies
    runs of consecutive bets where the amount stays within a ±5 % tolerance
    band, records those runs as streaks, and exports the associated graphs.

    The tolerance band accounts for minor on-chain amount variations (dust,
    rounding) that would otherwise break what is effectively a constant bet.
    """

    def get_interesting_wallets(self, cur, limit_per_address, **kwargs):
        """
        Returns a distinct list of wallet IDs by pulling a capped amount
        (limit_per_address) for EACH address independently.
        """
        address_list = kwargs.get('address_list', [])

        # We use a set to automatically prevent duplicate wallet IDs
        # in case a player played on multiple addresses in your list.
        distinct_wallets = set()

        for address in address_list:
            cur.execute("""
                        SELECT DISTINCT wallet_id
                        FROM top_player_wallets
                        WHERE address = ? AND wallet_id != '(multiple)'
                        AND wallet_id != '-'
                        ORDER BY wallet_id
                        LIMIT ?
                        """, (address, limit_per_address))

            # Add the fetched wallets to our set
            distinct_wallets.update(row[0] for row in cur.fetchall())

        # Convert the set back to a sorted list for consistent processing
        return sorted(list(distinct_wallets))

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Core detection logic. Iterates over every transaction sent by the wallet
        to the target dice address and groups consecutive bets whose amounts stay
        within ±5 % of the previous bet into flat-bet streaks.

        A new streak begins whenever the amount drifts outside that band,
        and the previous streak is saved if it meets the minimum length threshold.
        """
        min_length   = kwargs.get('min_length', 3)
        dice_address = kwargs.get('dice_address')

        # Fetch all bets from this wallet to this dice address, oldest first
        query = """
            SELECT st.date, st.received_amount, st.txid, st.block_height, st.block_pos
            FROM satoshi_tx_received st
            JOIN satoshi_addresses sa ON st.txid = sa.txid
            WHERE st.received_from = ? AND sa.address LIKE ?
            ORDER BY st.date ASC
        """
        cur.execute(query, (wallet_profile.wallet_id, dice_address))
        tx_info = cur.fetchall()

        if not tx_info:
            return None

        wallet_profile.total_bets_analyzed += len(tx_info)

        # --- Streak detection state ---
        flat_bet_streaks = []  # Completed streaks that met the minimum length
        current_streak   = []  # Bets accumulated in the streak being built
        prev_amount      = None  # Amount wagered on the previous bet

        # Look up the winning threshold for this dice address
        cur.execute("SELECT less_than FROM dice_chances WHERE address = ?", (dice_address,))
        less_than = cur.fetchone()[0]

        for tx_date, sent_amount, txid, block_height, block_pos in tx_info:

            if sent_amount is None:
                continue

            # Resolve the server's secret number for this transaction
            secret = secret_key_helper.find_lucky_number_with_retry(tx_date, txid, dice_address)

            if secret == -1:
                # Secret could not be verified — skip this bet
                continue

            current_win = secret_key_helper.find_winner(secret, less_than)

            # Record the bet in the wallet's general visit stats
            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount, block_height, block_pos)

            if prev_amount is None:
                # First bet of a new streak: initialize state
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
                prev_amount = sent_amount
                continue

            # Accept amounts within ±5 % of the previous bet as "flat"
            lower_bound = prev_amount * 0.95
            upper_bound = prev_amount * 1.05

            if lower_bound <= sent_amount <= upper_bound:
                # Amount is close enough — extend the current streak
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
            else:
                # Amount changed significantly — save streak if long enough, start a new one
                if len(current_streak) >= min_length:
                    flat_bet_streaks.append(current_streak)
                current_streak = [(tx_date, sent_amount, txid, current_win, block_height, block_pos)]

            prev_amount = sent_amount

        # Don't forget the final in-progress streak
        if len(current_streak) >= min_length:
            flat_bet_streaks.append(current_streak)

        # Persist all detected streaks into the wallet profile's streak stats
        wallet_profile.record_streak(cur, dice_address, flat_bet_streaks)
        print(f'Done Flatbet for {wallet_profile.wallet_id} on {dice_address}')
        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates an interactive HTML graph of the flat-bet streak history
        for each dice address in the wallet's streak stats.
        """

        for dice_address, stats in wallet_profile.streak_stats.items():
            graph_path = os.path.join(
                base_save_path,
                wallet_profile.wallet_id,
                strategy_name,
                'graphs',
                dice_address,
                f'{wallet_profile.wallet_id}_flatbet.html'
            )
            os.makedirs(os.path.dirname(graph_path), exist_ok=True)
            plot_flat_bet_graph(stats.streak_history, graph_path)

    def plot_binomial(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates a binomial distribution overlay plot for each dice address,
        comparing the observed streak win rate against the expected distribution.
        """

        for dice_address, stats in wallet_profile.streak_stats.items():
            binomial_distribution_path = os.path.join(
                base_save_path,
                wallet_profile.wallet_id,
                strategy_name,
                'binomial_distribution',
                dice_address,
                f'{wallet_profile.wallet_id}_flat_bet.html'
            )
            os.makedirs(os.path.dirname(binomial_distribution_path), exist_ok=True)
            plot_binomial_bet_graph(wallet_profile.wallet_id, strategy_name, dice_address, stats,
                                    binomial_distribution_path)