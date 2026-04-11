from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import hmac
import sqlite3

import pandas as pd

from .db_api_interface_filtered import HelperInterface


@dataclass
class WagerContext:
    less_than: int
    out_amount: float
    pay_amount: float
    fee: float
    out_index: int
    next_tx: str
    wallet_id: str
    blockchain_win: bool

class SatoshiDiceLogic :
    """
    Reconstructs SatoshiDice's "Find Outcome" by reproducing the server's cryptographic roll logic.
    It combines on-chain transaction data with the historically published daily secret keys to
    verify bet outcomes, handling cases like network delays and key rotation.
    """
    def __init__(self, db_name, secret_key_path=None, filtered_dice_path="filteredDice.txt") :
        self.conn = sqlite3.connect(db_name)
        self.cur = self.conn.cursor()
        self.satoshi_helper = HelperInterface(db_name, filtered_dice_path, api_fallback=False)

        # Load the historically published SatoshiDice daily secret keys.
        # Stored as a dictionary for O(1) lookup by date string (YYYY-MM-DD).
        if secret_key_path:
            self.key_df = pd.read_csv(secret_key_path)
            self.secret_key_map = dict(zip(self.key_df['date'], self.key_df['secret_key']))
        else:
            self.key_df = pd.DataFrame(columns=['date', 'secret_key'])
            self.secret_key_map = {}

        # fee tracking
        self.match_fees = Counter()
        self.mismatch_fees = Counter()

        # Tracking how many days we have to go back to fix a mismatch
        self.days_back_to_fix = Counter()

    def reset_internal_counters(self) :
        """Resets the internal counters in order to not have wrong data"""
        self.match_fees = Counter()
        self.mismatch_fees = Counter()
        self.days_back_to_fix = Counter()

    def get_out_idx(self, target_address, txid) :
        """
        Retrieves the specific output index (vout) for the bet.
        This became necessary after SatoshiDice upgraded their protocol to prevent duplicate hashes.
        """
        self.satoshi_helper.process_tx(txid)

        find_outputs_q = f"""
                          SELECT out_index
                          FROM outputs
                          WHERE og_txid = ? AND address = ?
                          """

        self.cur.execute(find_outputs_q, (txid, target_address))
        index = self.cur.fetchone()

        if index is not None :
            return index[0]

        else :
            print(f'Warning: No output index found for txid {txid} and address {target_address}')
            return None

    def hmac_sha512(self, key, message) :
        """Standard HMAC-SHA512 implementation required by the SatoshiDice provably fair algorithm."""
        if isinstance(key, str):
            key = key.encode('utf-8')

        # Same
        if isinstance(message, str):
            message = message.encode('utf-8')

        # Calculates Hash and returns as hex string
        return hmac.new(key, message, hashlib.sha512).hexdigest()

    def find_lucky_number_no_retry(self, date, txid, target_address) :
        """
        Calculates the lucky number (0-65535) for a given bet.
        """
        date_key = str(date)[:10]

        # Before Jan 2, 2013, the hash message was just the txid.
        # After this date, SatoshiDice appended the output index (txid:vout) to handle
        # multiple bets in a single transaction.
        if date_key > '2013-01-02' :

            out_index = self.get_out_idx(target_address, txid)
            txid = f'{txid}:{out_index}'

        secret = self.secret_key_map.get(date_key, None)

        if secret and isinstance(secret, (str, bytes, bytearray)) :

            result = self.hmac_sha512(secret, txid)

            # SatoshiDice uses the first 4 hex characters (2 bytes) of the hash
            first_bytes = result[:4]
            lucky_number = int(first_bytes, 16)

            return lucky_number

        else :

            return -1

    def _get_wager_context(self, txid, target_address):
        """
        Resolves the local on-chain context for a wager.
        Returns None when the transaction is missing, refunded, or otherwise not
        a valid wager for analysis.
        """
        self.satoshi_helper.process_tx(txid)

        self.cur.execute("""
                         SELECT less_than
                         FROM dice_chances
                         WHERE address = ?
                         """, (target_address,))
        row = self.cur.fetchone()
        if not row:
            return None
        less_than = row[0]

        self.cur.execute("""
                         SELECT next_tx, amount, out_index
                         FROM outputs
                         WHERE og_txid = ?
                           AND address = ?
                         """, (txid, target_address))
        row = self.cur.fetchone()
        if not row:
            return None

        next_tx, out_amount, out_index = row
        if not next_tx or out_amount in (None, 0):
            return None

        self.cur.execute("""
                         SELECT received_from
                         FROM satoshi_tx_received
                         WHERE txid = ?
                         """, (txid,))
        wallet_row = self.cur.fetchone()
        if not wallet_row:
            return None

        wallet_id = wallet_row[0]

        self.cur.execute("""
                         SELECT sent_amount
                         FROM satoshi_tx_sent
                         WHERE txid = ?
                           AND sent_to = ?
                         """, (next_tx, wallet_id))
        payout_row = self.cur.fetchone()
        pay_amount = payout_row[0] if payout_row else 0.0

        self.cur.execute("""
                            SELECT sent_amount
                            FROM satoshi_tx_sent
                            WHERE txid = ?
                              AND sent_to = '(fee)'
                            """, (next_tx,))
        fee_row = self.cur.fetchone()
        fee = fee_row[0] if fee_row else 0.0

        ratio = pay_amount / out_amount
        if 0.95 <= ratio <= 1.05:
            return None

        return WagerContext(
            less_than=less_than,
            out_amount=out_amount,
            pay_amount=pay_amount,
            fee=fee,
            out_index=out_index,
            next_tx=next_tx,
            wallet_id=wallet_id,
            blockchain_win=(pay_amount > out_amount),
        )

    def get_wager_event(self, txid, target_address):
        """
        Returns one materialized wager_events row for a specific bet txid/address.
        """
        self.cur.execute(
            """
            SELECT
                we.bet_txid,
                we.bet_amount,
                we.payout_amount,
                we.blockchain_win,
                dc.less_than,
                we.algo1_lucky_number,
                we.algo1_win,
                we.algo1_is_same_day_key,
                we.algo2_lucky_number,
                we.algo2_win,
                we.algo2_is_same_day_key
            FROM wager_events we
            LEFT JOIN dice_chances dc ON dc.address = we.dice_address
            WHERE we.bet_txid = ? AND we.dice_address = ?
            """,
            (txid, target_address),
        )
        row = self.cur.fetchone()
        if not row:
            return None

        return {
            'bet_txid': row[0],
            'bet_amount': row[1],
            'payout_amount': row[2],
            'blockchain_win': bool(row[3]),
            'less_than': row[4],
            'algo1_lucky_number': row[5],
            'algo1_win': None if row[6] is None else bool(row[6]),
            'algo1_is_same_day_key': None if row[7] is None else bool(row[7]),
            'algo2_lucky_number': row[8],
            'algo2_win': None if row[9] is None else bool(row[9]),
            'algo2_is_same_day_key': None if row[10] is None else bool(row[10]),
        }

    def get_wager_table_bets(self, wallet_id, target_address):
        """
        Returns wager_events rows for one wallet/dice-address pair in chronological order.
        """
        if not target_address:
            return []

        self.cur.execute(
            """
            SELECT
                we.bet_date,
                we.bet_amount,
                we.bet_txid,
                we.blockchain_win,
                we.block_height,
                st.block_pos
            FROM wager_events we
            LEFT JOIN satoshi_tx_received st ON st.txid = we.bet_txid
            WHERE we.wallet_id = ?
              AND we.dice_address = ?
            ORDER BY
                we.bet_date ASC,
                COALESCE(we.block_height, st.block_height) ASC,
                COALESCE(st.block_pos, -1) ASC,
                we.bet_txid ASC
            """,
            (wallet_id, target_address),
        )
        return [
            (
                row[0],
                row[1],
                row[2],
                bool(row[3]),
                row[4],
                row[5],
            )
            for row in self.cur.fetchall()
        ]

    def resolve_bet_outcome(self, date, txid, target_address, outcome_mode='hash'):
        """
        Resolves a bet outcome using either the blockchain payout rule or the
        SatoshiDice lucky-number rule.
        Returns None when the wager is invalid or cannot be resolved.
        """
        if outcome_mode == 'wager_table':
            wager_event = self.get_wager_event(txid, target_address)
            if wager_event is None:
                return None

            return {
                'win': wager_event['blockchain_win'],
                'less_than': wager_event['less_than'],
                'lucky_number': None,
                'algo1_lucky_number': wager_event['algo1_lucky_number'],
                'algo1_win': wager_event['algo1_win'],
                'algo1_is_same_day_key': wager_event['algo1_is_same_day_key'],
                'algo2_lucky_number': wager_event['algo2_lucky_number'],
                'algo2_win': wager_event['algo2_win'],
                'algo2_is_same_day_key': wager_event['algo2_is_same_day_key'],
            }

        wager_context = self._get_wager_context(txid, target_address)
        if wager_context is None:
            return None

        if outcome_mode == 'blockchain':
            return {
                'win': wager_context.blockchain_win,
                'less_than': wager_context.less_than,
                'lucky_number': None,
            }

        if outcome_mode != 'hash':
            raise ValueError(
                f"Unsupported outcome_mode: {outcome_mode}. Expected 'hash', 'blockchain', or 'wager_table'."
            )

        lucky_number = self.find_lucky_number_with_retry(
            date,
            txid,
            target_address,
            wager_context=wager_context,
        )
        if lucky_number == -1:
            return None

        return {
            'win': self.find_winner(lucky_number, wager_context.less_than),
            'less_than': wager_context.less_than,
            'lucky_number': lucky_number,
        }

    def old_find_lucky_number(self, date, txid) :
        """
        Logic that does not account for the 2013-01-02 protocol upgrade.
        Needed to create error graph
        """

        date_key = str(date)[:10]

        secret = self.secret_key_map.get(date_key, None)

        if secret and isinstance(secret, (str, bytes, bytearray)) :

            result = self.hmac_sha512(secret, txid)

            first_bytes = result[:4]
            lucky_number = int(first_bytes, 16)

            return lucky_number

        else :

            return -1

    def find_lucky_number_with_retry(self, date, txid, target_address, wager_context=None):
        """
        The core logic for verifying bets. It checks the mathematical
        HMAC result with the actual on-chain payout. If they disagree, it uses the previous
        day key to account for timezones, mempool delays, or late server key rotations.
        """
        date_key = str(date)[:10]
        tx_datetime = datetime.strptime(date_key, '%Y-%m-%d')
        wager_context = wager_context or self._get_wager_context(txid, target_address)
        if wager_context is None:
            return -1

        out_index = wager_context.out_index

        # Format the message based on the historical protocol rules
        if date_key > '2013-01-02':
            txid_with_idx = f'{txid}:{out_index}'
        else:
            txid_with_idx = txid
        less_than = wager_context.less_than
        fee = wager_context.fee
        blockchain_win = wager_context.blockchain_win

        # try current day hash
        secret = self.secret_key_map.get(date_key, None)

        if not secret or not isinstance(secret, (str, bytes, bytearray)):
            return -1

        result = self.hmac_sha512(secret, txid_with_idx)
        lucky_number = int(result[:4], 16)
        algo_win = self.find_winner(lucky_number, less_than)

        # If our math matches the blockchain, we found the right key.
        if algo_win == blockchain_win :
            self.match_fees[fee] += 1
            return lucky_number

        # If the math disagrees with the blockchain, the server likely used a previous day's key.
        # This happens if a transaction sat unconfirmed (e.g. low fees), or the wager was placed near a key rotation (around midnight UTC).
        for days_back in range(1, 14) :

            prev_day = (tx_datetime - timedelta(days=days_back)).strftime('%Y-%m-%d')
            prev_secret = self.secret_key_map.get(prev_day, None)

            if not prev_secret or not isinstance(prev_secret, (str, bytes, bytearray)):
                continue

            # Need to re-evaluate protocol rules for the historical date we are checking
            if prev_day > '2013-01-02':
                prev_txid = txid_with_idx
            else:
                prev_txid = txid

            prev_result = self.hmac_sha512(prev_secret, prev_txid)
            prev_lucky_number = int(prev_result[:4], 16)
            prev_algo_win = self.find_winner(prev_lucky_number, less_than)

            if prev_algo_win == blockchain_win:
                self.mismatch_fees[fee] += 1
                self.days_back_to_fix[days_back] += 1
                return prev_lucky_number

        # If all 14 days fail, default back to the current day's number
        # (Likely an error from Satoshi Dice's part, but we return the closest guess)
        self.mismatch_fees[fee] += 1
        return lucky_number

    def find_winner(self, secret_num, less_than) :
        """A bet is won if the calculated 2-byte hash integer is strictly less than the 1dice treshold."""
        return secret_num < less_than

    def close(self):
        self.satoshi_helper.close()
        self.conn.close()
