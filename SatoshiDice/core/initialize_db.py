import sqlite3

def setup_database():
    conn = sqlite3.connect('my_wallet_data.db')
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS satoshi_tx_received (
        date TEXT,
        received_from TEXT,
        received_amount REAL,
        txid TEXT PRIMARY KEY,
        block_height INTEGER,
        block_pos INTEGER
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS satoshi_tx_sent (
        date TEXT,
        sent_to TEXT,
        sent_amount REAL,
        txid TEXT,
        PRIMARY KEY (txid, sent_to)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS inputs (
        address TEXT,
        amount REAL,
        prev_tx TEXT,
        og_txid TEXT,
        in_index INTEGER,
        PRIMARY KEY (og_txid, in_index),
        FOREIGN KEY (og_txid) REFERENCES satoshi_tx_received (txid)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS outputs (
        address TEXT,
        wallet_id TEXT,
        amount REAL,
        next_tx TEXT,
        og_txid TEXT,
        out_index INTEGER,
        PRIMARY KEY (og_txid, out_index),
        FOREIGN KEY (og_txid) REFERENCES satoshi_tx_received (txid)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS satoshi_addresses (
        txid TEXT,
        address TEXT,
        balance REAL,
        PRIMARY KEY (txid, address),
        FOREIGN KEY (txid) REFERENCES satoshi_tx_received (txid)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dice_chances (
        address TEXT PRIMARY KEY,
        chance REAL,
        mult INTEGER,
        less_than INTEGER
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS player_wallets (
        wallet_id TEXT PRIMARY KEY,
        total_bets INTEGER,
        total_wagered REAL
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS top_player_wallets (
        wallet_id TEXT,
        total_bets INTEGER,
        address TEXT,
        PRIMARY KEY (wallet_id, address)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wager_events (
        bet_txid TEXT PRIMARY KEY,
        bet_date TEXT,
        block_height INTEGER,
        wallet_id TEXT,
        dice_address TEXT,
        bet_amount REAL,
        payout_txid TEXT,
        payout_amount REAL,
        fee_amount REAL,
        blockchain_win INTEGER,
        profit_amount REAL,
        algo1_lucky_number INTEGER,
        algo1_win INTEGER,
        algo1_is_same_day_key INTEGER,
        algo2_lucky_number INTEGER,
        algo2_win INTEGER,
        algo2_is_same_day_key INTEGER
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wager_wallet_counts (
        wallet_id TEXT,
        dice_address TEXT,
        bet_count INTEGER NOT NULL,
        PRIMARY KEY (wallet_id, dice_address)
    )""")

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_wager_events_wallet_address_date
    ON wager_events (wallet_id, dice_address, bet_date, bet_txid)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_wager_events_address_wallet_date
    ON wager_events (dice_address, wallet_id, bet_date, bet_txid)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_wager_events_wallet_date
    ON wager_events (wallet_id, bet_date, bet_txid)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_wager_wallet_counts_address_wallet
    ON wager_wallet_counts (dice_address, wallet_id, bet_count)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_wager_wallet_counts_wallet
    ON wager_wallet_counts (wallet_id, bet_count)
    """)

    conn.commit()
    conn.close()
    print('Success')
