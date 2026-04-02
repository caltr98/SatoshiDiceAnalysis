import os

from SatoshiDice.core import Strategy
from PlotFunctions import plot_martingale_graph, plot_binomial_bet_graph

# Variant: streaks must start with a loss.

class MartingaleStartWithLoss(Strategy):
    """
    Martingale streak detector. Streaks must open with a loss.

    Martingale rule: double the bet after a loss, reset to base unit after a win.
    A ±15% ratio tolerance on the expected amount handles on-chain rounding
    and dust — tighter than the d'Alembert variant because the doubling
    progression grows faster and small errors compound less.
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
        applying Martingale progression rules to group bets into streaks.

        Expected next bet: base_bet_amount after a win, prev_amount * 2 after a loss.
        A streak resets when the ratio of actual/expected falls outside [0.85, 1.15].
        Streaks must open with a loss — opening wins are silently skipped.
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
            return wallet_profile

        wallet_profile.total_bets_analyzed += len(tx_info)

        # Streak detection state
        martingale_streaks = []
        current_streak     = []
        prev_amount        = None
        prev_win           = None
        base_bet_amount    = None

        cur.execute('SELECT less_than FROM dice_chances WHERE address = ?', (dice_address,))
        less_than = cur.fetchone()[0]

        for tx_date, sent_amount, txid, block_height, block_pos in tx_info:

            if sent_amount is None:
                continue

            secret = secret_key_helper.find_lucky_number_with_retry(tx_date, txid, dice_address)

            if secret == -1:
                continue

            current_win = secret_key_helper.find_winner(secret, less_than)

            # record_bet tracks the general win rate across the whole visit,
            # independent of whether this bet ends up inside a streak
            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount, block_height, block_pos)

            if prev_amount is None:
                # Streaks must start with a loss — ignore opening wins
                if not current_win:
                    current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
                    base_bet_amount = sent_amount
                    prev_amount     = sent_amount
                    prev_win        = current_win
                continue

            # Martingale: reset to base after a win, double after a loss
            expected = base_bet_amount if prev_win else prev_amount * 2

            # Ratio comparison handles proportional rounding better than absolute diff
            ratio = sent_amount / expected

            if 0.85 <= ratio <= 1.15:
                current_streak.append((tx_date, sent_amount, txid, current_win, block_height, block_pos))
            else:
                if len(current_streak) >= min_length:
                    martingale_streaks.append(current_streak)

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
        if len(current_streak) >= min_length:
            martingale_streaks.append(current_streak)

        print(f'Done Martingale for {wallet_profile.wallet_id} on {dice_address}')

        wallet_profile.record_streak(cur, dice_address, martingale_streaks)

        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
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