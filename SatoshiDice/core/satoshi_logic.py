from collections import Counter
from datetime import datetime, timedelta
import hashlib
import hmac
from .db_api_interface import *

class SatoshiDiceLogic :
    """
    Reconstructs SatoshiDice's "Find Outcome" by reproducing the server's cryptographic roll logic.
    It combines on-chain transaction data with the historically published daily secret keys to
    verify bet outcomes, handling cases like network delays and key rotation.
    """
    def __init__(self, db_name, secret_key_path) :
        self.conn = sqlite3.connect(db_name)
        self.cur = self.conn.cursor()
        self.satoshi_helper = HelperInterface(db_name)

        # Load the historically published SatoshiDice daily secret keys.
        # Stored as a dictionary for O(1) lookup by date string (YYYY-MM-DD).
        self.key_df = pd.read_csv(secret_key_path)
        self.secret_key_map = dict(zip(self.key_df['date'], self.key_df['secret_key']))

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

    def old_find_lucky_number(self, date, txid) :
        """
        Logic that does not account for the 2013-01-02 protocol upgrade.
        Needed to create error graph
        """

        date_key = str(date)[:10]
        secret = self.secret_key_map.get(date_key, None)

        if secret and isinstance(secret, (str, bytes, bytearray)):
            result = self.hmac_sha512(secret, txid)
            first_bytes = result[:4]
            lucky_number = int(first_bytes, 16)

            return lucky_number

        else:
            return -1

    def find_lucky_number_with_retry(self, date, txid, target_address):
        """
        The core logic for verifying bets. It checks the mathematical
        HMAC result with the actual on-chain payout. If they disagree, it uses the previous
        day key to account for timezones, mempool delays, or late server key rotations.
        """
        date_key = str(date)[:10]
        tx_datetime = datetime.strptime(date_key, '%Y-%m-%d')

        out_index = self.get_out_idx(target_address, txid)

        # Format the message based on the historical protocol rules
        if date_key > '2013-01-02':
            txid_with_idx = f'{txid}:{out_index}'
        else:
            txid_with_idx = txid

        # get the less_than threshold from dice_chances
        self.cur.execute("""
                         SELECT less_than
                         FROM dice_chances
                         WHERE address = ?
                         """, (target_address,))

        row = self.cur.fetchone()
        less_than = row[0]

        # get the next_tx and out_amount from outputs, giving us the payout txid and the amount sent
        self.cur.execute("""
                         SELECT next_tx, amount
                         FROM outputs
                         WHERE og_txid = ?
                           AND address = ?
                         """, (txid, target_address))
        row = self.cur.fetchone()

        if not row:
            return -1

        next_tx, out_amount = row

        if not next_tx:
            return -1

        if out_amount == 0:
            return -1

        # find out the sender's wallet_id from satoshi_tx_received
        self.cur.execute("""
                         SELECT received_from
                         FROM satoshi_tx_received
                         WHERE txid = ?
                         """, (txid,))

        wallet_row = self.cur.fetchone()

        if not wallet_row:
            return -1

        wallet_id = wallet_row[0]

        # get the payout amount directly from satoshi_tx_sent
        self.cur.execute("""
                         SELECT sent_amount
                         FROM satoshi_tx_sent
                         WHERE txid = ?
                           AND sent_to = ?
                         """, (next_tx, wallet_id))
        payout_row = self.cur.fetchone()

        # If there is no payout record, the player lost the bet and got 0 back.
        if not payout_row:
            pay_amount = 0.0
        else:
            pay_amount = payout_row[0]

        # Get the tx fee
        self.cur.execute("""
                         SELECT sent_amount
                         FROM satoshi_tx_sent
                         WHERE txid = ?
                           AND sent_to = '(fee)'
                         """, (next_tx,))
        fee_row = self.cur.fetchone()
        fee = fee_row[0] if fee_row else 0.0

        if out_amount == 0:
            return -1  # treat like an unresolvable bet

        # Check for invalid bets that were refunded (usually ~100% of the bet amount minus)
        ratio = pay_amount / out_amount

        if 0.95 <= ratio <= 1.05:
            return -1  # refund

        # Did the player make a profit on-chain?
        blockchain_win = pay_amount > out_amount

        # try current day hash
        secret = self.secret_key_map.get(date_key, None)

        if not secret or not isinstance(secret, (str, bytes, bytearray)):
            return -1

        result = self.hmac_sha512(secret, txid_with_idx)
        lucky_number = int(result[:4], 16)
        algo_win = self.find_winner(lucky_number, less_than)

        # If our math matches the blockchain, we found the right key.
        if algo_win == blockchain_win:
            self.match_fees[fee] += 1
            return lucky_number

        # Check if the transaction occurred in the first hour of the day (UTC)
        tx_full_datetime = datetime.strptime(str(date)[:19], '%Y-%m-%d %H:%M:%S')
        in_midnight_window = tx_full_datetime.hour == 0

        # If the math disagrees with the blockchain, the server likely used a previous day's key.
        # This happens if a transaction sat unconfirmed (e.g. low fees), or the wager was placed near a key rotation (around midnight UTC).
        for days_back in range(1, 14):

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
                if not in_midnight_window:
                    self.mismatch_fees[fee] += 1
                self.days_back_to_fix[days_back] += 1
                return prev_lucky_number

        # If all 14 days fail, default back to the current day's number
        # (Likely an error from Satoshi Dice's part, but we return the closest guess)
        if not in_midnight_window:
            self.mismatch_fees[fee] += 1
        return lucky_number

    def find_winner(self, secret_num, less_than) :
        """A bet is won if the calculated 2-byte hash integer is strictly less than the 1dice treshold."""
        return secret_num < less_than