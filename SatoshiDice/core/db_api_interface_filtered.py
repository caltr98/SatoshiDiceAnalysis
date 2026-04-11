from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
from pathlib import Path
import os
import re
import sqlite3
import sys
import time

import pandas as pd
import requests
try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - optional dependency
    tqdm = None


MISSING_PREFIX = "Missing_"
GENERAL_INFO_PATTERN = re.compile(
    r"(\d{10}),(\d+),([0-9a-fA-F]{64}),([01]),(\d+),(\d+),([01])$"
)
SQLITE_AUGMENT_PROFILES = {
    "balanced": [
        ("journal_mode", "WAL"),
        ("synchronous", "NORMAL"),
        ("temp_store", "MEMORY"),
        ("cache_size", -524288),
        ("mmap_size", 268435456),
        ("busy_timeout", 30000),
        ("locking_mode", "EXCLUSIVE"),
        ("foreign_keys", "OFF"),
    ],
    "aggressive": [
        ("journal_mode", "MEMORY"),
        ("synchronous", "OFF"),
        ("temp_store", "MEMORY"),
        ("cache_size", -524288),
        ("mmap_size", 268435456),
        ("busy_timeout", 30000),
        ("locking_mode", "EXCLUSIVE"),
        ("foreign_keys", "OFF"),
    ],
    "conservative": [
        ("journal_mode", "WAL"),
        ("synchronous", "FULL"),
        ("temp_store", "DEFAULT"),
        ("cache_size", -131072),
        ("mmap_size", 134217728),
        ("busy_timeout", 30000),
        ("locking_mode", "NORMAL"),
        ("foreign_keys", "ON"),
    ],
}

ALGO1_ONLY_END = "2012-12-31"
DISPUTED_SWITCH_START = "2013-01-01"
DISPUTED_SWITCH_END = "2013-01-03"
ALGO2_ONLY_START = "2013-01-04"
SATOSHIS_PER_BTC = 100_000_000


def _make_tqdm(total=None, desc="", unit="it", unit_scale=False):
    if tqdm is None:
        return None
    return tqdm(
        total=total,
        desc=desc,
        unit=unit,
        unit_scale=unit_scale,
        dynamic_ncols=True,
        file=sys.stdout,
        disable=False,
    )


@dataclass
class TxInput:
    address: str
    amount: int
    prev_txid: str
    relative_pos: int


@dataclass
class TxOutput:
    address: str
    amount: int
    script_type: int


@dataclass
class FilteredDiceTx:
    timestamp: int
    block_height: int
    txid: str
    is_coinbase: bool
    fee: int
    size_bytes: int
    has_witness: bool
    inputs: list[TxInput]
    outputs: list[TxOutput]

    @property
    def date_string(self) -> str:
        return datetime.fromtimestamp(self.timestamp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _parse_bool(value: str) -> bool:
    if value == "0":
        return False
    if value == "1":
        return True
    raise ValueError(f"invalid boolean flag {value!r}")


def _extract_general_parts(general_info: str) -> list[str]:
    general_parts = [piece.strip() for piece in general_info.split(",")]
    if len(general_parts) == 7:
        return general_parts

    # Some filteredDice rows are corrupted by a truncated record prefix glued
    # directly onto the next valid GeneralInfo block. Recover the valid suffix.
    match = GENERAL_INFO_PATTERN.search(general_info)
    if match:
        return [piece.strip() for piece in match.groups()]

    raise ValueError(f"expected 7 general fields, found {len(general_parts)}")


def _parse_filtered_dice_line(line: str) -> FilteredDiceTx:
    sections = line.rstrip("\n").split(":", 2)
    if len(sections) != 3:
        raise ValueError(f"expected 3 ':' sections, found {len(sections)}")

    general_info, raw_inputs, raw_outputs = sections
    general_parts = _extract_general_parts(general_info)

    inputs = []
    if raw_inputs.strip():
        for chunk in raw_inputs.split(";"):
            if not chunk.strip():
                continue
            parts = [piece.strip() for piece in chunk.split(",")]
            if len(parts) != 4:
                raise ValueError(f"expected 4 input fields, found {len(parts)}")
            inputs.append(
                TxInput(
                    address=parts[0],
                    amount=int(parts[1]),
                    prev_txid=parts[2],
                    relative_pos=int(parts[3]),
                )
            )

    outputs = []
    if raw_outputs.strip():
        for chunk in raw_outputs.split(";"):
            if not chunk.strip():
                continue
            parts = [piece.strip() for piece in chunk.split(",")]
            if len(parts) != 3:
                raise ValueError(f"expected 3 output fields, found {len(parts)}")
            outputs.append(
                TxOutput(
                    address=parts[0],
                    amount=int(parts[1]),
                    script_type=int(parts[2]),
                )
            )

    return FilteredDiceTx(
        timestamp=int(general_parts[0]),
        block_height=int(general_parts[1]),
        txid=general_parts[2],
        is_coinbase=_parse_bool(general_parts[3]),
        fee=int(general_parts[4]),
        size_bytes=int(general_parts[5]),
        has_witness=_parse_bool(general_parts[6]),
        inputs=inputs,
        outputs=outputs,
    )


def _filtered_amount_to_btc(amount: int | float | None) -> float | None:
    """
    filteredDice stores tx input/output amounts as raw satoshis.
    Normalize them to BTC before writing them into the main analysis DB,
    which stores WalletExplorer-derived bet/payout amounts as BTC floats.
    """
    if amount is None:
        return None
    return float(amount) / SATOSHIS_PER_BTC


class FilteredDiceFileCommunicator:
    """
    File-backed replacement for the WalletExplorer communicator.
    It builds a sidecar SQLite index once, then uses byte offsets to seek
    individual transactions in filteredDice.txt without rescanning the file.
    """

    def __init__(self, filtered_dice_path: str | os.PathLike[str]):
        self.filtered_dice_path = Path(filtered_dice_path)
        self.index_db_path = self.filtered_dice_path.with_suffix(self.filtered_dice_path.suffix + ".index.sqlite")
        self._index_conn: sqlite3.Connection | None = None
        self._file_handle = None
        self._ensure_index()

    def _open_index(self) -> sqlite3.Connection:
        if self._index_conn is None:
            self._index_conn = sqlite3.connect(self.index_db_path)
            self._index_conn.execute("PRAGMA journal_mode=WAL;")
        return self._index_conn

    def _open_filtered_file(self):
        if self._file_handle is None or self._file_handle.closed:
            self._file_handle = self.filtered_dice_path.open("r", encoding="ascii", errors="replace")
        return self._file_handle

    def _ensure_index(self) -> None:
        source_size = self.filtered_dice_path.stat().st_size
        source_mtime = int(self.filtered_dice_path.stat().st_mtime)

        conn = sqlite3.connect(self.index_db_path)
        conn.execute("PRAGMA journal_mode=WAL;")
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS tx_index (
                txid TEXT PRIMARY KEY,
                file_offset INTEGER NOT NULL,
                block_height INTEGER,
                timestamp INTEGER
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS spends (
                prev_txid TEXT NOT NULL,
                prev_out_index INTEGER NOT NULL,
                spending_txid TEXT NOT NULL,
                spending_input_index INTEGER NOT NULL,
                PRIMARY KEY (prev_txid, prev_out_index)
            )
            """
        )
        conn.commit()

        current_meta = dict(cur.execute("SELECT key, value FROM metadata"))
        is_current = (
            current_meta.get("source_path") == str(self.filtered_dice_path.resolve())
            and current_meta.get("source_size") == str(source_size)
            and current_meta.get("source_mtime") == str(source_mtime)
            and cur.execute("SELECT COUNT(*) FROM tx_index").fetchone()[0] > 0
        )

        if is_current:
            print(f"Reusing filteredDice index: {self.index_db_path}", flush=True)
            conn.close()
            return

        print(f"Building filteredDice index: {self.index_db_path}", flush=True)
        cur.execute("DELETE FROM metadata")
        cur.execute("DELETE FROM tx_index")
        cur.execute("DELETE FROM spends")
        conn.commit()

        tx_rows = []
        spend_rows = []
        progress_bar = _make_tqdm(
            total=source_size,
            desc="Indexing filteredDice",
            unit="B",
            unit_scale=True,
        )

        with self.filtered_dice_path.open("r", encoding="ascii", errors="replace") as handle:
            while True:
                offset = handle.tell()
                line = handle.readline()
                if not line:
                    break

                if progress_bar is not None:
                    progress_bar.update(len(line))

                stripped = line.strip()
                if not stripped:
                    continue

                record = _parse_filtered_dice_line(stripped)
                tx_rows.append((record.txid, offset, record.block_height, record.timestamp))

                for input_index, tx_input in enumerate(record.inputs):
                    spend_rows.append(
                        (
                            tx_input.prev_txid,
                            tx_input.relative_pos,
                            record.txid,
                            input_index,
                        )
                    )

                if len(tx_rows) >= 10_000:
                    cur.executemany(
                        "INSERT OR REPLACE INTO tx_index (txid, file_offset, block_height, timestamp) VALUES (?, ?, ?, ?)",
                        tx_rows,
                    )
                    tx_rows.clear()

                if len(spend_rows) >= 10_000:
                    cur.executemany(
                        """
                        INSERT OR REPLACE INTO spends (prev_txid, prev_out_index, spending_txid, spending_input_index)
                        VALUES (?, ?, ?, ?)
                        """,
                        spend_rows,
                    )
                    spend_rows.clear()

                    if progress_bar is not None:
                        progress_bar.refresh()

        if tx_rows:
            cur.executemany(
                "INSERT OR REPLACE INTO tx_index (txid, file_offset, block_height, timestamp) VALUES (?, ?, ?, ?)",
                tx_rows,
            )

        if spend_rows:
            cur.executemany(
                """
                INSERT OR REPLACE INTO spends (prev_txid, prev_out_index, spending_txid, spending_input_index)
                VALUES (?, ?, ?, ?)
                """,
                spend_rows,
            )

        if progress_bar is not None:
            progress_bar.close()

        cur.executemany(
            "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
            [
                ("source_path", str(self.filtered_dice_path.resolve())),
                ("source_size", str(source_size)),
                ("source_mtime", str(source_mtime)),
            ],
        )
        conn.commit()
        conn.close()
        print("filteredDice index ready", flush=True)

    def _read_tx_from_file(self, tx_id: str) -> FilteredDiceTx | None:
        tx_id = str(tx_id)
        row = self._open_index().execute(
            "SELECT file_offset FROM tx_index WHERE txid = ?",
            (tx_id,),
        ).fetchone()

        if row is None:
            return None

        handle = self._open_filtered_file()
        handle.seek(row[0])
        line = handle.readline()

        if not line:
            return None

        return _parse_filtered_dice_line(line.strip())

    def _lookup_next_tx(self, prev_txid: str, prev_out_index: int) -> str | None:
        row = self._open_index().execute(
            """
            SELECT spending_txid
            FROM spends
            WHERE prev_txid = ? AND prev_out_index = ?
            """,
            (str(prev_txid), prev_out_index),
        ).fetchone()
        return row[0] if row else None

    def close_filtered_resources(self):
        if self._file_handle is not None and not self._file_handle.closed:
            self._file_handle.close()
        self._file_handle = None
        if self._index_conn is not None:
            self._index_conn.close()
        self._index_conn = None

    def get_tx_info_from_file(self, tx_id):
        """
        Returns a WalletExplorer-like transaction payload sourced entirely from
        filteredDice.txt.
        """
        record = self._read_tx_from_file(str(tx_id))
        if record is None:
            return {"error": f"txid {tx_id} not found in {self.filtered_dice_path}"}

        has_missing_mappings = record.txid.startswith(MISSING_PREFIX) or any(
            tx_input.prev_txid.startswith(MISSING_PREFIX) for tx_input in record.inputs
        )

        return {
            "txid": record.txid,
            "timestamp": record.timestamp,
            "date": record.date_string,
            "block_height": record.block_height,
            "block_pos": None,
            "fee": record.fee,
            "size": record.size_bytes,
            "has_witness": record.has_witness,
            "has_missing_mappings": has_missing_mappings,
            "in": [
                {
                    "address": tx_input.address,
                    "amount": _filtered_amount_to_btc(tx_input.amount),
                    "prev_tx": tx_input.prev_txid,
                    "relative_pos": tx_input.relative_pos,
                }
                for tx_input in record.inputs
            ],
            "out": [
                {
                    "address": tx_output.address,
                    "wallet_id": None,
                    "amount": _filtered_amount_to_btc(tx_output.amount),
                    "next_tx": self._lookup_next_tx(record.txid, out_index),
                    "script_type": tx_output.script_type,
                }
                for out_index, tx_output in enumerate(record.outputs)
            ],
        }


class WalletExplorerApiCommunicator:
    """
    Optional fallback for transactions that cannot be fully resolved from
    filteredDice.txt, such as rows that still contain Missing_* placeholders.
    """

    def __init__(self):
        self.baseurl = "https://www.walletexplorer.com/api/1/"

    def get_tx_info_from_api(self, tx_id, retries=30, delay=2):
        url = f"{self.baseurl}tx?txid={tx_id}"

        for attempt in range(retries):
            try:
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as exc:
                if attempt < retries - 1:
                    time.sleep(delay)
                else:
                    return {"error": str(exc)}

    def get_wallet_txs_from_api(self, wallet_id, from_offset=0, count=100, retries=30, delay=2):
        url = f"{self.baseurl}wallet?wallet={wallet_id}&from={from_offset}&count={count}"

        for attempt in range(retries):
            try:
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as exc:
                if attempt < retries - 1:
                    time.sleep(delay)
                else:
                    return {"error": str(exc)}


class DatabaseHelper:
    """
    Local-only DB helper:
    - the WalletExplorer CSV remains the source of wallet ids and bet/payout rows
    - filteredDice.txt enriches transaction structure locally
    - no live WalletExplorer scraping is used
    """

    def __init__(self, db_path, filtered_dice_path, filtered_dice_source=None):
        self.conn = sqlite3.connect(db_path, timeout=10.0)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.cursor = self.conn.cursor()
        self.db_path = Path(db_path)
        self.filtered_dice_path = Path(filtered_dice_path)
        self.filtered_dice_source = filtered_dice_source
        self.last_augment_summary = None
        self._ensure_schema_extensions()

    def _progress_bar(self, total=None, desc="", unit="it", unit_scale=False):
        return _make_tqdm(total=total, desc=desc, unit=unit, unit_scale=unit_scale)

    def _run_with_sql_progress(self, desc, action):
        """
        Runs a SQLite action while reporting virtual machine activity through
        tqdm. The total work is unknown, so this is an activity indicator.
        """
        if tqdm is None:
            return action()

        progress_bar = self._progress_bar(desc=desc, unit="step")
        step_size = 10_000

        def _progress():
            progress_bar.update(1)
            return 0

        self.conn.set_progress_handler(_progress, step_size)
        try:
            return action()
        finally:
            self.conn.set_progress_handler(None, 0)
            progress_bar.close()

    def _ensure_schema_extensions(self):
        self.conn.execute(
            """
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
            )
            """
        )
        wager_columns = {
            row[1]
            for row in self.conn.execute("PRAGMA table_info(wager_events)")
        }
        for column_name, column_type in (
            ("algo1_lucky_number", "INTEGER"),
            ("algo1_win", "INTEGER"),
            ("algo1_is_same_day_key", "INTEGER"),
            ("algo2_lucky_number", "INTEGER"),
            ("algo2_win", "INTEGER"),
            ("algo2_is_same_day_key", "INTEGER"),
        ):
            if column_name not in wager_columns:
                self.conn.execute(
                    f"ALTER TABLE wager_events ADD COLUMN {column_name} {column_type}"
                )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wager_wallet_counts (
                wallet_id TEXT,
                dice_address TEXT,
                bet_count INTEGER NOT NULL,
                PRIMARY KEY (wallet_id, dice_address)
            )
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_events_wallet_address_date
            ON wager_events (wallet_id, dice_address, bet_date, bet_txid)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_events_address_wallet_date
            ON wager_events (dice_address, wallet_id, bet_date, bet_txid)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_events_wallet_date
            ON wager_events (wallet_id, bet_date, bet_txid)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_wallet_counts_address_wallet
            ON wager_wallet_counts (dice_address, wallet_id, bet_count)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_wager_wallet_counts_wallet
            ON wager_wallet_counts (wallet_id, bet_count)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_outputs_og_txid_address
            ON outputs (og_txid, address)
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_satoshi_tx_sent_txid_sent_to
            ON satoshi_tx_sent (txid, sent_to)
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tx_api_fallback_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                logged_at TEXT NOT NULL,
                txid TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT
            )
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_tx_api_fallback_log_txid
            ON tx_api_fallback_log (txid)
            """
        )
        self.conn.commit()

    def _record_api_fallback_event(self, txid, reason, status, detail=None):
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        self.conn.execute(
            """
            INSERT INTO tx_api_fallback_log (logged_at, txid, reason, status, detail)
            VALUES (?, ?, ?, ?, ?)
            """,
            (timestamp, str(txid), reason, status, detail),
        )
        self.conn.commit()

    def _apply_sqlite_augment_profile(self, profile_name):
        if profile_name not in SQLITE_AUGMENT_PROFILES:
            raise ValueError(
                f"Unsupported sqlite profile {profile_name!r}. "
                f"Expected one of: {', '.join(sorted(SQLITE_AUGMENT_PROFILES))}."
            )

        for pragma_name, pragma_value in SQLITE_AUGMENT_PROFILES[profile_name]:
            self.conn.execute(f"PRAGMA {pragma_name} = {pragma_value}")

        self.conn.commit()

    def _restore_sqlite_after_bulk(self):
        self.conn.execute("PRAGMA locking_mode = NORMAL")
        self.conn.execute("PRAGMA foreign_keys = ON")

    def _attach_filtered_index(self):
        attached = {
            row[1]
            for row in self.conn.execute("PRAGMA database_list")
        }
        if "filtered_index" not in attached:
            self.conn.execute(
                "ATTACH DATABASE ? AS filtered_index",
                (str(self.filtered_dice_source.index_db_path),),
            )

    def _detach_filtered_index(self):
        attached = {
            row[1]
            for row in self.conn.execute("PRAGMA database_list")
        }
        if "filtered_index" in attached:
            self.conn.execute("DETACH DATABASE filtered_index")

    def _pending_tx_query(self, include_all_txs=False):
        if include_all_txs:
            return """
                SELECT txid FROM satoshi_tx_received
                UNION
                SELECT txid FROM satoshi_tx_sent
            """

        return """
            WITH relevant_txids AS (
                SELECT txid FROM satoshi_tx_received
                UNION
                SELECT txid FROM satoshi_tx_sent
            )
            SELECT rt.txid
            FROM relevant_txids rt
            LEFT JOIN (
                SELECT og_txid, COUNT(*) AS input_count
                FROM inputs
                GROUP BY og_txid
            ) i ON i.og_txid = rt.txid
            LEFT JOIN (
                SELECT og_txid, COUNT(*) AS output_count
                FROM outputs
                GROUP BY og_txid
            ) o ON o.og_txid = rt.txid
            WHERE COALESCE(i.input_count, 0) = 0
               OR COALESCE(o.output_count, 0) = 0
        """

    def _create_pending_tx_tables(self, include_all_txs=False):
        self._attach_filtered_index()
        self.conn.execute("DROP TABLE IF EXISTS temp_pending_txids")
        self.conn.execute("DROP TABLE IF EXISTS temp_pending_local")
        self.conn.execute("DROP TABLE IF EXISTS temp_pending_api")
        self.conn.execute(
            """
            CREATE TEMP TABLE temp_pending_txids (
                txid TEXT PRIMARY KEY
            )
            """
        )
        self.conn.execute(
            f"""
            INSERT OR IGNORE INTO temp_pending_txids (txid)
            {self._pending_tx_query(include_all_txs=include_all_txs)}
            """
        )
        self.conn.execute(
            """
            CREATE TEMP TABLE temp_pending_local AS
            SELECT p.txid, fi.file_offset
            FROM temp_pending_txids p
            JOIN filtered_index.tx_index fi ON fi.txid = p.txid
            ORDER BY fi.file_offset
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_temp_pending_local_file_offset
            ON temp_pending_local (file_offset)
            """
        )
        self.conn.execute(
            """
            CREATE TEMP TABLE temp_pending_api AS
            SELECT p.txid
            FROM temp_pending_txids p
            LEFT JOIN filtered_index.tx_index fi ON fi.txid = p.txid
            WHERE fi.txid IS NULL
            ORDER BY p.txid
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_temp_pending_api_txid
            ON temp_pending_api (txid)
            """
        )
        self.conn.commit()

    def _count_temp_rows(self, table_name):
        return self.conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]

    def _delete_existing_rows_for_reprocess(self):
        self.conn.execute(
            """
            DELETE FROM inputs
            WHERE og_txid IN (SELECT txid FROM temp_pending_txids)
            """
        )
        self.conn.execute(
            """
            DELETE FROM outputs
            WHERE og_txid IN (SELECT txid FROM temp_pending_txids)
            """
        )
        self.conn.execute(
            """
            DELETE FROM satoshi_addresses
            WHERE txid IN (SELECT txid FROM temp_pending_txids)
            """
        )
        self.conn.commit()

    def _iter_pending_local_batches(self, batch_size):
        last_offset = -1
        while True:
            rows = self.conn.execute(
                """
                SELECT txid, file_offset
                FROM temp_pending_local
                WHERE file_offset > ?
                ORDER BY file_offset
                LIMIT ?
                """,
                (last_offset, batch_size),
            ).fetchall()
            if not rows:
                break
            last_offset = rows[-1][1]
            yield rows

    def _flush_bulk_rows(self, tx_updates, input_rows, output_rows, satoshi_address_rows):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            if tx_updates:
                self.conn.executemany(
                    """
                    UPDATE satoshi_tx_received
                    SET block_height = ?, block_pos = COALESCE(block_pos, ?)
                    WHERE txid = ?
                    """,
                    tx_updates,
                )
            if input_rows:
                self.conn.executemany(
                    """
                    INSERT OR REPLACE INTO inputs
                    (address, amount, prev_tx, og_txid, in_index)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    input_rows,
                )
            if output_rows:
                self.conn.executemany(
                    """
                    INSERT OR REPLACE INTO outputs
                    (address, wallet_id, amount, next_tx, og_txid, out_index)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    output_rows,
                )
            if satoshi_address_rows:
                self.conn.executemany(
                    """
                    INSERT OR REPLACE INTO satoshi_addresses
                    (txid, address, balance)
                    VALUES (?, ?, ?)
                    """,
                    satoshi_address_rows,
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def _sync_satoshi_addresses_from_outputs(self):
        self.conn.execute(
            """
            INSERT OR REPLACE INTO satoshi_addresses (txid, address, balance)
            SELECT o.og_txid, o.address, o.amount
            FROM outputs o
            JOIN dice_chances dc ON dc.address = o.address
            """
        )
        self.conn.commit()

    def _prepare_pending_output_rows(self):
        self.conn.execute("DROP TABLE IF EXISTS temp_pending_output_rows")
        self.conn.execute(
            """
            CREATE TEMP TABLE temp_pending_output_rows AS
            SELECT rowid AS output_rowid
            FROM outputs
            WHERE og_txid IN (SELECT txid FROM temp_pending_local)
            ORDER BY rowid
            """
        )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_temp_pending_output_rows_output_rowid
            ON temp_pending_output_rows (output_rowid)
            """
        )
        self.conn.commit()

    def _iter_pending_output_rowid_batches(self, chunk_size):
        last_rowid = 0
        while True:
            rows = self.conn.execute(
                """
                SELECT output_rowid
                FROM temp_pending_output_rows
                WHERE output_rowid > ?
                ORDER BY output_rowid
                LIMIT ?
                """,
                (last_rowid, chunk_size),
            ).fetchall()
            if not rows:
                break
            last_rowid = rows[-1][0]
            yield [row[0] for row in rows]

    def _run_chunked_output_update(self, desc, update_sql, chunk_size=25_000):
        total_outputs = self._count_temp_rows("temp_pending_output_rows")
        if total_outputs == 0:
            print(f"{desc}: no outputs to process")
            return 0

        print(f"{desc}: {total_outputs} outputs")
        self.conn.execute("DROP TABLE IF EXISTS temp_output_batch")
        self.conn.execute(
            """
            CREATE TEMP TABLE temp_output_batch (
                output_rowid INTEGER PRIMARY KEY
            )
            """
        )
        self.conn.commit()

        progress_bar = self._progress_bar(total=total_outputs, desc=desc, unit="out")
        processed = 0

        try:
            for output_rowids in self._iter_pending_output_rowid_batches(chunk_size):
                self.conn.execute("BEGIN IMMEDIATE")
                try:
                    self.conn.execute("DELETE FROM temp_output_batch")
                    self.conn.executemany(
                        "INSERT INTO temp_output_batch (output_rowid) VALUES (?)",
                        ((rowid,) for rowid in output_rowids),
                    )
                    self.conn.execute(update_sql)
                    self.conn.commit()
                except Exception:
                    self.conn.rollback()
                    raise

                processed += len(output_rowids)
                if progress_bar is not None:
                    progress_bar.update(len(output_rowids))
        finally:
            if progress_bar is not None:
                progress_bar.close()
            self.conn.execute("DROP TABLE IF EXISTS temp_output_batch")
            self.conn.commit()

        return processed

    def _fill_bulk_output_links_and_wallet_ids(self):
        self._prepare_pending_output_rows()

        self._run_chunked_output_update(
            "Linking output spends",
            """
            UPDATE outputs
            SET next_tx = (
                SELECT s.spending_txid
                FROM filtered_index.spends s
                WHERE s.prev_txid = outputs.og_txid
                  AND s.prev_out_index = outputs.out_index
            )
            WHERE rowid IN (SELECT output_rowid FROM temp_output_batch)
            """,
        )

        self._run_chunked_output_update(
            "Linking output wallets",
            """
            UPDATE outputs
            SET wallet_id = CASE
                WHEN outputs.address LIKE '1dice%' THEN outputs.address
                ELSE COALESCE(
                    (
                        SELECT st.received_from
                        FROM satoshi_tx_received st
                        WHERE st.txid = outputs.next_tx
                    ),
                    outputs.address
                )
            END
            WHERE rowid IN (SELECT output_rowid FROM temp_output_batch)
            """,
        )

        self.conn.execute("DROP TABLE IF EXISTS temp_pending_output_rows")
        self.conn.commit()

    def _bulk_enrich_local_txids(self, dictionary, chunk_size=25_000):
        dice_addresses = set(dictionary)
        total_local = self._count_temp_rows("temp_pending_local")
        missing_mapping_txids = []
        local_processed = 0
        local_inserted = 0
        tx_updates = []
        input_rows = []
        output_rows = []
        satoshi_address_rows = []
        progress_bar = self._progress_bar(total=total_local, desc="Bulk local enrichment", unit="tx")

        handle = self.filtered_dice_source._open_filtered_file()
        for offset_batch in self._iter_pending_local_batches(chunk_size):
            for txid, file_offset in offset_batch:
                handle.seek(file_offset)
                line = handle.readline()
                if not line:
                    continue
                record = _parse_filtered_dice_line(line.strip())
                local_processed += 1

                has_missing_mappings = record.txid.startswith(MISSING_PREFIX) or any(
                    tx_input.prev_txid.startswith(MISSING_PREFIX) for tx_input in record.inputs
                )
                if has_missing_mappings:
                    missing_mapping_txids.append(txid)
                    continue

                tx_updates.append((record.block_height, None, txid))
                input_rows.extend(
                    (
                        tx_input.address,
                        _filtered_amount_to_btc(tx_input.amount),
                        tx_input.prev_txid,
                        txid,
                        in_index,
                    )
                    for in_index, tx_input in enumerate(record.inputs)
                )
                output_rows.extend(
                    (
                        tx_output.address,
                        tx_output.address,
                        _filtered_amount_to_btc(tx_output.amount),
                        None,
                        txid,
                        out_index,
                    )
                    for out_index, tx_output in enumerate(record.outputs)
                )
                satoshi_address_rows.extend(
                    (txid, tx_output.address, _filtered_amount_to_btc(tx_output.amount))
                    for tx_output in record.outputs
                    if tx_output.address in dice_addresses
                )
                local_inserted += 1

            self._flush_bulk_rows(tx_updates, input_rows, output_rows, satoshi_address_rows)
            tx_updates.clear()
            input_rows.clear()
            output_rows.clear()
            satoshi_address_rows.clear()
            if progress_bar is not None:
                progress_bar.update(len(offset_batch))

        if progress_bar is not None:
            progress_bar.close()

        self._fill_bulk_output_links_and_wallet_ids()
        return {
            "total": total_local,
            "processed": local_processed,
            "inserted": local_inserted,
            "missing_mapping_txids": missing_mapping_txids,
        }

    def load_satoshi_csv_to_db(self, file_path):
        """
        Keeps the original strategy: the base SatoshiDice CSV defines the set of
        bets/payouts we analyze. filteredDice.txt is used later for enrichment.
        """
        file_path = Path(file_path)
        file_size = file_path.stat().st_size
        batch_size = 50_000
        received_rows = []
        sent_rows = []
        inserted_received = 0
        inserted_sent = 0

        def _normalize(value):
            if value is None:
                return None
            value = value.strip()
            return value if value else None

        def _flush():
            nonlocal inserted_received, inserted_sent, received_rows, sent_rows
            if received_rows:
                self.conn.executemany(
                    """
                    INSERT OR IGNORE INTO satoshi_tx_received
                    (date, received_from, received_amount, txid, block_height, block_pos)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    received_rows,
                )
                inserted_received += len(received_rows)
                received_rows = []

            if sent_rows:
                self.conn.executemany(
                    """
                    INSERT OR IGNORE INTO satoshi_tx_sent (date, sent_to, sent_amount, txid)
                    VALUES (?, ?, ?, ?)
                    """,
                    sent_rows,
                )
                inserted_sent += len(sent_rows)
                sent_rows = []

            self.conn.commit()

        progress_bar = self._progress_bar(
            total=file_size,
            desc="Importing WalletExplorer CSV",
            unit="B",
            unit_scale=True,
        )

        with file_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
            metadata_line = handle.readline()
            if progress_bar is not None:
                progress_bar.update(len(metadata_line.encode("utf-8", errors="replace")))

            header_line = handle.readline()
            if not header_line:
                if progress_bar is not None:
                    progress_bar.close()
                raise ValueError(f"WalletExplorer CSV {file_path} is missing the header line")

            if progress_bar is not None:
                progress_bar.update(len(header_line.encode("utf-8", errors="replace")))

            headers = [column.replace(" ", "_") for column in next(csv.reader([header_line]))]

            while True:
                raw_line = handle.readline()
                if not raw_line:
                    break

                if progress_bar is not None:
                    progress_bar.update(len(raw_line.encode("utf-8", errors="replace")))

                if not raw_line.strip():
                    continue

                values = next(csv.reader([raw_line]))
                if len(values) != len(headers):
                    continue

                row = dict(zip(headers, values))
                txid = _normalize(row.get("transaction") or row.get("txid"))
                if not txid:
                    continue

                date = _normalize(row.get("date"))
                received_from = _normalize(row.get("received_from"))
                sent_to = _normalize(row.get("sent_to"))
                received_amount = _normalize(row.get("received_amount"))
                sent_amount = _normalize(row.get("sent_amount"))

                if received_from and "CoinJoinMess" in received_from:
                    received_from = None
                if sent_to and "CoinJoinMess" in sent_to:
                    sent_to = None

                block_height = _normalize(row.get("block_height"))
                block_pos = _normalize(row.get("block_pos"))

                if received_from and received_amount:
                    received_rows.append(
                        (
                            date,
                            received_from,
                            float(received_amount),
                            txid,
                            int(block_height) if block_height is not None else None,
                            int(block_pos) if block_pos is not None else None,
                        )
                    )

                if sent_to and sent_amount:
                    sent_rows.append(
                        (
                            date,
                            sent_to,
                            float(sent_amount),
                            txid,
                        )
                    )

                if len(received_rows) >= batch_size or len(sent_rows) >= batch_size:
                    _flush()

        _flush()

        if progress_bar is not None:
            progress_bar.close()

        print(
            f"Imported WalletExplorer CSV from {file_path}: "
            f"{inserted_received} received rows, {inserted_sent} sent rows queued"
        )

    @staticmethod
    def infer_wallet_id_from_csv(file_path):
        file_path = Path(file_path)
        try:
            with file_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
                metadata_line = handle.readline()
        except OSError:
            metadata_line = ""

        match = re.search(r"\(([0-9a-f]{16})\)", metadata_line)
        if match:
            return match.group(1)

        match = re.search(r"([0-9a-f]{16})(?=\.csv$)", file_path.name)
        if match:
            return match.group(1)

        return None

    def load_dice_addresses_to_db(self, dictionary):
        """
        Uses filteredDice.txt to recover which 1dice address is involved in each
        base-CSV transaction.
        """
        dice_addresses = set(dictionary)
        rows = []
        file_size = self.filtered_dice_path.stat().st_size
        progress_bar = self._progress_bar(
            total=file_size,
            desc="Scanning filteredDice",
            unit="B",
            unit_scale=True,
        )

        with self.filtered_dice_path.open("r", encoding="ascii", errors="replace") as handle:
            while True:
                raw_line = handle.readline()
                if not raw_line:
                    break
                if progress_bar is not None:
                    progress_bar.update(len(raw_line.encode("ascii", errors="replace")))

                stripped = raw_line.strip()
                if not stripped:
                    continue
                record = _parse_filtered_dice_line(stripped)
                tx_has_relevant_id = self.conn.execute(
                    "SELECT 1 FROM satoshi_tx_received WHERE txid = ? UNION SELECT 1 FROM satoshi_tx_sent WHERE txid = ? LIMIT 1",
                    (record.txid, record.txid),
                ).fetchone()
                if not tx_has_relevant_id:
                    continue

                for tx_output in record.outputs:
                    if tx_output.address in dice_addresses:
                        rows.append((record.txid, tx_output.address, _filtered_amount_to_btc(tx_output.amount)))
                if len(rows) >= 5_000:
                    self.conn.executemany(
                        """
                        INSERT OR IGNORE INTO satoshi_addresses
                        (txid, address, balance)
                        VALUES (?, ?, ?)
                        """,
                        rows,
                    )
                    rows.clear()

        if progress_bar is not None:
            progress_bar.close()

        if rows:
            self.conn.executemany(
                """
                INSERT OR IGNORE INTO satoshi_addresses
                (txid, address, balance)
                VALUES (?, ?, ?)
                """,
                rows,
            )
        self.conn.commit()

    def load_dice_chances_to_db(self, dictionary):
        data_list = []
        for address, values in dictionary.items():
            row = {"address": address}
            row.update(values)
            data_list.append(row)

        df = pd.DataFrame(data_list)
        df.to_sql("temp_staging", self.conn, if_exists="replace", index=False)
        self.conn.execute(
            """
            INSERT OR IGNORE INTO dice_chances
            SELECT * FROM temp_staging
            """
        )
        self.conn.execute("DROP TABLE IF EXISTS temp_staging")
        self.conn.commit()

    def _get_filtered_index_matches(self, relevant_tx_query: str):
        index_conn = sqlite3.connect(self.filtered_dice_source.index_db_path)
        try:
            index_cur = index_conn.cursor()
            index_cur.execute(
                """
                CREATE TEMP TABLE temp_relevant_txids (
                    txid TEXT PRIMARY KEY
                )
                """
            )
            index_cur.executemany(
                "INSERT OR IGNORE INTO temp_relevant_txids (txid) VALUES (?)",
                [(row[0],) for row in self.conn.execute(relevant_tx_query)],
            )
            matched = [
                row[0]
                for row in index_cur.execute(
                    """
                    SELECT r.txid
                    FROM temp_relevant_txids r
                    JOIN tx_index fi ON fi.txid = r.txid
                    ORDER BY r.txid
                    """
                )
            ]
            missing = [
                row[0]
                for row in index_cur.execute(
                    """
                    SELECT r.txid
                    FROM temp_relevant_txids r
                    LEFT JOIN tx_index fi ON fi.txid = r.txid
                    WHERE fi.txid IS NULL
                    ORDER BY r.txid
                    """
                )
            ]
            index_cur.execute("DROP TABLE temp_relevant_txids")
            return matched, missing
        finally:
            index_conn.close()

    def get_txids_missing_local_structure(self):
        """
        Returns txids already present in the existing DB whose inputs or outputs
        have not yet been enriched from filteredDice.txt.
        """
        query = """
                WITH relevant_txids AS (
                    SELECT txid FROM satoshi_tx_received
                    UNION
                    SELECT txid FROM satoshi_tx_sent
                )
                SELECT rt.txid
                FROM relevant_txids rt
                LEFT JOIN (
                    SELECT og_txid, COUNT(*) AS input_count
                    FROM inputs
                    GROUP BY og_txid
                ) i ON i.og_txid = rt.txid
                LEFT JOIN (
                    SELECT og_txid, COUNT(*) AS output_count
                    FROM outputs
                    GROUP BY og_txid
                ) o ON o.og_txid = rt.txid
                WHERE COALESCE(i.input_count, 0) = 0
                   OR COALESCE(o.output_count, 0) = 0
                ORDER BY rt.txid
                """
        return self._get_filtered_index_matches(query)

    def get_all_relevant_txids(self):
        query = """
                SELECT txid FROM satoshi_tx_received
                UNION
                SELECT txid FROM satoshi_tx_sent
                ORDER BY txid
                """
        return self._get_filtered_index_matches(query)

    def _augment_existing_db_legacy(self, dictionary, include_all_txs=False, rebuild_player_tables=False,
                                    rebuild_top_tables=False, top_limit=50):
        """
        Compatibility path that preserves the old tx-by-tx loop.
        """
        if tqdm is None:
            print("warning: tqdm not installed, running augment without progress bars")

        print("Loading dice chances into the DB...")
        self.load_dice_chances_to_db(dictionary)

        if include_all_txs:
            local_txids, api_txids = self.get_all_relevant_txids()
        else:
            local_txids, api_txids = self.get_txids_missing_local_structure()

        print(f"Found {len(local_txids)} txids to enrich from filteredDice.txt")
        if api_txids:
            if self.api_fallback:
                print(f"Falling back to WalletExplorer API for {len(api_txids)} DB txids not present in filteredDice.txt")
            else:
                print(f"Skipping {len(api_txids)} DB txids that are not present in filteredDice.txt")

        iterator = local_txids
        if tqdm is not None:
            iterator = tqdm(local_txids, desc="Enriching tx structure", unit="tx", dynamic_ncols=True)

        skipped_during_enrichment = 0
        for txid in iterator:
            enriched = self.process_tx(txid)
            if not enriched:
                skipped_during_enrichment += 1

        api_fallback_failures = 0
        if api_txids and self.api_fallback:
            api_iterator = api_txids
            if tqdm is not None:
                api_iterator = tqdm(api_txids, desc="API fallback tx structure", unit="tx", dynamic_ncols=True)

            for txid in api_iterator:
                enriched = self.process_tx(txid)
                if not enriched:
                    api_fallback_failures += 1

        elif api_txids:
            for txid in api_txids:
                self._log_fallback(txid, "missing_from_filtered", "skipped_no_api_fallback")

        print("Refreshing satoshi_addresses from outputs...")
        self._run_with_sql_progress(
            "Refreshing satoshi_addresses",
            self._sync_satoshi_addresses_from_outputs,
        )

        if rebuild_player_tables:
            self.add_player_wallets()

        if rebuild_top_tables:
            self.add_top_player_wallets(dictionary, limit=top_limit)

        if skipped_during_enrichment:
            print(f"Skipped {skipped_during_enrichment} txids during enrichment because they were unavailable locally")
        if api_fallback_failures:
            print(f"API fallback failed for {api_fallback_failures} txids. See tx_api_fallback_log for details.")

        return len(local_txids) + (len(api_txids) if self.api_fallback else 0)

    def _fetch_api_payload(self, txid):
        tx_id_str = str(txid)
        reason = "missing_prefix" if tx_id_str.startswith(MISSING_PREFIX) else "missing_from_filtered"
        api_tx_id = tx_id_str[len(MISSING_PREFIX):] if tx_id_str.startswith(MISSING_PREFIX) else tx_id_str
        payload = self.get_tx_info_from_api(api_tx_id)
        return tx_id_str, reason, payload

    def _run_api_fallback_phase(self, txids_with_reasons, workers=8):
        total_api = len(txids_with_reasons)
        if total_api == 0:
            return {"requested": 0, "succeeded": 0, "failed": 0}

        print(f"Running WalletExplorer API fallback for {total_api} txids with {workers} workers...")
        progress_bar = self._progress_bar(total=total_api, desc="API fallback tx structure", unit="tx")
        failures = 0
        successes = 0

        with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
            future_map = {}
            for txid, reason in txids_with_reasons:
                self._log_fallback(txid, reason, "api_requested")
                future_map[executor.submit(self._fetch_api_payload, txid)] = (txid, reason)

            for future in as_completed(future_map):
                txid, reason = future_map[future]
                _, _, payload = future.result()
                if "error" in payload:
                    failures += 1
                    self._log_fallback(txid, reason, "api_failed", payload["error"])
                else:
                    self.add_tx_inout(payload, txid, commit=False)
                    successes += 1
                    self._log_fallback(txid, reason, "api_succeeded")
                if progress_bar is not None:
                    progress_bar.update(1)

        self.conn.commit()
        if progress_bar is not None:
            progress_bar.close()

        return {"requested": total_api, "succeeded": successes, "failed": failures}

    def augment_existing_db(self, dictionary, include_all_txs=False, rebuild_player_tables=False,
                            rebuild_top_tables=False, top_limit=50, engine="bulk",
                            sqlite_profile="balanced", workers=8):
        """
        Hybrid enrichment path:
        - keeps the existing DB rows as the source of truth
        - derives satoshi_addresses from outputs instead of rescanning filteredDice
        - bulk enriches missing inputs/outputs from filteredDice by file offset
        - uses API fallback only for txids unresolved locally
        """
        if engine == "legacy":
            total = self._augment_existing_db_legacy(
                dictionary,
                include_all_txs=include_all_txs,
                rebuild_player_tables=rebuild_player_tables,
                rebuild_top_tables=rebuild_top_tables,
                top_limit=top_limit,
            )
            self.last_augment_summary = {
                "engine": "legacy",
                "profile": None,
                "local_total": total,
                "local_inserted": total,
                "local_missing_mapping": 0,
                "api_requested": 0,
                "api_succeeded": 0,
                "api_failed": 0,
                "rebuild_player_tables": rebuild_player_tables,
                "rebuild_top_tables": rebuild_top_tables,
            }
            return total

        if tqdm is None:
            print("warning: tqdm not installed, running augment without progress bars")

        phase_times = {}
        start_total = time.perf_counter()
        print("Loading dice chances into the DB...")
        self.load_dice_chances_to_db(dictionary)

        print(f"Applying SQLite augment profile: {sqlite_profile}")
        if sqlite_profile == "aggressive":
            print("warning: aggressive SQLite profile disables durability safeguards during the bulk phase")
        self._apply_sqlite_augment_profile(sqlite_profile)
        try:
            print("Building pending tx sets from the DB and filteredDice index...")
            phase_start = time.perf_counter()
            self._create_pending_tx_tables(include_all_txs=include_all_txs)
            local_total = self._count_temp_rows("temp_pending_local")
            api_missing_total = self._count_temp_rows("temp_pending_api")
            phase_times["pending"] = time.perf_counter() - phase_start

            print(f"Found {local_total} txids to enrich from filteredDice.txt")
            if api_missing_total:
                if self.api_fallback:
                    print(f"Falling back to WalletExplorer API for {api_missing_total} DB txids not present in filteredDice.txt")
                else:
                    print(f"Skipping {api_missing_total} DB txids that are not present in filteredDice.txt")

            if include_all_txs:
                print("Clearing existing local structure for reprocessing...")
                phase_start = time.perf_counter()
                self._delete_existing_rows_for_reprocess()
                phase_times["clear_existing"] = time.perf_counter() - phase_start

            phase_start = time.perf_counter()
            local_summary = self._bulk_enrich_local_txids(dictionary)
            phase_times["bulk_local"] = time.perf_counter() - phase_start

            api_txids_with_reasons = [
                (row[0], "missing_from_filtered")
                for row in self.conn.execute("SELECT txid FROM temp_pending_api ORDER BY txid")
            ]
            api_txids_with_reasons.extend(
                (txid, "missing_mapping")
                for txid in local_summary["missing_mapping_txids"]
            )

            phase_start = time.perf_counter()
            api_summary = {"requested": 0, "succeeded": 0, "failed": 0}
            if api_txids_with_reasons and self.api_fallback:
                api_summary = self._run_api_fallback_phase(api_txids_with_reasons, workers=workers)
            else:
                for txid, reason in api_txids_with_reasons:
                    self._log_fallback(txid, reason, "skipped_no_api_fallback")
            phase_times["api_fallback"] = time.perf_counter() - phase_start

            print("Refreshing satoshi_addresses from outputs...")
            phase_start = time.perf_counter()
            self._run_with_sql_progress(
                "Refreshing satoshi_addresses",
                self._sync_satoshi_addresses_from_outputs,
            )
            phase_times["satoshi_addresses"] = time.perf_counter() - phase_start

            if rebuild_player_tables:
                phase_start = time.perf_counter()
                self.add_player_wallets()
                phase_times["player_wallets"] = time.perf_counter() - phase_start

            if rebuild_top_tables:
                phase_start = time.perf_counter()
                self.add_top_player_wallets(dictionary, limit=top_limit)
                phase_times["top_player_wallets"] = time.perf_counter() - phase_start
        finally:
            self._restore_sqlite_after_bulk()
            self._detach_filtered_index()

        phase_times["total"] = time.perf_counter() - start_total

        self.last_augment_summary = {
            "engine": engine,
            "profile": sqlite_profile,
            "local_total": local_total,
            "local_processed": local_summary["processed"],
            "local_inserted": local_summary["inserted"],
            "local_missing_mapping": len(local_summary["missing_mapping_txids"]),
            "api_requested": api_summary["requested"],
            "api_succeeded": api_summary["succeeded"],
            "api_failed": api_summary["failed"],
            "rebuild_player_tables": rebuild_player_tables,
            "rebuild_top_tables": rebuild_top_tables,
            "phase_times": phase_times,
        }

        print("Augment summary:")
        print(
            f"  local processed={local_summary['processed']}/{local_total}, "
            f"inserted={local_summary['inserted']}, missing_mapping={len(local_summary['missing_mapping_txids'])}"
        )
        print(
            f"  api requested={api_summary['requested']}, "
            f"succeeded={api_summary['succeeded']}, failed={api_summary['failed']}"
        )
        print(
            "  timings="
            + ", ".join(
                f"{name}:{duration:.1f}s"
                for name, duration in phase_times.items()
            )
        )

        return local_summary["inserted"] + api_summary["succeeded"]

    def _load_secret_key_map(self, secret_key_path):
        if not secret_key_path:
            return {}

        secret_key_path = Path(secret_key_path)
        if not secret_key_path.exists():
            raise FileNotFoundError(f"Secret key file not found: {secret_key_path}")

        key_df = pd.read_csv(secret_key_path)
        expected_cols = {"date", "secret_key"}
        if not expected_cols.issubset(key_df.columns):
            raise ValueError(
                f"Secret key CSV must contain columns {sorted(expected_cols)}; "
                f"found {sorted(key_df.columns)}"
            )

        secret_key_map = {}
        for _, row in key_df.dropna(subset=["date", "secret_key"]).iterrows():
            date_key = str(row["date"])[:10]
            secret = row["secret_key"]
            if isinstance(secret, (str, bytes, bytearray)):
                secret_key_map[date_key] = secret
        return secret_key_map

    def _hmac_sha512(self, key, message):
        if isinstance(key, str):
            key = key.encode("utf-8")
        if isinstance(message, str):
            message = message.encode("utf-8")
        return hmac.new(key, message, hashlib.sha512).hexdigest()

    def _find_winner(self, lucky_number, less_than):
        return lucky_number < less_than

    def _active_same_day_algorithms(self, date_key):
        if date_key <= ALGO1_ONLY_END:
            return ("algo1",)
        if DISPUTED_SWITCH_START <= date_key <= DISPUTED_SWITCH_END:
            return ("algo1", "algo2")
        if date_key >= ALGO2_ONLY_START:
            return ("algo2",)
        return ()

    def _compute_same_day_validation_fields(self, bet_date, bet_txid, less_than, blockchain_win, out_index, secret_key_map):
        fields = {
            "algo1_lucky_number": None,
            "algo1_win": None,
            "algo1_is_same_day_key": None,
            "algo2_lucky_number": None,
            "algo2_win": None,
            "algo2_is_same_day_key": None,
        }

        date_key = str(bet_date)[:10]
        secret = secret_key_map.get(date_key)
        if not secret or not isinstance(secret, (str, bytes, bytearray)):
            return fields

        for algorithm in self._active_same_day_algorithms(date_key):
            if algorithm == "algo1":
                message = str(bet_txid)
            else:
                if out_index is None:
                    continue
                message = f"{bet_txid}:{out_index}"

            lucky_number = int(self._hmac_sha512(secret, message)[:4], 16)
            algo_win = int(self._find_winner(lucky_number, int(less_than)))
            fields[f"{algorithm}_lucky_number"] = lucky_number
            fields[f"{algorithm}_win"] = algo_win
            fields[f"{algorithm}_is_same_day_key"] = int(bool(algo_win) == bool(blockchain_win))

        return fields

    def _populate_temp_wager_validation_fields(self, secret_key_path):
        self.conn.execute("DROP TABLE IF EXISTS temp_wager_validation")
        self.conn.execute(
            """
            CREATE TEMP TABLE temp_wager_validation (
                bet_txid TEXT PRIMARY KEY,
                algo1_lucky_number INTEGER,
                algo1_win INTEGER,
                algo1_is_same_day_key INTEGER,
                algo2_lucky_number INTEGER,
                algo2_win INTEGER,
                algo2_is_same_day_key INTEGER
            )
            """
        )

        if not secret_key_path:
            print("No secret-key path supplied; leaving wager validation columns NULL.")
            return

        secret_key_map = self._load_secret_key_map(secret_key_path)
        if not secret_key_map:
            print("No secret keys loaded; leaving wager validation columns NULL.")
            return

        total_rows = self.conn.execute("SELECT COUNT(*) FROM temp_wager_events").fetchone()[0]
        if total_rows == 0:
            return

        print(f"Computing same-day key validation from {secret_key_path}...")
        progress_bar = self._progress_bar(
            total=total_rows,
            desc="Computing same-day key validation",
            unit="wager",
        )
        select_cur = self.conn.cursor()
        select_cur.execute(
            """
            SELECT
                bet_txid,
                bet_date,
                less_than,
                blockchain_win,
                out_index
            FROM temp_wager_events
            """
        )
        insert_sql = """
            INSERT OR REPLACE INTO temp_wager_validation (
                bet_txid,
                algo1_lucky_number,
                algo1_win,
                algo1_is_same_day_key,
                algo2_lucky_number,
                algo2_win,
                algo2_is_same_day_key
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """

        try:
            while True:
                rows = select_cur.fetchmany(50_000)
                if not rows:
                    break

                insert_rows = []
                for bet_txid, bet_date, less_than, blockchain_win, out_index in rows:
                    fields = self._compute_same_day_validation_fields(
                        bet_date,
                        bet_txid,
                        less_than,
                        blockchain_win,
                        out_index,
                        secret_key_map,
                    )
                    if all(value is None for value in fields.values()):
                        continue
                    insert_rows.append(
                        (
                            bet_txid,
                            fields["algo1_lucky_number"],
                            fields["algo1_win"],
                            fields["algo1_is_same_day_key"],
                            fields["algo2_lucky_number"],
                            fields["algo2_win"],
                            fields["algo2_is_same_day_key"],
                        )
                    )

                if insert_rows:
                    self.conn.executemany(insert_sql, insert_rows)
                if progress_bar is not None:
                    progress_bar.update(len(rows))
        finally:
            if progress_bar is not None:
                progress_bar.close()

    def build_wager_events(self, secret_key_path=None):
        """
        Rebuilds the derived wager_events table from the existing WalletExplorer
        identity data plus filteredDice-enriched transaction structure.

        Only valid resolved wagers are kept:
        - exactly one dice output in the bet transaction
        - a resolvable payout txid
        - at least one payout-side row in satoshi_tx_sent so the payout tx is known
        - refund-like rows are excluded
        """
        self._ensure_schema_extensions()
        self.conn.execute("DROP TABLE IF EXISTS temp_wager_events")
        print("Building wager_events from local DB data...")
        self._run_with_sql_progress(
            "Building wager_events",
            lambda: self.conn.execute(
                """
                CREATE TEMP TABLE temp_wager_events AS
                WITH unique_dice_outputs AS (
                    SELECT
                        o.og_txid AS bet_txid,
                        MIN(o.address) AS dice_address,
                        MIN(o.amount) AS bet_amount,
                        MIN(o.next_tx) AS payout_txid,
                        MIN(o.out_index) AS out_index,
                        MIN(dc.less_than) AS less_than
                    FROM outputs o
                    JOIN dice_chances dc ON dc.address = o.address
                    GROUP BY o.og_txid
                    HAVING COUNT(*) = 1
                ),
                resolved_wagers AS (
                    SELECT
                        st.txid AS bet_txid,
                        st.date AS bet_date,
                        st.block_height AS block_height,
                        st.received_from AS wallet_id,
                        udo.dice_address AS dice_address,
                        udo.bet_amount AS bet_amount,
                        udo.payout_txid AS payout_txid,
                        udo.out_index AS out_index,
                        udo.less_than AS less_than,
                        COALESCE(SUM(CASE WHEN sts.sent_to = st.received_from THEN sts.sent_amount ELSE 0 END), 0.0) AS payout_amount,
                        COALESCE(SUM(CASE WHEN sts.sent_to = '(fee)' THEN sts.sent_amount ELSE 0 END), 0.0) AS fee_amount,
                        COUNT(sts.txid) AS payout_row_count
                    FROM satoshi_tx_received st
                    JOIN unique_dice_outputs udo ON udo.bet_txid = st.txid
                    LEFT JOIN satoshi_tx_sent sts ON sts.txid = udo.payout_txid
                    WHERE st.received_from IS NOT NULL
                      AND udo.bet_amount IS NOT NULL
                      AND udo.bet_amount > 0
                      AND udo.payout_txid IS NOT NULL
                    GROUP BY
                        st.txid,
                        st.date,
                        st.block_height,
                        st.received_from,
                        udo.dice_address,
                        udo.bet_amount,
                        udo.payout_txid,
                        udo.out_index,
                        udo.less_than
                )
                SELECT
                    bet_txid,
                    bet_date,
                    block_height,
                    wallet_id,
                    dice_address,
                    bet_amount,
                    payout_txid,
                    payout_amount,
                    fee_amount,
                    CASE WHEN payout_amount > bet_amount THEN 1 ELSE 0 END AS blockchain_win,
                    payout_amount - bet_amount AS profit_amount,
                    less_than,
                    out_index,
                    NULL AS algo1_lucky_number,
                    NULL AS algo1_win,
                    NULL AS algo1_is_same_day_key,
                    NULL AS algo2_lucky_number,
                    NULL AS algo2_win,
                    NULL AS algo2_is_same_day_key
                FROM resolved_wagers
                WHERE payout_row_count > 0
                  AND NOT (payout_amount / bet_amount BETWEEN 0.95 AND 1.05)
                """
            ),
        )

        self._populate_temp_wager_validation_fields(secret_key_path)
        wager_count = self.conn.execute("SELECT COUNT(*) FROM temp_wager_events").fetchone()[0]
        print("Refreshing wager_events table...")
        self.conn.execute(
            """
            INSERT OR REPLACE INTO wager_events (
                bet_txid,
                bet_date,
                block_height,
                wallet_id,
                dice_address,
                bet_amount,
                payout_txid,
                payout_amount,
                fee_amount,
                blockchain_win,
                profit_amount,
                algo1_lucky_number,
                algo1_win,
                algo1_is_same_day_key,
                algo2_lucky_number,
                algo2_win,
                algo2_is_same_day_key
            )
            SELECT
                twe.bet_txid,
                twe.bet_date,
                twe.block_height,
                twe.wallet_id,
                twe.dice_address,
                twe.bet_amount,
                twe.payout_txid,
                twe.payout_amount,
                twe.fee_amount,
                twe.blockchain_win,
                twe.profit_amount,
                tv.algo1_lucky_number,
                tv.algo1_win,
                tv.algo1_is_same_day_key,
                tv.algo2_lucky_number,
                tv.algo2_win,
                tv.algo2_is_same_day_key
            FROM temp_wager_events twe
            LEFT JOIN temp_wager_validation tv
              ON tv.bet_txid = twe.bet_txid
            """
        )
        self.conn.execute(
            """
            DELETE FROM wager_events
            WHERE bet_txid NOT IN (SELECT bet_txid FROM temp_wager_events)
            """
        )
        self.conn.execute("DROP TABLE temp_wager_events")
        self.conn.execute("DROP TABLE IF EXISTS temp_wager_validation")
        self.refresh_wager_wallet_counts()
        self.conn.commit()
        print(f"Built {wager_count} wager_events rows")
        return wager_count

    def backfill_wager_validation(self, secret_key_path):
        """
        Fills the wager_events same-day validation columns from an existing
        wager_events table, without rebuilding wagers from raw transaction data.
        """
        self._ensure_schema_extensions()
        self.conn.execute("DROP TABLE IF EXISTS temp_wager_events")
        self.conn.execute("DROP TABLE IF EXISTS temp_wager_validation")

        print("Preparing existing wager_events for validation backfill...")
        self._run_with_sql_progress(
            "Preparing wager validation backfill",
            lambda: self.conn.execute(
                """
                CREATE TEMP TABLE temp_wager_events AS
                SELECT
                    we.bet_txid,
                    we.bet_date,
                    dc.less_than AS less_than,
                    we.blockchain_win,
                    MIN(o.out_index) AS out_index
                FROM wager_events we
                LEFT JOIN dice_chances dc
                  ON dc.address = we.dice_address
                LEFT JOIN outputs o
                  ON o.og_txid = we.bet_txid
                 AND o.address = we.dice_address
                GROUP BY
                    we.bet_txid,
                    we.bet_date,
                    dc.less_than,
                    we.blockchain_win
                """
            ),
        )

        self._populate_temp_wager_validation_fields(secret_key_path)
        validated_rows = self.conn.execute(
            "SELECT COUNT(*) FROM temp_wager_validation"
        ).fetchone()[0]
        total_rows = self.conn.execute(
            "SELECT COUNT(*) FROM temp_wager_events"
        ).fetchone()[0]

        print("Refreshing wager_events validation columns...")
        self.conn.execute(
            """
            UPDATE wager_events
            SET
                algo1_lucky_number = NULL,
                algo1_win = NULL,
                algo1_is_same_day_key = NULL,
                algo2_lucky_number = NULL,
                algo2_win = NULL,
                algo2_is_same_day_key = NULL
            """
        )
        self.conn.execute(
            """
            UPDATE wager_events
            SET
                algo1_lucky_number = (
                    SELECT tv.algo1_lucky_number
                    FROM temp_wager_validation tv
                    WHERE tv.bet_txid = wager_events.bet_txid
                ),
                algo1_win = (
                    SELECT tv.algo1_win
                    FROM temp_wager_validation tv
                    WHERE tv.bet_txid = wager_events.bet_txid
                ),
                algo1_is_same_day_key = (
                    SELECT tv.algo1_is_same_day_key
                    FROM temp_wager_validation tv
                    WHERE tv.bet_txid = wager_events.bet_txid
                ),
                algo2_lucky_number = (
                    SELECT tv.algo2_lucky_number
                    FROM temp_wager_validation tv
                    WHERE tv.bet_txid = wager_events.bet_txid
                ),
                algo2_win = (
                    SELECT tv.algo2_win
                    FROM temp_wager_validation tv
                    WHERE tv.bet_txid = wager_events.bet_txid
                ),
                algo2_is_same_day_key = (
                    SELECT tv.algo2_is_same_day_key
                    FROM temp_wager_validation tv
                    WHERE tv.bet_txid = wager_events.bet_txid
                )
            WHERE EXISTS (
                SELECT 1
                FROM temp_wager_validation tv
                WHERE tv.bet_txid = wager_events.bet_txid
            )
            """
        )
        self.conn.execute("DROP TABLE temp_wager_events")
        self.conn.execute("DROP TABLE IF EXISTS temp_wager_validation")
        self.conn.commit()
        print(
            f"Backfilled wager validation for {validated_rows} wagers "
            f"({total_rows} existing wager_events rows scanned)"
        )
        return validated_rows

    def refresh_wager_wallet_counts(self):
        print("Refreshing wager_wallet_counts...")
        self.conn.execute("DELETE FROM wager_wallet_counts")
        self._run_with_sql_progress(
            "Refreshing wager_wallet_counts",
            lambda: self.conn.execute(
                """
                INSERT INTO wager_wallet_counts (
                    wallet_id,
                    dice_address,
                    bet_count
                )
                SELECT
                    wallet_id,
                    dice_address,
                    COUNT(*) AS bet_count
                FROM wager_events
                WHERE wallet_id IS NOT NULL
                GROUP BY wallet_id, dice_address
                """
            ),
        )

    def add_tx_inout(self, tx_json, og_tx_id, commit=True):
        if "error" in tx_json:
            raise ValueError(tx_json["error"])

        self.conn.execute(
            """
            UPDATE satoshi_tx_received
            SET block_height = ?, block_pos = ?
            WHERE txid = ?
            """,
            (tx_json.get("block_height"), tx_json.get("block_pos"), str(og_tx_id)),
        )

        inputs = tx_json.get("in", [])
        input_rows = [
            (
                row["address"],
                row["amount"],
                row.get("prev_tx", row.get("next_tx")),
                str(og_tx_id),
                in_index,
            )
            for in_index, row in enumerate(inputs)
        ]
        if input_rows:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO inputs
                (address, amount, prev_tx, og_txid, in_index)
                VALUES (?, ?, ?, ?, ?)
                """,
                input_rows,
            )

            current_wallet_id = self.conn.execute(
                """
                SELECT received_from
                FROM satoshi_tx_received
                WHERE txid = ?
                """,
                (str(og_tx_id),),
            ).fetchone()
            current_wallet_id = current_wallet_id[0] if current_wallet_id else None

            for row in inputs:
                prev_tx = row.get("prev_tx", row.get("next_tx"))
                relative_pos = row.get("relative_pos")
                if prev_tx is None or relative_pos is None:
                    continue
                self.conn.execute(
                    """
                    UPDATE outputs
                    SET next_tx = ?,
                        wallet_id = CASE
                            WHEN address LIKE '1dice%' THEN address
                            ELSE COALESCE(?, wallet_id, address)
                        END
                    WHERE og_txid = ? AND out_index = ?
                    """,
                    (str(og_tx_id), current_wallet_id, str(prev_tx), int(relative_pos)),
                )

        outputs = tx_json.get("out", [])
        output_rows = [
            (
                row["address"],
                self._resolve_output_wallet_id(row["address"], row.get("next_tx"), row.get("wallet_id")),
                row["amount"],
                row.get("next_tx"),
                str(og_tx_id),
                out_index,
            )
            for out_index, row in enumerate(outputs)
        ]
        if output_rows:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO outputs
                (address, wallet_id, amount, next_tx, og_txid, out_index)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                output_rows,
            )

        if commit:
            self.conn.commit()

    def _resolve_output_wallet_id(self, address, next_tx, fallback_wallet_id):
        """
        Prefer wallet ids already known from the WalletExplorer CSV and only fall
        back to the raw address when the local DB cannot infer anything better.
        """
        if fallback_wallet_id:
            return fallback_wallet_id

        if not address.startswith("1dice") and next_tx:
            row = self.conn.execute(
                """
                SELECT received_from
                FROM satoshi_tx_received
                WHERE txid = ?
                """,
                (str(next_tx),),
            ).fetchone()
            if row and row[0]:
                return row[0]

        return address

    def parse_tx_json(self, tx_json, og_tx_id):
        block_height = tx_json.get("block_height", None)
        block_pos = tx_json.get("block_pos", None)

        final_inputs = None
        final_outputs = None

        inputs = tx_json.get("in", [])
        if inputs:
            final_inputs = pd.DataFrame(
                [
                    {
                        "address": row["address"],
                        "amount": row["amount"],
                        "prev_tx": row.get("prev_tx", row.get("next_tx")),
                        "og_txid": str(og_tx_id),
                        "in_index": in_index,
                    }
                    for in_index, row in enumerate(inputs)
                ]
            )

        outputs = tx_json.get("out", [])
        if outputs:
            final_outputs = pd.DataFrame(
                [
                    {
                        "address": row["address"],
                        "wallet_id": row.get("wallet_id"),
                        "amount": row["amount"],
                        "next_tx": row.get("next_tx"),
                        "og_txid": str(og_tx_id),
                        "out_index": out_index,
                    }
                    for out_index, row in enumerate(outputs)
                ]
            )

        return block_height, block_pos, final_inputs, final_outputs

    def add_player_wallets(self, satoshi_wallet_id="0050fa30353702a9"):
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
            print("Player wallets added to db!")
        except Exception as exc:
            print(f"Error adding player wallets: {exc}")
            self.conn.rollback()

    def add_top_player_wallets(self, dice_addresses, limit=50):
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
                self.conn.execute(query, (address, address, limit))
                self.conn.commit()
                print(f"Top player wallets added for {address}")
            except Exception as exc:
                print(f"Error adding player wallets: {exc}")
                self.conn.rollback()

    def close(self):
        self._detach_filtered_index()
        self.conn.close()


class HelperInterface(FilteredDiceFileCommunicator, WalletExplorerApiCommunicator, DatabaseHelper):
    """
    Unified helper that keeps WalletExplorer CSV wallet ids while sourcing
    transaction structure from filteredDice.txt only.
    """

    def __init__(self, db_path, filtered_dice_path="filteredDice.txt", api_fallback=False, fallback_log_path=None):
        FilteredDiceFileCommunicator.__init__(self, filtered_dice_path)
        DatabaseHelper.__init__(self, db_path, filtered_dice_path, filtered_dice_source=self)
        WalletExplorerApiCommunicator.__init__(self)
        self.api_fallback = api_fallback
        if fallback_log_path is None:
            self.fallback_log_path = self.db_path.with_suffix(self.db_path.suffix + ".api_fallback_log.csv")
        else:
            self.fallback_log_path = Path(fallback_log_path)
        self._fallback_log_header_written = self.fallback_log_path.exists() and self.fallback_log_path.stat().st_size > 0

    def _append_fallback_csv_log(self, txid, reason, status, detail=None):
        self.fallback_log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.fallback_log_path.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            if not self._fallback_log_header_written:
                writer.writerow(["logged_at", "txid", "reason", "status", "detail"])
                self._fallback_log_header_written = True
            writer.writerow(
                [
                    datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    str(txid),
                    reason,
                    status,
                    detail or "",
                ]
            )

    def _log_fallback(self, txid, reason, status, detail=None):
        self._record_api_fallback_event(txid, reason, status, detail)
        self._append_fallback_csv_log(txid, reason, status, detail)

    def top_up_wallet_explorer_wallet(self, wallet_id, page_size=100):
        """
        Extends the DB past the imported WalletExplorer CSV by paging the
        WalletExplorer wallet API from newest transactions backwards until a
        page contains only rows already known to the DB.
        """
        wallet_id = str(wallet_id).strip()
        if not wallet_id:
            raise ValueError("wallet_id is required for WalletExplorer API top-up")

        print(
            f"Top-up from WalletExplorer wallet API for wallet {wallet_id}...",
            flush=True,
        )
        progress_bar = self._progress_bar(desc="WalletExplorer wallet API top-up", unit="page")
        offset = 0
        pages_fetched = 0
        inserted_received = 0
        inserted_sent = 0

        try:
            while True:
                payload = self.get_wallet_txs_from_api(wallet_id, from_offset=offset, count=page_size)
                if "error" in payload:
                    raise RuntimeError(payload["error"])
                if not payload.get("found", False):
                    raise RuntimeError(f"wallet {wallet_id} not found by WalletExplorer API")

                tx_rows = payload.get("txs", [])
                if not tx_rows:
                    break

                received_candidates = [
                    row for row in tx_rows
                    if row.get("type") == "received" and row.get("txid") and row.get("wallet_id")
                ]
                sent_candidates = [
                    row for row in tx_rows
                    if row.get("type") == "sent" and row.get("txid") and row.get("wallet_id")
                ]

                existing_received = set()
                if received_candidates:
                    placeholders = ",".join("?" for _ in received_candidates)
                    existing_received = {
                        row[0]
                        for row in self.conn.execute(
                            f"""
                            SELECT txid
                            FROM satoshi_tx_received
                            WHERE txid IN ({placeholders})
                            """,
                            tuple(row["txid"] for row in received_candidates),
                        )
                    }

                existing_sent = set()
                if sent_candidates:
                    sent_txids = sorted({row["txid"] for row in sent_candidates})
                    placeholders = ",".join("?" for _ in sent_txids)
                    existing_sent = {
                        (row[0], row[1])
                        for row in self.conn.execute(
                            f"""
                            SELECT txid, sent_to
                            FROM satoshi_tx_sent
                            WHERE txid IN ({placeholders})
                            """,
                            tuple(sent_txids),
                        )
                    }

                received_rows = []
                sent_rows = []

                for row in tx_rows:
                    txid = row.get("txid")
                    counterparty_wallet = row.get("wallet_id")
                    tx_type = row.get("type")
                    amount = row.get("amount")
                    tx_time = row.get("time")
                    if not txid or counterparty_wallet in (None, "") or amount in (None, "") or tx_time in (None, ""):
                        continue

                    date_str = datetime.fromtimestamp(int(tx_time), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                    block_height = row.get("block_height")
                    block_pos = row.get("block_pos")

                    if tx_type == "received":
                        if txid in existing_received:
                            continue
                        received_rows.append(
                            (
                                date_str,
                                str(counterparty_wallet),
                                float(amount),
                                str(txid),
                                int(block_height) if block_height is not None else None,
                                int(block_pos) if block_pos is not None else None,
                            )
                        )
                    elif tx_type == "sent":
                        sent_key = (str(txid), str(counterparty_wallet))
                        if sent_key in existing_sent:
                            continue
                        sent_rows.append(
                            (
                                date_str,
                                str(counterparty_wallet),
                                float(amount),
                                str(txid),
                            )
                        )

                if received_rows:
                    self.conn.executemany(
                        """
                        INSERT OR IGNORE INTO satoshi_tx_received
                        (date, received_from, received_amount, txid, block_height, block_pos)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        received_rows,
                    )
                    inserted_received += len(received_rows)

                if sent_rows:
                    self.conn.executemany(
                        """
                        INSERT OR IGNORE INTO satoshi_tx_sent (date, sent_to, sent_amount, txid)
                        VALUES (?, ?, ?, ?)
                        """,
                        sent_rows,
                    )
                    inserted_sent += len(sent_rows)

                self.conn.commit()
                pages_fetched += 1
                if progress_bar is not None:
                    progress_bar.update(1)

                # The API returns newest rows first. Once we hit a page that adds
                # nothing, we have reached the CSV-covered portion of history.
                if not received_rows and not sent_rows:
                    break

                if len(tx_rows) < page_size:
                    break

                offset += len(tx_rows)
        finally:
            if progress_bar is not None:
                progress_bar.close()

        print(
            f"WalletExplorer API top-up complete: pages={pages_fetched}, "
            f"received_inserted={inserted_received}, sent_inserted={inserted_sent}",
            flush=True,
        )
        return {
            "pages_fetched": pages_fetched,
            "inserted_received": inserted_received,
            "inserted_sent": inserted_sent,
        }

    def initialize_satoshi_db(self, file_path, dictionary):
        self.load_satoshi_csv_to_db(file_path)
        self.load_dice_addresses_to_db(dictionary)
        self.load_dice_chances_to_db(dictionary)

    def augment_db_from_filtered_dice(self, dictionary, include_all_txs=False, rebuild_player_tables=False,
                                      rebuild_top_tables=False, top_limit=50, engine="bulk",
                                      sqlite_profile="balanced", workers=8):
        return self.augment_existing_db(
            dictionary,
            include_all_txs=include_all_txs,
            rebuild_player_tables=rebuild_player_tables,
            rebuild_top_tables=rebuild_top_tables,
            top_limit=top_limit,
            engine=engine,
            sqlite_profile=sqlite_profile,
            workers=workers,
        )

    def build_wager_dataset(self, secret_key_path=None):
        return self.build_wager_events(secret_key_path=secret_key_path)

    def process_tx(self, tx_id):
        check_if_present = "SELECT count(*) FROM inputs WHERE og_txid = ?"
        count = self.conn.execute(check_if_present, (str(tx_id),)).fetchone()[0]

        check_outputs = "SELECT count(*) FROM outputs WHERE og_txid = ?"
        count_out = self.conn.execute(check_outputs, (str(tx_id),)).fetchone()[0]

        if count > 0 and count_out > 0:
            return True

        tx_payload = self.get_tx_info_from_file(tx_id)
        fallback_reason = None
        if "error" in tx_payload:
            fallback_reason = "missing_from_filtered"
        elif tx_payload.get("has_missing_mappings"):
            fallback_reason = "missing_mapping"
        elif str(tx_id).startswith(MISSING_PREFIX):
            fallback_reason = "missing_prefix"

        if self.api_fallback and fallback_reason:
            self._log_fallback(tx_id, fallback_reason, "api_requested")
            api_tx_id = str(tx_id)
            if api_tx_id.startswith(MISSING_PREFIX):
                api_tx_id = api_tx_id[len(MISSING_PREFIX):]
            tx_payload = self.get_tx_info_from_api(api_tx_id)
            if "error" in tx_payload:
                self._log_fallback(tx_id, fallback_reason, "api_failed", tx_payload["error"])
                return False
            self._log_fallback(tx_id, fallback_reason, "api_succeeded")

        if "error" in tx_payload:
            self._log_fallback(tx_id, "missing_from_filtered", "unresolved_local_only", tx_payload["error"])
            return False

        self.add_tx_inout(tx_payload, tx_id)
        return True

    def process_player_wallets(self):
        self.add_player_wallets()

    def close(self):
        self.close_filtered_resources()
        self.conn.close()
