import sqlite3

def setup_database():
    conn = sqlite3.connect('my_wallet_data.db')
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS satoshi_tx_received (
        date TEXT,
        received_from TEXT,
        received_amount REAL,
        txid TEXT PRIMARY KEY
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

    conn.commit()
    conn.close()
    print('Success')