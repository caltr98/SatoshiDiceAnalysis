from SatoshiDice.strategies.alembert_strat import Alembert


class AlembertConsLoss(Alembert):
    """
    Stricter d'Alembert detector.

    This variant uses the same mixed-address, multiplier-aware progression as
    ``Alembert``, but it only keeps streaks that start with a loss and contain
    at least two consecutive losses. Opening wins are ignored rather than used
    as streak seeds.
    """

    @staticmethod
    def _has_two_consecutive_losses(streak):
        return any(
            not streak[index][3] and not streak[index + 1][3]
            for index in range(len(streak) - 1)
        )

    def _accept_streak(self, streak, min_length, has_loss_triggered_increase, has_win_triggered_decrease):
        if not super()._accept_streak(
            streak,
            min_length,
            has_loss_triggered_increase,
            has_win_triggered_decrease,
        ):
            return False
        if not streak or streak[0][3]:
            return False
        if not self._has_two_consecutive_losses(streak):
            return False
        return True

    def analyze(self, wallet_profile, cur, secret_key_helper, **kwargs):
        """
        Group bets into d'Alembert streaks that start with a loss and include
        at least two consecutive losses.
        """
        min_length = kwargs.get('min_length', 6)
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

        alembert_streaks = []
        current_streak = []
        prev_win = None
        current_level = None
        base_profit_unit = None
        has_loss_triggered_increase = False
        has_win_triggered_decrease = False

        def start_new_streak(entry):
            nonlocal current_streak, prev_win, current_level, base_profit_unit
            nonlocal has_loss_triggered_increase, has_win_triggered_decrease

            current_streak = [entry]
            prev_win = entry[3]
            current_level = 1
            base_profit_unit = self._profit_unit(entry[1], entry[7])
            has_loss_triggered_increase = False
            has_win_triggered_decrease = False

        def reset_streak():
            nonlocal current_streak, prev_win, current_level, base_profit_unit
            nonlocal has_loss_triggered_increase, has_win_triggered_decrease

            current_streak = []
            prev_win = None
            current_level = None
            base_profit_unit = None
            has_loss_triggered_increase = False
            has_win_triggered_decrease = False

        for tx_date, sent_amount, txid, current_win, block_height, block_pos, current_address, current_mult in tx_info:
            if sent_amount is None:
                continue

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
                if not current_win:
                    start_new_streak(current_entry)
                continue

            next_level = max(1, current_level - 1) if prev_win else current_level + 1
            expected_btc = self._expected_for_level(next_level, current_mult, base_profit_unit)

            if self.amounts_match(sent_amount, expected_btc):
                current_streak.append(current_entry)
                if prev_win and next_level < current_level:
                    has_win_triggered_decrease = True
                elif not prev_win and next_level > current_level:
                    has_loss_triggered_increase = True
                current_level = next_level
                prev_win = current_win
                continue

            if self._accept_streak(
                current_streak,
                min_length,
                has_loss_triggered_increase,
                has_win_triggered_decrease,
            ):
                alembert_streaks.append(current_streak)

            if current_win:
                reset_streak()
            else:
                start_new_streak(current_entry)

        if self._accept_streak(
            current_streak,
            min_length,
            has_loss_triggered_increase,
            has_win_triggered_decrease,
        ):
            alembert_streaks.append(current_streak)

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
