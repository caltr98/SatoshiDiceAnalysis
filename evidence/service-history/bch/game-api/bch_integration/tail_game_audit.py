"""Verify operator game outpoints and payment claims against the pinned BCH tail."""

import argparse
import hashlib
import json
import os
import re
import tempfile
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from bch_integration.tail_game_capture import (
    REGISTER,
    script_for,
    sha,
    utc,
    worker_lease,
    write,
)
from scripts.materialize_bch_fairness_wagers import payload_games

HASH = re.compile(r"[a-fA-F0-9]{64}")
FIELDS = {
    "bet_txid": "string",
    "bet_vout": "int64",
    "base58_address": "string",
    "block_height": "int64",
    "block_pos": "int64",
    "stake_sats": "int64",
    "matched_operator": "bool",
    "observation_status": "string",
    "issues": "string",
    "capture_sha256": "string",
    "response_body_sha256": "string",
    "game_id": "int64",
    "operator_win": "bool",
    "operator_bet_sats": "int64",
    "operator_payout_sats": "int64",
    "operator_refund_sats": "int64",
    "payout_txid_claim": "string",
    "player_address": "string",
    "player_script": "string",
    "reported_target": "string",
    "rule_threshold": "int64",
    "operator_threshold": "int64",
    "roll": "int64",
    "win_matches_roll": "bool",
    "operator_overmax": "bool",
    "operator_error": "string",
    "standard_payout_sats": "int64",
    "standard_amount_matches": "bool",
    "server_seed_hash": "string",
    "plaintext_seed": "string",
    "seed_hash_verified": "bool",
    "random_seed": "string",
    "seed_commit_txid": "string",
}
SCHEMA = pa.schema([(k, pa.type_for_alias(v)) for k, v in FIELDS.items()])


def sats(value):
    if value is None:
        return None
    amount = Decimal(str(value)) * 100_000_000
    if amount != amount.to_integral_value() or amount < 0:
        raise ValueError(f"Invalid operator satoshi amount {value}")
    return int(amount)


def seed_verified(plain, commit):
    if not plain or not commit:
        return None
    return bool(
        HASH.fullmatch(plain)
        and HASH.fullmatch(commit)
        and hashlib.sha256(bytes.fromhex(plain)).hexdigest() == commit.lower()
    )


def physical_script(player):
    try:
        return script_for(player) if player else None
    except ValueError:
        return None


def finish(row, status, issues):
    row.update(observation_status=status, issues="|".join(issues))
    return row


def parse_game(row, game, rule):
    row.update(
        game_id=game.get("id"),
        operator_win=game.get("win"),
        operator_threshold=game.get("bet"),
        roll=game.get("roll"),
        operator_bet_sats=sats(game.get("betAmount")),
        operator_payout_sats=sats(game.get("payout")),
        operator_refund_sats=sats(game.get("refunded")),
        operator_overmax=game.get("overmax"),
        operator_error=game.get("error"),
        payout_txid_claim=game.get("payoutTxHash") or None,
        player_address=game.get("playerAddress"),
        player_script=physical_script(game.get("playerAddress")),
        reported_target=game.get("depositAddress"),
        server_seed_hash=game.get("serverSeedHash"),
        plaintext_seed=game.get("plainTextSeed"),
        random_seed=game.get("randomSeed"),
        seed_commit_txid=game.get("serverSeedTx"),
    )
    row["seed_hash_verified"] = seed_verified(
        row["plaintext_seed"], row["server_seed_hash"]
    )
    row["standard_payout_sats"] = (
        int(Decimal(rule["multiplier_decimal"]) * row["operator_bet_sats"])
        if row["operator_win"] and row["operator_bet_sats"] is not None
        else 0
    )
    row["standard_amount_matches"] = (
        row["standard_payout_sats"] == row["operator_payout_sats"]
    )


def validate(row):
    issues = []
    win, roll, threshold = row["operator_win"], row["roll"], row["operator_threshold"]
    if (
        row["operator_bet_sats"] is None
        or row["operator_refund_sats"] is None
        or row["operator_bet_sats"] + row["operator_refund_sats"] != row["stake_sats"]
    ):
        issues.append("deposit_not_executed_plus_refund")
    if threshold != row["rule_threshold"]:
        issues.append("threshold_differs_from_registered_address")
    if row["reported_target"] and row["reported_target"] != row["base58_address"]:
        issues.append("reported_target_differs")
    if row["seed_hash_verified"] is False:
        issues.append("published_seed_commitment_differs")
    for field in (
        "payout_txid_claim",
        "server_seed_hash",
        "random_seed",
        "seed_commit_txid",
    ):
        if row[field] and not HASH.fullmatch(str(row[field])):
            issues.append("invalid_" + field)
    if row["operator_error"] == "Bet under allowed minimum bet":
        valid = (
            roll == -1
            and win is False
            and row["operator_payout_sats"] == 0
            and row["operator_refund_sats"] == 0
        )
        return finish(
            row, "ignored_below_minimum" if valid and not issues else "review", issues
        )
    if row["operator_error"]:
        issues.append("operator_error")
    if (
        type(roll) is int
        and type(threshold) is int
        and 0 <= roll <= 65535
        and type(win) is bool
    ):
        row["win_matches_roll"] = (roll < threshold) == win
    if not row.get("win_matches_roll"):
        issues.append("roll_outcome_unverified")
    if (
        row["operator_payout_sats"] is None
        or (win is True and not row["operator_payout_sats"])
        or (win is False and row["operator_payout_sats"] != 0)
    ):
        issues.append("payout_outcome_unverified")
    if row["operator_refund_sats"] and row["operator_overmax"] is not True:
        issues.append("refund_without_overmax")
    return finish(row, "review" if issues else "validated", issues)


def operator_row(deposit, capture, digest, rule):
    row = dict(
        **deposit,
        matched_operator=False,
        capture_sha256=digest,
        rule_threshold=rule["roll_threshold"],
        response_body_sha256=capture.get("body_sha256"),
    )
    response = capture.get("response") or {}
    if (
        capture.get("fetch_status") != "ok"
        or not isinstance(response, dict)
        or response.get("status") != 200
    ):
        return finish(row, "no_operator_record", ["response_unavailable"])
    games = [
        g
        for g in payload_games(response)
        if g.get("depositTxHash") == row["bet_txid"]
        and g.get("vout") == row["bet_vout"]
    ]
    if len(games) != 1:
        return finish(
            row,
            "no_operator_record" if not games else "review",
            ["missing_exact_outpoint" if not games else "duplicate_exact_outpoint"],
        )
    return checked_result(dict(row, matched_operator=True), games[0], rule)


def checked_result(base, game, rule):
    row = base.copy()
    try:
        parse_game(row, game, rule)
        validate(row)
        pa.Table.from_pylist([row], schema=SCHEMA)
        return row
    except (ValueError, TypeError, OverflowError, InvalidOperation) as exc:
        return finish(base, "review", ["invalid_operator_field:" + type(exc).__name__])


def part_rows(directory, inventory, rules):
    txids = {}
    for deposit in inventory["deposits"]:
        tx = deposit["bet_txid"]
        if tx not in txids:
            path = directory / "responses" / (tx + ".json")
            raw = path.read_bytes()
            obj = json.loads(raw)
            if obj.get("txid") != tx:
                raise ValueError(
                    f"Cached response at {path} names a different transaction"
                )
            if obj.get("body_sha256"):
                body = raw.split(b',"response":', 1)[1][:-2]
                if hashlib.sha256(body).hexdigest() != obj["body_sha256"]:
                    raise ValueError("Captured HTTP body hash mismatch")
            txids[tx] = obj, hashlib.sha256(raw).hexdigest()
        yield operator_row(deposit, *txids[tx], rules[deposit["base58_address"]])


def validated_parts(root, directory, rules):
    summaries = []
    next_height = 961315
    for receipt in sorted((directory / "partitions").glob("transactions_*.json")):
        record = json.loads(receipt.read_text())
        deposit_path = directory / "deposits" / receipt.name
        if record["inventory_sha256"] != sha(deposit_path):
            raise ValueError("Deposit inventory changed")
        inv = json.loads(deposit_path.read_text())
        if inv["first_height"] > next_height:
            break
        if inv["first_height"] != next_height:
            raise ValueError("Overlapping BCH tail partitions")
        next_height = inv["last_height"] + 1
        source = root / "tail" / inv["source"]
        if sha(source) != inv["source_sha256"]:
            raise ValueError("Raw shard checksum differs from the deposit inventory")
        output = directory / "observations" / receipt.with_suffix(".parquet").name
        output.parent.mkdir(exist_ok=True)
        rows = list(part_rows(directory, inv, rules))
        pending = output.with_suffix(".parquet.partial")
        pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), pending)
        os.replace(pending, output)
        summaries.append(
            {
                "raw": source.name,
                "raw_sha256": inv["source_sha256"],
                "first_height": inv["first_height"],
                "last_height": inv["last_height"],
                "deposit_inventory_sha256": record["inventory_sha256"],
                "operator_sha256": sha(output),
                "deposits": len(rows),
                "distinct_transactions": record["txids"],
                "operator_partition": str(output),
            }
        )
    return summaries


def materialize(db, root, parts, source_tip, data_tip):
    db.read_parquet([p["operator_partition"] for p in parts]).create_view("games")
    db.read_parquet([str(root / "tail" / p["raw"]) for p in parts]).create_view("raw")
    db.execute("SET VARIABLE source_tip=?", [source_tip])
    db.execute("SET VARIABLE data_tip=?", [data_tip])
    db.execute(Path(__file__).with_name("tail_game_audit.sql").read_text())


def write_views(db, directory):
    for name, query in [
        ("game-outpoints", "FROM games ORDER BY block_height,block_pos,bet_vout"),
        (
            "game-payout-outpoints",
            "FROM resolved ORDER BY block_height,bet_txid,bet_vout",
        ),
    ]:
        pending = directory / (name + ".parquet.partial")
        db.sql(query).write_parquet(str(pending), compression="zstd")
        os.replace(pending, directory / (name + ".parquet"))


def compute(root, snapshot):
    directory = root / "rules/game-api"
    comparison = root / "rules/live-rule-comparison.json"
    rules_doc = json.loads(comparison.read_text())
    archived_rule = root / "rules" / rules_doc["live_capture"]["path"]
    if sha(archived_rule) != rules_doc["live_capture"]["capture_sha256"]:
        raise ValueError("Archived December rules differ from the rule comparison")
    rules = {r["base58_address"]: r for r in rules_doc["rows"]}
    parts = validated_parts(root, directory, rules)
    if not parts:
        return False
    end = parts[-1]["last_height"]
    with (
        tempfile.TemporaryDirectory(dir=directory) as tmp,
        duckdb.connect(
            str(Path(tmp) / "audit.db"), config={"threads": 2, "memory_limit": "4GB"}
        ) as db,
    ):
        materialize(db, root, parts, snapshot["source_tip"], snapshot["data_tip"])
        write_views(db, directory)
        counts = dict(
            db.sql(
                "SELECT resolution_status,count(*) FROM resolved GROUP BY resolution_status"
            ).fetchall()
        )
        outcomes = dict(
            db.sql(
                "SELECT observation_status,count(*) FROM games GROUP BY observation_status"
            ).fetchall()
        )
    outputs = {
        p.name: sha(p)
        for p in (
            directory / "game-outpoints.parquet",
            directory / "game-payout-outpoints.parquet",
        )
    }
    done = end == snapshot["data_tip"] and len(parts) == 19
    write(
        directory / "manifest.json",
        {
            "status": "complete" if done else "partial",
            "through_height": end,
            "data_tip": snapshot["data_tip"],
            "source_tip": snapshot["source_tip"],
            "source_tip_hash": snapshot["source_tip_hash"],
            "data_tip_hash": snapshot["data_tip_hash"],
            "register_sha256": sha(REGISTER),
            "rule_capture_sha256": rules_doc["live_capture"]["capture_sha256"],
            "rule_comparison_sha256": sha(comparison),
            "operator": outcomes,
            "physical": counts,
            "files": outputs,
            "partitions": parts,
            "completed_at_utc": utc(),
        },
    )
    print(utc(), "through", end, counts, flush=True)
    return done


def watch(root, snapshot):
    count = -1
    while True:
        available = len(
            list((root / "rules/game-api/partitions").glob("transactions_*.json"))
        )
        if available != count and compute(root, snapshot):
            return
        count = available
        time.sleep(30)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot-root", type=Path, required=True)
    p.add_argument("--snapshot", type=Path, required=True)
    args = p.parse_args()
    with worker_lease(args.snapshot_root, "audit"):
        watch(args.snapshot_root, json.loads(args.snapshot.read_text()))
