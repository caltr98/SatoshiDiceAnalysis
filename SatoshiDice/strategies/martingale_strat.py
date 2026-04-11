import os

from SatoshiDice.core import Strategy
from SatoshiDice.core.dice_dict import dice_chances


class Martingale(Strategy):
    """
    Strategy implementation for detecting the Martingale betting system.

    In this mixed-address variant, a player's wagers are treated as one
    chronological sequence across the selected SatoshiDice addresses. After a
    loss, the expected next stake is computed from the previous bet's
    multiplier and the current bet's address multiplier so the progression can
    continue even when the player switches addresses. After a win, the stake
    resets to the base unit.

    A ±20 % ratio tolerance is used when comparing the actual bet to the
    expected amount, to accommodate on-chain rounding and dust differences.
    """

    uses_mixed_address_sequences = True

    @staticmethod
    def _sort_key(entry):
        tx_date, _, txid, _, block_height, block_pos, *_ = entry
        return (
            tx_date,
            block_height if block_height is not None else float("inf"),
            block_pos if block_pos is not None else float("inf"),
            txid,
        )

    @staticmethod
    def _expected_after_loss(prev_amount, prev_mult, current_mult):
        if current_mult is None or current_mult <= 1.0:
            return prev_amount * 2.0
        if prev_mult is None or prev_mult <= 0.0:
            return prev_amount * (current_mult / (current_mult - 1.0))
        return prev_amount * prev_mult / (current_mult - 1.0)

    def _load_mixed_tx_info(self, wallet_profile, cur, secret_key_helper, address_list, outcome_mode, preloaded_tx_map):
        addresses_to_process = list(address_list or [])
        tx_info = []

        if preloaded_tx_map is not None:
            if not addresses_to_process:
                addresses_to_process = list(preloaded_tx_map.keys())

            for address in addresses_to_process:
                mult = float(dice_chances.get(address, {}).get('mult', 2.0))
                for tx_date, sent_amount, txid, stored_win, block_height, block_pos in preloaded_tx_map.get(address, []):
                    tx_info.append((tx_date, sent_amount, txid, bool(stored_win), block_height, block_pos, address, mult))
            tx_info.sort(key=self._sort_key)
            return tx_info

        if outcome_mode == 'wager_table':
            params = [wallet_profile.wallet_id]
            address_clause = ""
            if addresses_to_process:
                placeholders = ",".join("?" for _ in addresses_to_process)
                address_clause = f" AND we.dice_address IN ({placeholders})"
                params.extend(addresses_to_process)

            cur.execute(
                f"""
                SELECT
                    we.bet_date,
                    we.bet_amount,
                    we.bet_txid,
                    we.blockchain_win,
                    COALESCE(we.block_height, st.block_height) AS block_height,
                    st.block_pos,
                    we.dice_address
                FROM wager_events we
                LEFT JOIN satoshi_tx_received st ON st.txid = we.bet_txid
                WHERE we.wallet_id = ?
                {address_clause}
                ORDER BY
                    we.bet_date ASC,
                    COALESCE(we.block_height, st.block_height) ASC,
                    COALESCE(st.block_pos, -1) ASC,
                    we.bet_txid ASC
                """,
                tuple(params),
            )
            for tx_date, sent_amount, txid, stored_win, block_height, block_pos, address in cur.fetchall():
                mult = float(dice_chances.get(address, {}).get('mult', 2.0))
                tx_info.append((tx_date, sent_amount, txid, bool(stored_win), block_height, block_pos, address, mult))
            return tx_info

        params = [wallet_profile.wallet_id]
        address_clause = ""
        if addresses_to_process:
            placeholders = ",".join("?" for _ in addresses_to_process)
            address_clause = f" AND sa.address IN ({placeholders})"
            params.extend(addresses_to_process)

        cur.execute(
            f"""
            SELECT st.date, st.received_amount, st.txid, sa.address, st.block_height, st.block_pos
            FROM satoshi_tx_received st
            JOIN satoshi_addresses sa ON st.txid = sa.txid
            WHERE st.received_from = ?
            {address_clause}
            ORDER BY st.date ASC, st.block_height ASC, st.block_pos ASC, st.txid ASC
            """,
            tuple(params),
        )
        for tx_date, sent_amount, txid, address, block_height, block_pos in cur.fetchall():
            outcome = secret_key_helper.resolve_bet_outcome(
                tx_date,
                txid,
                address,
                outcome_mode=outcome_mode,
            )
            if outcome is None:
                continue
            mult = float(dice_chances.get(address, {}).get('mult', 2.0))
            tx_info.append((tx_date, sent_amount, txid, outcome['win'], block_height, block_pos, address, mult))

        return tx_info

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
        Core detection logic. Iterates over one mixed-address chronological bet
        stream for the wallet and groups consecutive bets that follow the
        multiplier-aware Martingale rule into streaks.

        After a win the expected next bet is the base unit; after a loss the
        expected next bet is derived from the previous bet's multiplier and the
        current bet's address multiplier. A new streak begins whenever the
        actual amount falls outside the ±15 % tolerance band around the
        expected value, and the previous streak is saved if it meets the
        minimum length threshold.
        """
        min_length   = kwargs.get('min_length', 3)
        address_list = kwargs.get('address_list')
        outcome_mode = kwargs.get('outcome_mode', 'hash')
        preloaded_tx_map = kwargs.get('preloaded_tx_map')
        tx_info = self._load_mixed_tx_info(
            wallet_profile,
            cur,
            secret_key_helper,
            address_list,
            outcome_mode,
            preloaded_tx_map,
        )

        if not tx_info:
            return wallet_profile

        wallet_profile.total_bets_analyzed += len(tx_info)

        # --- Streak detection state ---
        martingale_streaks = []  # Completed streaks that met the minimum length
        current_streak     = []  # Bets accumulated in the streak being built
        prev_amount        = None  # Amount wagered on the previous bet
        prev_win           = None  # Outcome of the previous bet (True/False)
        prev_mult          = None  # Multiplier of the previous bet's address
        base_bet_amount    = None  # The unit size inferred from the first bet in a streak

        for tx_date, sent_amount, txid, current_win, block_height, block_pos, current_address, current_mult in tx_info:

            if sent_amount is None:
                continue

            # Record the bet in the wallet's general visit stats, this let's us find
            # the general winrate for a Wallet during the strategy visit
            wallet_profile.record_bet(cur, current_address, current_win, sent_amount, block_height, block_pos)

            current_entry = (
                tx_date,
                sent_amount,
                txid,
                current_win,
                block_height,
                block_pos,
                current_address,
                current_mult,
            )

            if prev_amount is None:
                # First bet of a new streak: initialize the base unit and state
                current_streak.append(current_entry)
                base_bet_amount = sent_amount
                prev_amount     = sent_amount
                prev_win        = current_win
                prev_mult       = current_mult
                continue

            # Reset to base after a win; after a loss, scale by the
            # address-specific recovery factor derived from the payout multiplier.
            if prev_win:
                expected = base_bet_amount
            else:
                expected = self._expected_after_loss(prev_amount, prev_mult, current_mult)

            # Compare actual to expected via ratio to handle proportional rounding
            ratio = sent_amount / expected

            if 0.85 <= ratio <= 1.15:
                # Amount is within ±15 % of expectation — extend the current streak
                current_streak.append(current_entry)
            else:
                # Pattern broken — save streak if long enough, then start a new one
                if len(current_streak) >= min_length:
                    martingale_streaks.append(current_streak)

                current_streak  = [current_entry]
                base_bet_amount = sent_amount  # Reset the base unit for the new streak

            prev_amount = sent_amount
            prev_win    = current_win
            prev_mult   = current_mult

        # Checks if final in-progress streak is valid
        if len(current_streak) >= min_length:
            martingale_streaks.append(current_streak)

        # Saves all detected streaks into the wallet profile's streak stats
        wallet_profile.record_streak(
            cur,
            self.mixed_sequence_label,
            martingale_streaks,
            metadata={
                'chance': None,
                'mult': None,
                'less_than': None,
                'uses_mixed_addresses': True,
            },
        )

        return wallet_profile

    def create_graph(self, wallet_profile, strategy_name, base_save_path):
        # Mixed-address progression detection does not emit per-address wallet graphs.
        return None

    def plot_binomial(self, wallet_profile, strategy_name, base_save_path):
        # Mixed-address progression detection does not emit per-address wallet plots.
        return None
