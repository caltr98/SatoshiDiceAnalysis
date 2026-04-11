import os

from SatoshiDice.core import Strategy


class FlatBet(Strategy):
    """
    Strategy implementation for detecting flat betting behaviour.

    A flat bettor wagers the same amount on every bet. This class identifies
    runs of consecutive bets where the amount stays within a ±5 % tolerance
    band, records those runs as streaks, and exports the associated graphs.

    The tolerance band accounts for minor on-chain amount variations (dust,
    rounding) that would otherwise break what is effectively a constant bet.
    """

    def get_interesting_wallets(self, cur, limit, **kwargs):
        """
        Returns the top wallet IDs that interacted with the target dice
        addresses, ranked directly from the filteredDice-enriched DB.
        """
        address_list = kwargs.get('address_list', [])
        offset = kwargs.get('offset', 0)
        return self._get_ranked_wallets(cur, limit, address_list=address_list, offset=offset)

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Core detection logic. Iterates over every transaction sent by the wallet
        to the target dice address and groups consecutive bets whose amounts stay
        within ±5 % of the previous bet into flat-bet streaks.

        A new streak begins whenever the amount drifts outside that band,
        and the previous streak is saved if it meets the minimum length threshold.
        """
        min_length   = kwargs.get('min_length', 6)
        dice_address = kwargs.get('dice_address')
        outcome_mode = kwargs.get('outcome_mode', 'hash')
        preloaded_tx_map = kwargs.get('preloaded_tx_map')

        if preloaded_tx_map is not None:
            tx_info = preloaded_tx_map.get(dice_address, [])
        elif outcome_mode == 'wager_table':
            tx_info = secret_key_helper.get_wager_table_bets(wallet_profile.wallet_id, dice_address)
        else:
            # Fetch all bets from this wallet to this dice address, oldest first
            query = """
                SELECT st.date, st.received_amount, st.txid, st.block_height, st.block_pos
                FROM satoshi_tx_received st
                JOIN satoshi_addresses sa ON st.txid = sa.txid
                WHERE st.received_from = ? AND sa.address LIKE ?
                ORDER BY st.date ASC
            """
            cur.execute(query, (wallet_profile.wallet_id, dice_address))
            tx_info = [
                (tx_date, sent_amount, txid, None, block_height, block_pos)
                for tx_date, sent_amount, txid, block_height, block_pos in cur.fetchall()
            ]

        if not tx_info:
            return None

        wallet_profile.total_bets_analyzed += len(tx_info)

        # --- Streak detection state ---
        flat_bet_streaks = []  # Completed streaks that met the minimum length
        current_streak   = []  # Bets accumulated in the streak being built
        prev_amount      = None  # Amount wagered on the previous bet

        for tx_date, sent_amount, txid, stored_win, block_height, block_pos in tx_info:

            if sent_amount is None:
                continue

            if outcome_mode == 'wager_table':
                current_win = stored_win
            else:
                outcome = secret_key_helper.resolve_bet_outcome(
                    tx_date,
                    txid,
                    dice_address,
                    outcome_mode=outcome_mode,
                )

                if outcome is None:
                    # Bet could not be resolved under the selected outcome mode
                    continue

                current_win = outcome['win']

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

        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        """
        Generates an interactive HTML graph of the flat-bet streak history
        for each dice address in the wallet's streak stats.
        """
        from PlotFunctions import plot_flat_bet_graph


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
        from PlotFunctions import plot_binomial_bet_graph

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
