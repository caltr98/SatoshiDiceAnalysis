import os

from SatoshiDice.core import Strategy
from PlotFunctions import plot_alembert_graph, plot_binomial_bet_graph

"""
Same as base Alembert code,but now every streak has to start with a loss and contain 2 consecutive losses
"""

class AlembertConsLoss(Strategy):
    """
    Strategy implementation for detecting the d'Alembert betting system.

    In d'Alembert, a player increases their bet by one unit after a loss
    and decreases it by one unit after a win, using a fixed base unit.
    This class identifies runs of consecutive bets that follow that pattern,
    records the resulting streaks, and exports the associated graphs.
    """

    def amounts_match(self, a, b, tolerance=0.10):
        """
        Comparison for two BTC amounts.

        On-chain amounts can differ slightly from the next bet due
        to rounding or dust, so an exact amount check would miss valid streaks.
        Returns True if the relative difference between a and b is within tolerance (10%).
        """
        if b == 0:
            return a == 0
        return abs(a - b) / b <= tolerance

    def get_interesting_wallets(self, cur, limit, **kwargs):
        """
        Returns wallet IDs from the top-player table that interacted with
        the given dice addresses, ordered by wallet_id and capped at limit.
        """
        address_list = kwargs.get('address_list', [])
        # Build a parameterized IN clause to avoid SQL injection
        # Number of ? = number of addresses
        placeholders = ','.join('?' for _ in address_list)

        cur.execute(f"""
            SELECT DISTINCT wallet_id
            FROM top_player_wallets
            WHERE address IN ({placeholders})
            ORDER BY wallet_id
            LIMIT ?
        """, (*address_list, limit))

        return [row[0] for row in cur.fetchall()]

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Core detection logic. Iterates over every transaction sent by the wallet
        to the target dice address and groups consecutive bets that follow the
        d'Alembert progression into streaks.

        A new streak begins whenever a bet amount breaks the expected pattern,
        and the previous streak is saved if it meets the minimum length threshold
        AND contains at least two consecutive losses. (to distinguish d'Alembert
        from Martingale, which would double instead of adding one base unit).
        """
        min_length = kwargs.get('min_length', 3)
        dice_address = kwargs.get('dice_address')

        # Fetch all bets from this wallet to this dice address, oldest first
        query = """
                SELECT st.date, st.received_amount, st.txid, st.block_height, st.block_pos
                FROM satoshi_tx_received st
                         JOIN satoshi_addresses sa ON st.txid = sa.txid
                WHERE st.received_from = ? \
                  AND sa.address LIKE ?
                ORDER BY st.date ASC \
                """
        cur.execute(query, (wallet_profile.wallet_id, dice_address))
        tx_info = cur.fetchall()

        if not tx_info:
            return None

        wallet_profile.total_bets_analyzed += len(tx_info)

        # --- Streak detection state ---
        alembert_streaks = []  # Completed streaks that met the minimum length
        current_streak = []  # Bets accumulated in the streak being built
        prev_win = None  # Outcome of the previous bet (True/False)
        prev_amount = None  # Amount wagered on the previous bet
        base_bet_amount = None  # The unit size equal to the first bet in a streak

        # Look up the winning threshold for this dice address
        cur.execute("SELECT less_than FROM dice_chances WHERE address = ?", (dice_address,))
        less_than = cur.fetchone()[0]

        for tx_date, sent_amount, txid, block_height, block_pos in tx_info:

            if sent_amount is None:
                continue

            # Resolve the server's secret number for this transaction
            secret = secret_key_helper.find_lucky_number_with_retry(tx_date, txid, dice_address)

            if secret == -1:
                # Secret could not be verified, skip this bet
                continue

            current_win = secret_key_helper.find_winner(secret, less_than)

            # Record the bet in the wallet's general visit stats
            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount, block_height, block_pos)

            if prev_amount is None:
                # First bet of a new streak: initialize the base unit and state
                if not current_win:
                    current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
                    prev_win = current_win
                    base_bet_amount = sent_amount
                    prev_amount = sent_amount
                continue

            # d'Alembert rule: decrease by base unit after a win, increase after a loss
            expected_btc = (prev_amount - base_bet_amount) if prev_win else (prev_amount + base_bet_amount)
            # Enforce the d'Alembert floor: never drop below the base bet
            if expected_btc < base_bet_amount:
                expected_btc = base_bet_amount

            if self.amounts_match(sent_amount, expected_btc):
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
            else:
                if len(current_streak) >= min_length and self._has_two_consecutive_losses(current_streak):
                    alembert_streaks.append(current_streak)

                if not current_win:
                    current_streak = [(tx_date, sent_amount, txid, current_win, block_height, block_pos)]
                    base_bet_amount = sent_amount
                    prev_win = current_win
                    prev_amount = sent_amount
                else:
                    current_streak = []
                    base_bet_amount = None
                    prev_win = None
                    prev_amount = None
                continue  # skip the prev_win/prev_amount update at the bottom

            prev_win = current_win
            prev_amount = sent_amount

        if len(current_streak) >= min_length and self._has_two_consecutive_losses(current_streak):
            alembert_streaks.append(current_streak)

        # Persist all detected streaks into the wallet profile's streak stats
        wallet_profile.record_streak(cur, dice_address, alembert_streaks)
        print(f'Done Alembert for {wallet_profile.wallet_id} on {dice_address}')
        return wallet_profile

    def _has_two_consecutive_losses(self, streak):
        """Return True if the streak contains at least two consecutive losses."""
        for i in range(len(streak) - 1):
            if not streak[i][3] and not streak[i + 1][3]:  # index 3 is current_win
                return True
        return False

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates an interactive HTML graph of the d'Alembert streak history
        for each dice address in the wallet's streak stats.
        """

        for dice_address, stats in wallet_profile.streak_stats.items():
            graph_path = os.path.join(
                base_save_path,
                wallet_profile.wallet_id,
                strategy_name,
                'graphs',
                dice_address,
                f'{wallet_profile.wallet_id}_alembert.html'
            )
            os.makedirs(os.path.dirname(graph_path), exist_ok=True)
            plot_alembert_graph(stats.streak_history, graph_path)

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
                f'{wallet_profile.wallet_id}_alembert.html'
            )
            os.makedirs(os.path.dirname(binomial_distribution_path), exist_ok=True)
            plot_binomial_bet_graph(wallet_profile.wallet_id, strategy_name, dice_address, stats,
                                    binomial_distribution_path)