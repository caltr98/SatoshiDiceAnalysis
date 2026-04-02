import os

from SatoshiDice.core import Strategy
from PlotFunctions import plot_flat_bet_graph, plot_binomial_bet_graph


class FlatBetOneLoss(Strategy):
    """
    Flat-bet streak detector. Consecutive bets within ±5% of each other are
    grouped into a streak. A streak is only kept if it contains at least one
    loss before the final bet — pure winning runs aren't interesting here.

    The ±5% band handles minor on-chain dust/rounding that would otherwise
    fragment what is effectively a constant-bet session.
    """

    def get_interesting_wallets(self, cur, limit_per_address, **kwargs):
        """
        Queries each address independently and returns a deduplicated, sorted
        list of wallet IDs. The per-address cap prevents one high-volume address
        from crowding out wallets from other addresses.
        """
        address_list = kwargs.get('address_list', [])

        # Set deduplicates wallets that played on multiple addresses in the list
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

            distinct_wallets.update(row[0] for row in cur.fetchall())

        return sorted(list(distinct_wallets))

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Walks every transaction from this wallet to the target dice address,
        grouping consecutive bets within the ±5% flat-bet band into streaks.

        A streak breaks when the amount shifts significantly. The completed
        streak is saved if it meets min_length and passes _has_loss.
        Unlike the d'Alembert/Martingale variants, there's no start-with-loss
        constraint — any bet can open a streak.
        """
        min_length   = kwargs.get('min_length', 3)
        dice_address = kwargs.get('dice_address')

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

        # Streak detection state
        flat_bet_streaks = []
        current_streak   = []
        prev_amount      = None

        cur.execute("SELECT less_than FROM dice_chances WHERE address = ?", (dice_address,))
        less_than = cur.fetchone()[0]

        for tx_date, sent_amount, txid, block_height, block_pos in tx_info:

            if sent_amount is None:
                continue

            secret = secret_key_helper.find_lucky_number_with_retry(tx_date, txid, dice_address)

            if secret == -1:
                continue

            current_win = secret_key_helper.find_winner(secret, less_than)

            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount, block_height, block_pos)

            if prev_amount is None:
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
                prev_amount = sent_amount
                continue

            # ±5% band around the previous bet amount
            lower_bound = prev_amount * 0.95
            upper_bound = prev_amount * 1.05

            if lower_bound <= sent_amount <= upper_bound:
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
            else:
                if len(current_streak) >= min_length and self._has_loss(current_streak):
                    flat_bet_streaks.append(current_streak)
                current_streak = [(tx_date, sent_amount, txid, current_win, block_height, block_pos)]

            prev_amount = sent_amount

        # Check the final in-progress streak
        if len(current_streak) >= min_length and self._has_loss(current_streak):
            flat_bet_streaks.append(current_streak)

        wallet_profile.record_streak(cur, dice_address, flat_bet_streaks)
        print(f'Done Flatbet for {wallet_profile.wallet_id} on {dice_address}')
        return wallet_profile

    def _has_loss(self, streak):
        """
        Returns True if any bet before the last one is a loss.
        The final bet is excluded — we only care about losses mid-streak.
        """
        return any(not bet[3] for bet in streak[:-1])

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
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