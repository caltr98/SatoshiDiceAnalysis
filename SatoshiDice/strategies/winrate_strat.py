import os

from SatoshiDice.core import Strategy, PlayerDiceProfile
from PlotFunctions import plot_binomial_bet_graph

class WinrateFinder(Strategy):
    """
    Strategy implementation for measuring raw win rates across all bets.

    Unlike the other strategies (Martingale, Alembert, etc.), WinrateFinder
    does not look for a specific betting pattern. Instead it processes every
    bet made by a wallet — regardless of amount or sequence — and records the
    outcome against each dice address. The resulting visit_stats can then be
    compared against the expected win probability to identify statistically
    anomalous wallets.

    There is no streak detection here, so create_graph is a no-op and
    plot_binomial uses visit_stats rather than streak_stats.
    """

    def get_interesting_wallets(self, cur, limit, **kwargs):
        """
        Returns the top wallet IDs by total bet count, capped at limit.
        No address filtering is applied because this strategy analyses all
        dice addresses a wallet has interacted with.
        """
        cur.execute("""
            SELECT wallet_id
            FROM top_player_wallets
            ORDER BY total_bets DESC
            LIMIT ?
        """, (limit,))
        return [row[0] for row in cur.fetchall()]

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Iterates over every transaction sent by the wallet, resolves the
        server secret for each bet, determines the outcome, and records it
        in the wallet's visit_stats via record_bet.

        Unlike the pattern-based strategies, no streak state is maintained —
        each bet is evaluated independently and all bets are kept.
        """
        # Fetch all bets sent by this wallet across all dice addresses
        query = """
            SELECT st.date, st.received_amount, st.txid, st.block_height, st.block_pos
            FROM satoshi_tx_received st
            JOIN satoshi_addresses sa ON st.txid = sa.txid
            WHERE st.received_from = ?
        """
        cur.execute(query, (wallet_profile.wallet_id,))
        tx_info = cur.fetchall()

        if not tx_info:
            return

        for tx_date, sent_amount, txid in tx_info:

            # Look up the dice address and its winning threshold for this specific TX
            query = """
                SELECT sa.address, dc.less_than
                FROM satoshi_addresses sa
                JOIN dice_chances dc ON sa.address = dc.address
                WHERE txid = ?
            """
            cur.execute(query, (txid,))
            row          = cur.fetchone()
            dice_address = row[0]
            less_than    = row[1]

            # Resolve the server's secret number for this transaction
            secret = secret_key_helper.find_lucky_number_with_retry(tx_date, txid, dice_address)

            if secret == -1:
                # Secret could not be verified — skip this bet
                continue

            current_win = secret_key_helper.find_winner(secret, less_than)

            # Record the bet outcome in the wallet's general visit stats
            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount)

        print(f'Done Winrate for {wallet_profile.wallet_id}')
        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        # WinrateFinder has no streak-based graph to produce
        pass

    def plot_binomial(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates a binomial distribution overlay plot for each dice address
        in the wallet's visit_stats, comparing observed win rate against the
        expected distribution for that address's win probability.
        """

        for dice_address, stats in wallet_profile.visit_stats.items():
            binomial_distribution_path = os.path.join(
                base_save_path,
                'WalletID Analysis',
                'winrate',
                wallet_profile.wallet_id,
                dice_address,
                f'{wallet_profile.wallet_id}_binomial.html'
            )
            os.makedirs(os.path.dirname(binomial_distribution_path), exist_ok=True)
            plot_binomial_bet_graph(wallet_profile.wallet_id, strategy_name, dice_address, stats,
                                    binomial_distribution_path)