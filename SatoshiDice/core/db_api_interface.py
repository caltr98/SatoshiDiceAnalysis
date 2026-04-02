import pandas as pd
import time
import requests
import sqlite3
import os

class WalletExplorerApiCommunicator:
    """
    Handles all external HTTP requests to the WalletExplorer API.
    Built with robustness in mind, it includes automatic retries and rate-limiting
    delays to ensure long-running scraping jobs don't crash on temporary network drops.
    """

    def __init__(self):
        # base API URL
        self.baseurl = 'https://www.walletexplorer.com/api/1/'

    def get_tx_info(self, tx_id, retries=30, delay=2):
        """
        Fetches full transaction details (inputs, outputs, amounts, block height) from the API.
        Uses a retry loop to back off and try again if the API rate-limits or times out.
        """
        url = f'{self.baseurl}tx?txid={tx_id}'

        for attempt in range(retries):
            try:
                response = requests.get(url)
                response.raise_for_status()
                return response.json()

            except requests.exceptions.RequestException as e:
                # If it's not the last attempt, wait and try again
                if attempt < retries - 1:
                    time.sleep(delay)
                # If it is the last attempt, return the error
                else:
                    return {'error': str(e)}

class DatabaseHelper:
    """
    Manages all database interactions.
    It utilizes Pandas DataFrames to work with both CSV and JSON data, pushing
    it into temporary SQLite tables before doing bulk 'INSERT OR IGNORE' merges.
    This is faster than inserting rows one by one.
    """
    def __init__(self, db_path):
        self.conn = sqlite3.connect(db_path, timeout=10.0)
        # Enable Write-Ahead Logging. This improves database performance
        # (allows reads and writes to happen simultaneously) and prevents "database locked" errors.
        self.conn.execute('PRAGMA journal_mode=WAL;')
        self.cursor = self.conn.cursor()

    def load_satoshi_csv_to_db(self, file_path):
        """
        Parses the master SatoshiDice transaction CSV, cleans the data,
        and splits it into 'received' (bets) and 'sent' (payouts) tables.
        """

        df = pd.read_csv(file_path, skiprows=1)
        # Standardize column names (e.g., 'received amount' -> 'received_amount')
        df.columns = [c.replace(' ', '_') for c in df.columns]

        # rename transaction to txid if needed
        if 'transaction' in df.columns:
            df.rename(columns={'transaction': 'txid'}, inplace=True)

        # filter out CoinJoin transactions, as they obfuscate the true sender/receiver.
        df = df[~df['received_from'].astype(str).str.contains('CoinJoinMess', na=False)]
        df = df[~df['sent_to'].astype(str).str.contains('CoinJoinMess', na=False)]
        df = df[~df['received_from'].astype(str).str.contains('-', na=False)]
        df = df[~df['sent_to'].astype(str).str.contains('-', na=False)]
        df = df[~df['received_from'].astype(str).str.contains('(multiple)', na=False)]
        df = df[~df['sent_to'].astype(str).str.contains('(multiple)', na=False)]

        # populate satoshi_tx_received
        df_received = df[df['received_from'].notna() & df['received_amount'].notna()][
            ['date', 'received_from', 'received_amount', 'txid']]
        df_received.to_sql('temp_received', self.conn, if_exists='replace', index=False)
        self.conn.execute("""
                          INSERT
                          OR IGNORE INTO satoshi_tx_received (date, received_from, received_amount, txid)
                          SELECT date, received_from, received_amount, txid
                          FROM temp_received
                          """)
        self.conn.execute("DROP TABLE IF EXISTS temp_received")

        # populate satoshi_tx_sent
        df_sent = df[df['sent_to'].notna() & df['sent_amount'].notna()][['date', 'sent_to', 'sent_amount', 'txid']]
        df_sent.to_sql('temp_sent', self.conn, if_exists='replace', index=False)
        self.conn.execute("""
                          INSERT
                          OR IGNORE INTO satoshi_tx_sent (date, sent_to, sent_amount, txid)
                          SELECT date, sent_to, sent_amount, txid
                          FROM temp_sent
                          """)
        self.conn.execute("DROP TABLE IF EXISTS temp_sent")

        self.conn.commit()
        print(f'Data from {file_path} loaded into satoshi_tx_received and satoshi_tx_sent')

    def load_dice_addresses_to_db(self, dictionary):
        """Loads historical balances/transactions for known SatoshiDice 1addresses."""

        for address in dictionary:
            file_path = rf'C:\Users\gabri\Desktop\Progetto_Tesi\data\1diceAddresses\walletexplorer-{address}.csv'

            if os.path.exists(file_path):
                df = pd.read_csv(file_path, skiprows=1)

                df['address'] = f'{address}'
                df['txid'] = df['transaction']
                df = df[['txid', 'address', 'balance']]

                temp_table = 'temp_staging'
                df.to_sql(temp_table, self.conn, if_exists='replace', index=False)

                self.conn.execute("""
                                  INSERT OR IGNORE INTO satoshi_addresses
                                  SELECT * FROM temp_staging
                                  """)

                self.conn.execute(f"DROP TABLE IF EXISTS {temp_table}")
                self.conn.commit()
            else:
                print(f'File NOT found: {address}')

    def load_dice_chances_to_db(self, dictionary):
        """Loads the "game rules" (win chance, multiplier, threshold) for each dice address."""
        data_list = []

        for address, values in dictionary.items():
            row = {'address': address}
            row.update(values)
            data_list.append(row)

        df = pd.DataFrame(data_list)

        temp_table = 'temp_staging'
        df.to_sql(temp_table, self.conn, if_exists='replace', index=False)

        self.conn.execute(f"""
            INSERT OR IGNORE INTO dice_chances
            SELECT * FROM {temp_table}
        """)

        self.conn.execute(f'DROP TABLE IF EXISTS {temp_table}')
        self.conn.commit()

    def add_tx_inout(self, tx_json, og_tx_id) :
        """
        Parses the raw JSON response from WalletExplorer and extracts the UTXOs
        (Unspent Transaction Outputs), separating them into 'inputs' and 'outputs'.
        """
        # Parse Inputs

        block_height = tx_json.get('block_height', None)
        block_pos = tx_json.get('block_pos', None)

        self.conn.execute("""
                          UPDATE satoshi_tx_received
                          SET block_height = ?,
                              block_pos    = ?
                          WHERE txid = ?
                          """, (block_height, block_pos, og_tx_id))

        try :
            # json_normalize flattens nested JSON data into a clean tabular DataFrame
            inputs = pd.json_normalize(tx_json, record_path='in')

            if not inputs.empty:

                inputs['og_txid'] = og_tx_id
                inputs['in_index'] = inputs.index

                # Change column names to align with our db schema definition
                if 'next_tx' in inputs.columns:
                    inputs.rename(columns={'next_tx': 'prev_tx'}, inplace=True)
                else:
                    inputs['prev_tx'] = None

                final_inputs = inputs[['address', 'amount', 'prev_tx', 'og_txid', 'in_index']]

                temp_table = 'temp_staging_in'
                final_inputs.to_sql(temp_table, self.conn, if_exists='replace', index=False)

                self.conn.execute("""
                                  INSERT OR IGNORE INTO inputs
                                  SELECT address, amount, prev_tx, og_txid, in_index
                                  FROM temp_staging_in
                                  """)

        except KeyError:
            print(f'No inputs found for {og_tx_id}')
        # Parse Outputs
        try:
            outputs = pd.json_normalize(tx_json, record_path='out')

            if not outputs.empty:

                outputs['og_txid'] = og_tx_id
                outputs['out_index'] = outputs.index

                if 'next_tx' not in outputs.columns:
                    outputs['next_tx'] = None

                final_outputs = outputs[['address', 'wallet_id', 'amount', 'next_tx', 'og_txid', 'out_index']]

                final_outputs.to_sql('temp_staging_out', self.conn, if_exists='replace', index=False)

                self.conn.execute("""
                    INSERT OR IGNORE INTO outputs
                    SELECT address, wallet_id, amount, next_tx, og_txid, out_index
                    FROM temp_staging_out
                """)

            self.conn.commit()

        except KeyError:
            print(f'No outputs found for {og_tx_id}')

    def parse_tx_json(self, tx_json, og_tx_id):
        """
        Parses the raw JSON into dataframes without writing to DB.
        Returns (block_height, block_pos, final_inputs, final_outputs)
        """
        block_height = tx_json.get('block_height', None)
        block_pos = tx_json.get('block_pos', None)

        final_inputs = None
        final_outputs = None

        try:
            inputs = pd.json_normalize(tx_json, record_path='in')
            if not inputs.empty:
                inputs['og_txid'] = og_tx_id
                inputs['in_index'] = inputs.index
                if 'next_tx' in inputs.columns:
                    inputs.rename(columns={'next_tx': 'prev_tx'}, inplace=True)
                else:
                    inputs['prev_tx'] = None
                final_inputs = inputs[['address', 'amount', 'prev_tx', 'og_txid', 'in_index']]
        except KeyError:
            pass

        try:
            outputs = pd.json_normalize(tx_json, record_path='out')
            if not outputs.empty:
                outputs['og_txid'] = og_tx_id
                outputs['out_index'] = outputs.index
                if 'next_tx' not in outputs.columns:
                    outputs['next_tx'] = None
                final_outputs = outputs[['address', 'wallet_id', 'amount', 'next_tx', 'og_txid', 'out_index']]
        except KeyError:
            pass

        return block_height, block_pos, final_inputs, final_outputs

    def add_player_wallets(self, satoshi_wallet_id='0050fa30353702a9'):
        """
        Aggregates individual bets to build high-level profiles for each unique player wallet.
        Excludes the main SatoshiDice house wallet to prevent skewing the data.
        """

        query = """
                INSERT OR IGNORE INTO player_wallets (wallet_id, total_bets, total_wagered)
                SELECT received_from, COUNT(*), SUM(received_amount)
                FROM satoshi_tx_received
                WHERE received_from IS NOT NULL
                AND received_from != ?
                GROUP BY received_from
                ORDER BY SUM(received_amount) DESC
                """

        try:
            self.conn.execute(query, (satoshi_wallet_id,))
            self.conn.commit()
            print('Player wallets added to db!')
        except Exception as e:
            print(f'Error adding player wallets: {e}')
            self.conn.rollback()

    def add_top_player_wallets(self, dice_addresses, limit=5000):
        """Identifies and stores the most active players for specific 1dice addresses."""
        for address in dice_addresses:
            query = """
                    INSERT OR IGNORE INTO top_player_wallets (wallet_id, total_bets, address)
                    SELECT pw.wallet_id, COUNT(*) as bet_count, ?
                    FROM player_wallets pw
                             JOIN satoshi_tx_received st ON pw.wallet_id = st.received_from
                             JOIN satoshi_addresses sa ON st.txid = sa.txid
                    WHERE sa.address = ?
                    GROUP BY pw.wallet_id
                    ORDER BY bet_count DESC LIMIT ?
                    """

            try:
                self.conn.execute(query, (address, address, limit,))
                self.conn.commit()
                print(f'Top player wallets added for {address}')
            except Exception as e:
                print(f'Error adding player wallets: {e}')
                self.conn.rollback()

    def close(self):
        self.conn.close()

class HelperInterface(WalletExplorerApiCommunicator, DatabaseHelper):
    """
    A unified interface that inherits from both the API communicator and the Database helper.
    It acts as the API and DB "interface" for the rest of the application, coordinating
    when to fetch new data from the web and when to write it to disk.
    """

    def __init__(self, db_path):
        DatabaseHelper.__init__(self, db_path)
        WalletExplorerApiCommunicator.__init__(self)

    def initialize_satoshi_db(self, file_path, dictionary):
        """Method to populate the database with core CSV rules and initial data."""
        self.load_satoshi_csv_to_db(file_path)
        self.load_dice_addresses_to_db(dictionary)
        self.load_dice_chances_to_db(dictionary)

    def process_tx(self, tx_id):
        """
        Smart fetcher for transactions.
        It first checks the database to see if we already have both the inputs and
        outputs for this TX. If we do, it skips the network call entirely to save time.
        If we don't, it reaches out to the API storing the result in the db.
        """
        check_if_present = 'SELECT count(*) FROM inputs WHERE og_txid = ?'
        cursor = self.conn.execute(check_if_present, (tx_id,))
        count = cursor.fetchone()[0]

        check_outputs = 'SELECT count(*) FROM outputs WHERE og_txid = ?'
        cursor2 = self.conn.execute(check_outputs, (tx_id,))
        count_out = cursor2.fetchone()[0]

        # Only skip if we stored BOTH sides of the transaction previously
        if count > 0 and count_out > 0:
            return
        try:
            result = self.get_tx_info(tx_id)
            self.add_tx_inout(result, tx_id)
        except Exception as e:
            print(f'API Error for {tx_id} : {e}')

    def process_player_wallets(self):
        self.add_player_wallets()

    def close(self):
        self.conn.close()