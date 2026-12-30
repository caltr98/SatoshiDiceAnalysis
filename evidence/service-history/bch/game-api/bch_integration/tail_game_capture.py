"""Cache the SatoshiDice /api/game response for every confirmed tail deposit."""

import argparse
import base64
import concurrent.futures
import hashlib
import http.client
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import pyarrow.parquet as pq

from scripts.materialize_bch_fairness_wagers import API, atomic_bytes

REPO = Path(__file__).resolve().parents[1]
REGISTER = REPO / "config/satoshidice-bch-targets.json"
CACHES = [
    REPO / "evidence/satoshidice/bch-fairness-wagers/raw/ambiguous_api_responses.json",
    REPO / "evidence/satoshidice/bch-rule-reconstruction/raw/targeted_game_api.json",
]
UA = "SatoshiDiceAnalysis-evidence/1.0"
LOCK = threading.Lock()
PAUSED = 0.0
ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def utc():
    return datetime.now(UTC).isoformat()


@contextmanager
def worker_lease(root, name):
    directory = root / "rules/game-api"
    directory.mkdir(parents=True, exist_ok=True)
    with closing(
        sqlite3.connect(directory / (name + ".lock.sqlite"), timeout=0)
    ) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        atomic_bytes(directory / (name + ".pid"), f"{os.getpid()}\n".encode())
        yield


def write(path, value):
    atomic_bytes(
        path,
        (json.dumps(value, separators=(",", ":"), ensure_ascii=False) + "\n").encode(),
    )


def script_for(address):
    value = 0
    for ch in address:
        value = value * 58 + ALPHABET.index(ch)
    binary = b"\0" * (len(address) - len(address.lstrip("1"))) + value.to_bytes(
        (value.bit_length() + 7) // 8, "big"
    )
    return checked_script(binary)


def checked_script(binary):
    if hashlib.sha256(hashlib.sha256(binary[:-4]).digest()).digest()[:4] != binary[-4:]:
        raise ValueError("Invalid Base58Check address")
    if binary[0] not in (0, 5) or len(binary) != 25:
        raise ValueError("Unsupported BCH address type")
    return (
        ("76a914" + binary[1:21].hex() + "88ac")
        if binary[0] == 0
        else ("a914" + binary[1:21].hex() + "87")
    )


def register():
    rows = json.loads(REGISTER.read_text())["targets"]
    scripts = {script_for(x["base58"]): x["base58"] for x in rows}
    aliases = {
        a: x["base58"]
        for x in rows
        for a in (x["base58"], x["cashaddr"], x["cashaddr"].split(":")[-1])
    }
    if len(scripts) != 11:
        raise ValueError("Expected the eleven reviewed BCH target scripts")
    return scripts, aliases


def deposit_output(row, o, scripts, aliases):
    script = scripts.get(o["script_hex"])
    addresses = {aliases[a] for a in (o["addresses"] or []) if a in aliases}
    if len(addresses) > 1 or (addresses and script not in addresses):
        raise ValueError("Target script and address disagree")
    return (
        None
        if not script
        else {
            "bet_txid": row["hash"],
            "bet_vout": o["index"],
            "base58_address": script,
            "stake_sats": o["value"],
            "block_height": row["block_number"],
            "block_pos": row["block_pos"],
        }
    )


def deposits(path, scripts, aliases):
    cols = [
        "hash",
        "block_number",
        "block_pos",
        "outputs.list.element.index",
        "outputs.list.element.addresses",
        "outputs.list.element.value",
        "outputs.list.element.script_hex",
    ]
    for batch in pq.ParquetFile(path).iter_batches(columns=cols):
        for row in batch.to_pylist():
            for o in row["outputs"]:
                if found := deposit_output(row, o, scripts, aliases):
                    yield found


def inventory(root, directory, receipt, scripts, aliases):
    source = json.loads(receipt.read_text())
    path = root / "tail" / receipt.with_suffix(".parquet").name
    if (
        source["status"] != "complete"
        or sha(path) != source["sha256"]
        or path.stat().st_size != source["bytes"]
    ):
        raise ValueError(f"Unverified tail partition {path}")
    records = list(deposits(path, scripts, aliases))
    return {
        "source": path.name,
        "source_sha256": source["sha256"],
        "first_height": source["first_height"],
        "last_height": source["last_height"],
        "deposits": records,
    }


def historical_cache():
    captures = {}
    for path in CACHES:
        for row in json.loads(path.read_text()):
            ids = urllib.parse.parse_qs(urllib.parse.urlsplit(row["url"]).query).get(
                "txid", []
            )
            if ids:
                captures[ids[0]] = {**row, "txid": ids[0], "cached_source": str(path)}
    return captures


def wait_limit():
    while True:
        with LOCK:
            delay = PAUSED - time.monotonic()
        if delay <= 0:
            return
        time.sleep(delay)


def retry_seconds(value, fallback):
    if not value:
        return fallback
    if value.strip().isdigit():
        return int(value)
    try:
        return max(
            0,
            (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds(),
        )
    except (TypeError, ValueError, OverflowError):
        return fallback


def rate_limit(value, default):
    global PAUSED
    seconds = retry_seconds(value, default)
    with LOCK:
        PAUSED = max(PAUSED, time.monotonic() + seconds)


def download(request):
    for attempt in range(1, 4):
        wait_limit()
        try:
            with urllib.request.urlopen(request, timeout=30) as resp:
                body = resp.read()
            return valid_body(body)
        except (OSError, http.client.HTTPException, InvalidGameBody) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
                rate_limit(exc.headers.get("Retry-After"), attempt)
            if attempt == 3:
                raise
            time.sleep(attempt)


class InvalidGameBody(ValueError):
    def __init__(self, body):
        super().__init__("The first-party game response is invalid JSON")
        self.body = body


def valid_body(body):
    try:
        json.loads(body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidGameBody(body) from exc
    return body


def failed_body(exc):
    if isinstance(exc, InvalidGameBody):
        return exc.body
    return exc.read() if isinstance(exc, urllib.error.HTTPError) else None


def error_record(txid, url, exc):
    row = {
        "txid": txid,
        "url": url,
        "fetch_status": "error",
        "captured_at_utc": utc(),
        "error": f"{type(exc).__name__}: {exc}",
    }
    body = failed_body(exc)
    if body is not None:
        row.update(
            error_body_base64=base64.b64encode(body).decode(),
            error_body_sha256=hashlib.sha256(body).hexdigest(),
        )
    return row


def capture(txid, directory, history):
    dest = directory / "responses" / (txid + ".json")
    if dest.exists():
        return
    if txid in history:
        write(dest, history[txid])
        return
    url = API + "?" + urllib.parse.urlencode({"txid": txid})
    try:
        raw = download(urllib.request.Request(url, headers={"User-Agent": UA}))
    except (OSError, http.client.HTTPException, InvalidGameBody) as exc:
        write(dest, error_record(txid, url, exc))
    else:
        store_response(dest, txid, url, raw)


def store_response(dest, txid, url, raw):
    metadata = {
        "txid": txid,
        "url": url,
        "fetch_status": "ok",
        "captured_at_utc": utc(),
        "body_sha256": hashlib.sha256(raw).hexdigest(),
        "body_bytes": len(raw),
    }
    body = (
        json.dumps(metadata, separators=(",", ":")).encode()[:-1]
        + b',"response":'
        + raw
        + b"}\n"
    )
    atomic_bytes(dest, body)


def scan_one(root, directory, receipt, history, targets):
    report = directory / "partitions" / receipt.name
    if report.exists():
        return
    path = directory / "deposits" / receipt.name
    if not path.exists():
        write(path, inventory(root, directory, receipt, *targets))
    rows = json.loads(path.read_text())["deposits"]
    ids = sorted({r["bet_txid"] for r in rows})
    print(
        utc(),
        receipt.stem,
        len(rows),
        "deposit outpoints;",
        len(ids),
        "distinct transactions",
        flush=True,
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda tx: capture(tx, directory, history), ids))
    write(
        report,
        {
            "status": "captured",
            "source_receipt": receipt.name,
            "inventory_sha256": sha(path),
            "txids": len(ids),
            "outpoints": len(rows),
            "completed_at_utc": utc(),
        },
    )


def watch(root):
    directory = root / "rules/game-api"
    targets, history = register(), historical_cache()
    while True:
        for receipt in sorted((root / "manifests/tail").glob("transactions_*.json")):
            scan_one(root, directory, receipt, history, targets)
        if len(list((directory / "partitions").glob("transactions_*.json"))) == 19:
            return
        time.sleep(30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-root", type=Path, required=True)
    root = parser.parse_args().snapshot_root
    with worker_lease(root, "capture"):
        watch(root)
