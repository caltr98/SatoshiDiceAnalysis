import os

from SatoshiDice.core import Strategy
from SatoshiDice.core.dice_dict import dice_chances


class Alembert(Strategy):
    """
    Strategy implementation for detecting the d'Alembert betting system.

    In this mixed-address variant, a player's wagers are treated as one
    chronological sequence across the selected SatoshiDice addresses. The
    detector tracks a progression level and a fixed profit unit derived from
    the first bet in a streak, then recomputes the expected stake from the
    current bet's address multiplier so the progression can continue when the
    player switches addresses.
    """

    uses_mixed_address_sequences = True

    @staticmethod
    def _profit_unit(amount, mult):
        mult = float(mult if mult is not None else 2.0)
        if mult <= 1.0:
            return float(amount)
        return float(amount) * (mult - 1.0)

    @staticmethod
    def _expected_for_level(level, current_mult, base_profit_unit):
        mult = float(current_mult if current_mult is not None else 2.0)
        if mult <= 1.0:
            return float(level) * float(base_profit_unit)
        return float(level) * float(base_profit_unit) / (mult - 1.0)

    @staticmethod
    def _is_martingale_streak(streak, tolerance=0.15):
        if len(streak) < 2:
            return False

        from SatoshiDice.strategies.martingale_strat import Martingale

        base_bet_amount = None
        prev_amount = None
        prev_win = None
        prev_mult = None

        for _, sent_amount, _, current_win, _, _, _, current_mult in streak:
            if sent_amount is None:
                return False

            if prev_amount is None:
                base_bet_amount = sent_amount
                prev_amount = sent_amount
                prev_win = current_win
                prev_mult = current_mult
                continue

            expected = (
                base_bet_amount
                if prev_win else
                Martingale._expected_after_loss(prev_amount, prev_mult, current_mult)
            )

            if expected == 0:
                return False

            ratio = sent_amount / expected
            if not (1.0 - tolerance <= ratio <= 1.0 + tolerance):
                return False

            prev_amount = sent_amount
            prev_win = current_win
            prev_mult = current_mult

        return True

    def _accept_streak(self, streak, min_length, has_loss_triggered_increase, has_win_triggered_decrease):
        if len(streak) < min_length:
            return False
        if not has_loss_triggered_increase:
            return False
        if not has_win_triggered_decrease:
            return False
        if self._is_martingale_streak(streak):
            return False
        return True

    @staticmethod
    def _sort_key(entry):
        tx_date, _, txid, _, block_height, block_pos, *_ = entry
        return (
            tx_date,
            block_height if block_height is not None else float("inf"),
            block_pos if block_pos is not None else float("inf"),
            txid,
        )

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

    def amounts_match(self, a, b, tolerance=0.15):
        """
        Comparison for two BTC amounts.

        On-chain amounts can differ slightly from the next bet due
        to rounding or dust, so an exact amount check would miss valid streaks.
        Returns True if the relative difference between a and b is within tolerance (15%).
        """
        if b == 0:
            return a == 0
        return abs(a - b) / abs(b) <= tolerance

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
        multiplier-aware d'Alembert progression into streaks.

        The first bet in a streak defines a one-unit target profit. After each
        loss the progression level increases by one; after each win it drops by
        one but never below the base level. For each subsequent bet, the
        expected stake is recomputed as:

            level * base_profit_unit / (mult - 1)

        using the current bet's payout multiplier.
        """
        min_length   = kwargs.get('min_length', 6)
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
            return None

        wallet_profile.total_bets_analyzed += len(tx_info)

        # --- Streak detection state ---
        alembert_streaks = []   # Completed streaks that met the minimum length
        current_streak   = []   # Bets accumulated in the streak being built
        prev_win         = None # Outcome of the previous bet (True/False)
        current_level    = None # Progression level of the previous bet in the streak
        base_profit_unit = None # Net-profit target implied by the first bet in a streak
        has_loss_triggered_increase = False
        has_win_triggered_decrease = False

        for tx_date, sent_amount, txid, current_win, block_height, block_pos, current_address, current_mult in tx_info:

            if sent_amount is None:
                continue

            # Record the bet in the wallet's general visit stats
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

            if current_level is None:
                # First bet of a new streak: initialize the base level and profit unit
                current_streak.append(current_entry)
                prev_win         = current_win
                current_level    = 1
                base_profit_unit = self._profit_unit(sent_amount, current_mult)
                has_loss_triggered_increase = False
                has_win_triggered_decrease = False
                continue

            next_level = max(1, current_level - 1) if prev_win else current_level + 1
            expected_btc = self._expected_for_level(next_level, current_mult, base_profit_unit)

            if self.amounts_match(sent_amount, expected_btc):
                # Bet fits the pattern — extend the current streak
                current_streak.append(current_entry)
                if prev_win:
                    if next_level < current_level:
                        has_win_triggered_decrease = True
                else:
                    if next_level > current_level:
                        has_loss_triggered_increase = True
                current_level = next_level
            else:
                # Pattern broken — save the streak if long enough, then start a new one
                if self._accept_streak(
                    current_streak,
                    min_length,
                    has_loss_triggered_increase,
                    has_win_triggered_decrease,
                ):
                    alembert_streaks.append(current_streak)
                current_streak  = [current_entry]
                current_level = 1
                base_profit_unit = self._profit_unit(sent_amount, current_mult)
                has_loss_triggered_increase = False
                has_win_triggered_decrease = False

            prev_win = current_win

        # Don't forget the final in-progress streak
        if self._accept_streak(
            current_streak,
            min_length,
            has_loss_triggered_increase,
            has_win_triggered_decrease,
        ):
            alembert_streaks.append(current_streak)

        # Persist all detected streaks into the wallet profile's streak stats
        if alembert_streaks:
            wallet_profile.record_streak(
                cur,
                self.mixed_sequence_label,
                alembert_streaks,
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
