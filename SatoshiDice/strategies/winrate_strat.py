import os

from SatoshiDice.core import Strategy, PlayerDiceProfile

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
        offset = kwargs.get('offset', 0)
        return self._get_ranked_wallets(cur, limit, offset=offset)

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Iterates over every transaction sent by the wallet, resolves the
        server secret for each bet, determines the outcome, and records it
        in the wallet's visit_stats via record_bet.

        Unlike the pattern-based strategies, no streak state is maintained —
        each bet is evaluated independently and all bets are kept.
        """
        outcome_mode = kwargs.get('outcome_mode', 'hash')
        target_address = kwargs.get('dice_address')
        preloaded_tx_map = kwargs.get('preloaded_tx_map')

        if preloaded_tx_map is not None:
            if target_address:
                address_items = [(target_address, preloaded_tx_map.get(target_address, []))]
            else:
                address_items = sorted(preloaded_tx_map.items())

            total_bets = sum(len(tx_rows) for _, tx_rows in address_items)
            if total_bets == 0:
                return wallet_profile

            wallet_profile.total_bets_analyzed += total_bets

            for dice_address, tx_rows in address_items:
                for _, sent_amount, _, stored_win, block_height, block_pos in tx_rows:
                    if sent_amount is None:
                        continue
                    wallet_profile.record_bet(cur, dice_address, stored_win, sent_amount, block_height, block_pos)

            return wallet_profile

        query = """
            SELECT st.date, st.received_amount, st.txid, sa.address, dc.less_than, st.block_height, st.block_pos
            FROM satoshi_tx_received st
            JOIN satoshi_addresses sa ON st.txid = sa.txid
            JOIN dice_chances dc ON sa.address = dc.address
            WHERE st.received_from = ?
        """
        params = [wallet_profile.wallet_id]
        if target_address:
            query += " AND sa.address = ?"
            params.append(target_address)
        query += " ORDER BY st.date ASC, st.block_height ASC, st.block_pos ASC, st.txid ASC"
        cur.execute(query, tuple(params))
        tx_info = cur.fetchall()

        if not tx_info:
            return wallet_profile

        wallet_profile.total_bets_analyzed += len(tx_info)

        for tx_date, sent_amount, txid, dice_address, less_than, block_height, block_pos in tx_info:
            if sent_amount is None:
                continue

            if outcome_mode == 'wager_table':
                outcome = secret_key_helper.get_wager_event(txid, dice_address)
                if outcome is None:
                    continue
                current_win = outcome['blockchain_win']
            elif outcome_mode == 'blockchain':
                outcome = secret_key_helper.resolve_bet_outcome(
                    tx_date,
                    txid,
                    dice_address,
                    outcome_mode=outcome_mode,
                )
                if outcome is None:
                    continue
                current_win = outcome['win']
            else:
                secret = secret_key_helper.find_lucky_number_with_retry(tx_date, txid, dice_address)
                if secret == -1:
                    continue
                current_win = secret_key_helper.find_winner(secret, less_than)

            wallet_profile.record_bet(cur, dice_address, current_win, sent_amount, block_height, block_pos)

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
        from PlotFunctions import plot_binomial_bet_graph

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
