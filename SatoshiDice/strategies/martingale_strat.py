import os

from SatoshiDice.core import Strategy
from PlotFunctions import plot_martingale_graph, plot_binomial_bet_graph


class Martingale(Strategy):
    """
    Strategy implementation for detecting the Martingale betting system.

    In Martingale, a player doubles their bet after every loss and resets
    to the base unit after a win. This class identifies runs of consecutive
    bets that follow that doubling pattern, records them as streaks, and
    exports the associated graphs.

    A ±20 % ratio tolerance is used when comparing the actual bet to the
    expected amount, to accommodate on-chain rounding and dust differences.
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
        to the target dice address and groups consecutive bets that follow the
        Martingale doubling pattern into streaks.

        After a win the expected next bet is the base unit; after a loss it is
        double the previous bet. A new streak begins whenever the actual amount
        falls outside the ±20 % tolerance band around the expected value, and
        the previous streak is saved if it meets the minimum length threshold.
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
            return wallet_profile

        wallet_profile.total_bets_analyzed += len(tx_info)

        # --- Streak detection state ---
        martingale_streaks = []  # Completed streaks that met the minimum length
        current_streak     = []  # Bets accumulated in the streak being built
        prev_amount        = None  # Amount wagered on the previous bet
        prev_win           = None  # Outcome of the previous bet (True/False)
        base_bet_amount    = None  # The unit size inferred from the first bet in a streak

        # Look up the winning threshold for this dice address
        cur.execute('SELECT less_than FROM dice_chances WHERE address = ?', (dice_address,))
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

            # Record the bet in the wallet's general visit stats, this let's us find
            # the general winrate for a Wallet during the strategy visit
            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount, block_height, block_pos)

            if prev_amount is None:
                # First bet of a new streak: initialize the base unit and state
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
                base_bet_amount = sent_amount
                prev_amount     = sent_amount
                prev_win        = current_win
                continue

            # Martingale rule: reset to base unit after a win, double after a loss
            if prev_win:
                expected = base_bet_amount
            else:
                expected = prev_amount * 2

            # Compare actual to expected via ratio to handle proportional rounding
            ratio = sent_amount / expected

            if 0.85 <= ratio <= 1.15:
                # Amount is within ±15 % of expectation — extend the current streak
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
            else:
                # Pattern broken — save streak if long enough, then start a new one
                if len(current_streak) >= min_length:
                    martingale_streaks.append(current_streak)

                current_streak  = [(tx_date, sent_amount, txid, current_win, block_height, block_pos)]
                base_bet_amount = sent_amount  # Reset the base unit for the new streak

            prev_amount = sent_amount
            prev_win    = current_win

        # Checks if final in-progress streak is valid
        if len(current_streak) >= min_length:
            martingale_streaks.append(current_streak)

        print(f'Done Martingale for {wallet_profile.wallet_id} on {dice_address}')

        wallet_profile.record_streak(cur, dice_address, martingale_streaks)

        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates an interactive HTML graph of the Martingale streak history
        for each dice address in the wallet's streak stats.
        """

        for dice_address, stats in wallet_profile.streak_stats.items():
            graph_path = os.path.join(
                base_save_path,
                wallet_profile.wallet_id,
                strategy_name,
                'graphs',
                dice_address,
                f'{wallet_profile.wallet_id}_martingale.html'
            )
            os.makedirs(os.path.dirname(graph_path), exist_ok=True)
            plot_martingale_graph(stats.streak_history, graph_path)

    def plot_binomial(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates a binomial distribution overlay plot for each dice address,
        comparing the observed streak win rate against the expected distribution.
        """
        strategy_name = 'martingale'

        for dice_address, stats in wallet_profile.streak_stats.items():
            binomial_distribution_path = os.path.join(
                base_save_path,
                wallet_profile.wallet_id,
                strategy_name,
                'binomial_distribution',
                dice_address,
                f'{wallet_profile.wallet_id}_martingale.html'
            )
            os.makedirs(os.path.dirname(binomial_distribution_path), exist_ok=True)
            plot_binomial_bet_graph(wallet_profile.wallet_id, strategy_name, dice_address, stats,
                                    binomial_distribution_path)