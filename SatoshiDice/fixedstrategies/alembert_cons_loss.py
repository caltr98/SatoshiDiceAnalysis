import os

from SatoshiDice.core import Strategy
from PlotFunctions import plot_alembert_graph, plot_binomial_bet_graph

# Variant: streaks must start with a loss AND contain at least two consecutive losses.

class AlembertConsLoss(Strategy):
    """
    D'Alembert streak detector with a stricter qualification filter:
    a streak is only kept if it starts with a loss and contains at least
    two consecutive losses somewhere before the final bet.

    The two-consecutive-losses requirement helps distinguish d'Alembert
    from Martingale — a pure Martingale run would double instead of
    adding one base unit, so the amount progression differs, but
    requiring consecutive losses adds a second layer of confirmation.
    """

    def amounts_match(self, a, b, tolerance=0.10):
        """
        Fuzzy BTC amount comparison with a 10% relative tolerance.
        Needed because on-chain amounts can have small rounding/dust differences
        that would break an exact equality check.
        """
        if b == 0:
            return a == 0
        return abs(a - b) / b <= tolerance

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
        applying the d'Alembert progression rules to group bets into streaks.

        A streak resets whenever the actual bet amount falls outside the 10%
        tolerance band around the expected d'Alembert amount. A completed streak
        is only saved if it meets min_length AND passes _has_two_consecutive_losses.
        Streaks must start with a loss — wins at position 0 are skipped.
        """
        min_length = kwargs.get('min_length', 3)
        dice_address = kwargs.get('dice_address')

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

        # Streak detection state
        alembert_streaks = []
        current_streak = []
        prev_win = None
        prev_amount = None
        base_bet_amount = None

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
                # Streaks must start with a loss — ignore opening wins
                if not current_win:
                    current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
                    prev_win = current_win
                    base_bet_amount = sent_amount
                    prev_amount = sent_amount
                continue

            # D'Alembert: +1 base unit after a loss, -1 after a win
            expected_btc = (prev_amount - base_bet_amount) if prev_win else (prev_amount + base_bet_amount)
            # Floor at base_bet_amount — the bet can't go below the opening unit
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
                continue  # skip prev_win/prev_amount update at the bottom

            prev_win = current_win
            prev_amount = sent_amount

        # Check the final in-progress streak
        if len(current_streak) >= min_length and self._has_two_consecutive_losses(current_streak):
            alembert_streaks.append(current_streak)

        wallet_profile.record_streak(cur, dice_address, alembert_streaks)
        print(f'Done Alembert for {wallet_profile.wallet_id} on {dice_address}')
        return wallet_profile

    def _has_two_consecutive_losses(self, streak):
        """
        Returns True if any two adjacent bets before the final one are both losses.
        The range stops at len-2 so index i+1 never touches the last element.
        """
        for i in range(len(streak) - 2):
            if not streak[i][3] and not streak[i + 1][3]:
                return True
        return False

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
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