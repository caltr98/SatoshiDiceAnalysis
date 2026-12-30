#!/usr/bin/env python3
"""Reconstruct address-specific SatoshiDice BCH rule history.

The immutable wager ledger is read only.  Network access is optional and is
used only to preserve a small, targeted set of first-party game records around
known rule transitions.  Archive timestamps are observations, not invented
activation heights.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import pathlib
import time
import urllib.request
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq


ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "evidence" / "satoshidice" / "bch-rule-reconstruction"
API = "https://www.satoshidice.com/api/game"

# Address order is the site's published multiplier order.
MODERN_MULTIPLIERS = [1000.0, 100.0, 50.0, 25.0, 10.0, 3.0, 2.0, 1.5, 1.33, 1.10, 1.05]
REGIMES = {
    "original": {
        "thresholds": [64, 1024, 4096, 8192, 16384, 32678, 40960, 49152, 24576, 57344, 61440],
        "multipliers": [1013.74, 63.35, 15.83, 7.91, 3.95, 1.98, 1.58, 1.31, 2.63, 1.12, 1.05],
        "evidence_status": "official_games_and_repeated_exact_payouts",
    },
    "intermediate_low_edge": {
        "thresholds": [65, 650, 1305, 2609, 6521, 21736, 32604, 43472, 49030, 59280, 62102],
        "multipliers": MODERN_MULTIPLIERS,
        "evidence_status": "first_party_game_api_scan",
    },
    "one_percent": {
        "thresholds": [65, 649, 1298, 2596, 6488, 21627, 32440, 43253, 48782, 58982, 61790],
        "multipliers": MODERN_MULTIPLIERS,
        "evidence_status": "complete_archived_first_party_rule_table",
    },
    "three_percent": {
        "thresholds": [64, 635, 1271, 2542, 6356, 21189, 31784, 42379, 47796, 57789, 60541],
        "multipliers": MODERN_MULTIPLIERS,
        "evidence_status": "complete_archived_and_live_first_party_rule_table",
    },
}

# Height-only defaults. Block 578470 is intentionally absent because both
# 2019 regimes occur in it; exact first-party event observations cover it.
EPOCH_BOUNDS = {
    "original": (0, 568538),
    "intermediate_low_edge": (568538, 578470),
    "one_percent": (578471, 697088),
    "three_percent": (697088, None),
}

# Sparse scans recover every intermediate threshold and exact adjacent game
# boundaries without crawling the complete nine-million-game API.
GAME_IDS = sorted(
    set(range(547500, 550501, 10))
    | set(range(549100, 549176))
    | set(range(5655500, 5655701))
    | {538500}
)
TRANSITION_BLOCK_RANGES = [(578465, 578520), (697084, 697091)]


def sha256_path(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_bytes(path: pathlib.Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def write_parquet(rows: list[dict[str, Any]], path: pathlib.Path) -> None:
    table = pa.Table.from_pylist(rows)
    temporary = path.with_suffix(path.suffix + ".partial")
    pq.write_table(table, temporary, compression="zstd")
    os.replace(temporary, path)


def fetch_json(url: str, attempts: int = 3) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": "SatoshiDiceAnalysis-evidence/1.0"})
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except Exception as error:
            last_error = error
            if attempt + 1 < attempts:
                time.sleep(attempt + 1)
    assert last_error is not None
    raise last_error


def payload_games(response: dict[str, Any]) -> list[dict[str, Any]]:
    payload = response.get("payload")
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return [game for game in payload if isinstance(game, dict)]
    return []


def scan_api(
    cache_path: pathlib.Path,
    txids: list[str],
    refresh: bool,
) -> list[dict[str, Any]]:
    cached: dict[str, dict[str, Any]] = {}
    if cache_path.exists():
        for item in json.loads(cache_path.read_text(encoding="utf-8")):
            cached[item["key"]] = item

    requests = [(f"id:{game_id}", f"{API}?id={game_id}") for game_id in GAME_IDS]
    requests.extend((f"txid:{txid}", f"{API}?txid={txid}") for txid in txids)
    missing = [(key, url) for key, url in requests if refresh or key not in cached]

    def capture(item: tuple[str, str]) -> dict[str, Any]:
        key, url = item
        try:
            response = fetch_json(url)
            return {
                "key": key,
                "url": url,
                "fetch_status": "ok",
                "response": response,
            }
        except Exception as error:
            return {
                "key": key,
                "url": url,
                "fetch_status": "error",
                "error_type": type(error).__name__,
                "error": str(error),
            }

    if missing:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            for completed, item in enumerate(executor.map(capture, missing), start=1):
                cached[item["key"]] = item
                if completed % 50 == 0:
                    encoded = (
                        json.dumps(
                            sorted(cached.values(), key=lambda row: row["key"]),
                            indent=2,
                        )
                        + "\n"
                    ).encode()
                    atomic_bytes(cache_path, encoded)
        encoded = (json.dumps(sorted(cached.values(), key=lambda row: row["key"]), indent=2) + "\n").encode()
        atomic_bytes(cache_path, encoded)
    return list(cached.values())


def api_game_rows(captures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: dict[tuple[int, str], dict[str, Any]] = {}
    for capture in captures:
        if capture.get("fetch_status") != "ok":
            continue
        for game in payload_games(capture["response"]):
            if game.get("id") is None or game.get("depositTxHash") is None:
                continue
            key = (int(game["id"]), str(game["depositTxHash"]))
            unique[key] = {
                "game_id": key[0],
                "deposit_txid": key[1],
                "deposit_vout": game.get("vout"),
                "roll_threshold": game.get("bet"),
                "roll": game.get("roll"),
                "win": game.get("win"),
                "bet_amount_bch": game.get("betAmount"),
                "payout_amount_bch": game.get("payout"),
                "timestamp_unix_ms": game.get("timestampUnix"),
                "source_url": f"{API}?id={key[0]}",
                "observation_status": "live_first_party_game_api",
            }
    return sorted(unique.values(), key=lambda row: row["game_id"])


def inventory_rows(targets: list[dict[str, str]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for regime, values in REGIMES.items():
        for index, target in enumerate(targets):
            threshold = values["thresholds"][index]
            multiplier = values["multipliers"][index]
            rows.append(
                {
                    "regime": regime,
                    "address": target["base58"],
                    "cashaddr": target["cashaddr"],
                    "roll_threshold": threshold,
                    "roll_domain": 65536,
                    "comparison_operator": "<",
                    "win_probability": threshold / 65536.0,
                    "multiplier_decimal": multiplier,
                    "expected_return_ratio": threshold / 65536.0 * multiplier,
                    "house_edge": 1.0 - threshold / 65536.0 * multiplier,
                    "evidence_status": values["evidence_status"],
                }
            )
    return rows


def epoch_rows(inventory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for item in inventory:
        start, end = EPOCH_BOUNDS[item["regime"]]
        rows.append(
            {
                **item,
                "rule_id": f"bch-{item['regime']}-{item['address']}",
                "valid_from_height": start,
                "valid_to_height": end,
                "epoch_status": (
                    "event_overrides_required_at_height_578470"
                    if item["regime"] in {"intermediate_low_edge", "one_percent"}
                    else "analysis_epoch_from_observation_bracket"
                ),
            }
        )
    return rows


def regime_at_server_time(timestamp_unix_ms: int) -> str:
    """Classify a transition game by first-party server receipt time."""
    if timestamp_unix_ms < 1555383647000:
        return "intermediate_low_edge"
    if timestamp_unix_ms < 1626775448000:
        return "one_percent"
    return "three_percent"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--refresh-api", action="store_true")
    args = parser.parse_args()

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    events_path = ROOT / "evidence" / "combined-analysis" / "bch-legacy-wager-events.parquet"
    fairness_events_path = (
        ROOT
        / "evidence"
        / "satoshidice"
        / "bch-fairness-wagers"
        / "bch-fairness-wager-events.parquet"
    )
    rules_path = ROOT / "evidence" / "satoshidice" / "rule_observations.parquet"
    games_path = ROOT / "evidence" / "satoshidice" / "official_games_with_targets.parquet"
    targets_path = ROOT / "config" / "satoshidice-bch-targets.json"
    targets = json.loads(targets_path.read_text(encoding="utf-8"))["targets"]
    cash_to_base = {row["cashaddr"]: row["base58"] for row in targets}

    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    event_sql = events_path.as_posix().replace("'", "''")
    ranges = " OR ".join(f"block_height BETWEEN {start} AND {end}" for start, end in TRANSITION_BLOCK_RANGES)
    transition_events = con.execute(
        f"SELECT event_id, bet_txid, dice_address, block_height, block_pos, bet_date "
        f"FROM read_parquet('{event_sql}') WHERE {ranges} ORDER BY block_height, block_pos"
    ).to_arrow_table().to_pylist()
    txids = sorted({str(row["bet_txid"]) for row in transition_events})
    captures = scan_api(output / "raw" / "targeted_game_api.json", txids, args.refresh_api)
    api_rows = api_game_rows(captures)

    inventory = inventory_rows(targets)
    epochs = epoch_rows(inventory)
    event_by_txid = {row["bet_txid"]: row for row in transition_events}
    value_key = {(row["regime"], row["roll_threshold"]): row for row in inventory}
    overrides: list[dict[str, Any]] = []
    api_anchors: list[dict[str, Any]] = []
    for game in api_rows:
        event = event_by_txid.get(game["deposit_txid"])
        address = event["dice_address"] if event else None
        regime = None
        rule = None
        if game["roll_threshold"] is not None and game["timestamp_unix_ms"] is not None:
            regime = regime_at_server_time(int(game["timestamp_unix_ms"]))
            rule = value_key.get((regime, int(game["roll_threshold"])))
        address_rule_match = bool(rule and address == rule["address"])
        anchor = {
            **game,
            "dice_address": address,
            "regime": regime,
            "expected_regime_address": rule["address"] if rule else None,
            "address_rule_match": address_rule_match if event and rule else None,
        }
        if event:
            anchor.update(
                {
                    "event_id": event["event_id"],
                    "block_height": event["block_height"],
                    "block_pos": event["block_pos"],
                    "block_timestamp": event["bet_date"],
                }
            )
        api_anchors.append(anchor)
        if event and rule:
            overrides.append(
                {
                    "event_id": event["event_id"],
                    "bet_txid": event["bet_txid"],
                    "dice_address": address,
                    "block_height": event["block_height"],
                    "block_pos": event["block_pos"],
                    "game_id": game["game_id"],
                    "api_timestamp_unix_ms": game["timestamp_unix_ms"],
                    "regime": regime,
                    "roll_threshold": rule["roll_threshold"],
                    "win_probability": rule["win_probability"],
                    "multiplier_decimal": rule["multiplier_decimal"],
                    "expected_regime_address": rule["address"],
                    "address_rule_match": address_rule_match,
                    "observation_status": (
                        "exact_first_party_game_event"
                        if address_rule_match
                        else "exact_first_party_game_transient_address_mapping"
                    ),
                    "source_url": game["source_url"],
                }
            )

    override_ids = {row["event_id"] for row in overrides}
    unresolved_rules: list[dict[str, Any]] = []
    for event in transition_events:
        if not (578470 <= event["block_height"] <= 578508):
            continue
        if event["event_id"] in override_ids:
            continue
        candidates = [
            inventory_key
            for inventory_key in inventory
            if inventory_key["address"] == event["dice_address"]
            and inventory_key["regime"] in {"intermediate_low_edge", "one_percent"}
        ]
        unresolved_rules.append(
            {
                "event_id": event["event_id"],
                "bet_txid": event["bet_txid"],
                "dice_address": event["dice_address"],
                "block_height": event["block_height"],
                "block_pos": event["block_pos"],
                "candidate_regimes": json.dumps([row["regime"] for row in candidates]),
                "candidate_thresholds": json.dumps([row["roll_threshold"] for row in candidates]),
                "minimum_win_probability": min(row["win_probability"] for row in candidates),
                "maximum_win_probability": max(row["win_probability"] for row in candidates),
                "resolution_status": "missing_first_party_game_in_transient_address_mapping_interval",
            }
        )

    # Complete rule snapshots are already normalized; preserve them verbatim
    # as a reconstruction input rather than creating a second parser.
    snapshot_rows = pq.read_table(rules_path).to_pylist()

    # Compact settlement evidence: repeated rounded ratios, with expected
    # standard ratios flagged. Rare jackpot/augmentation ratios stay visible.
    game_table = pq.read_table(games_path).to_pylist()
    official_rows = []
    for row in game_table:
        if not row.get("win") or not row.get("bet_sats") or not row.get("payout_sats"):
            continue
        address = cash_to_base.get(row.get("target_address"))
        if not address:
            continue
        official_rows.append(
            {
                "address": address,
                "roll_threshold": int(row["roll_threshold"]),
                "payout_ratio_rounded_2": round(row["payout_sats"] / row["bet_sats"], 2),
                "timestamp_unix_ms": row["timestamp_unix_ms"],
                "game_id": row["game_id"],
            }
        )
    con.register("official_payouts", pa.Table.from_pylist(official_rows))
    payout_rows = con.execute(
        """
        SELECT address, roll_threshold, payout_ratio_rounded_2,
               count(*)::BIGINT AS observed_wins,
               min(timestamp_unix_ms) AS first_observed_timestamp_unix_ms,
               max(timestamp_unix_ms) AS last_observed_timestamp_unix_ms,
               min(game_id)::BIGINT AS first_game_id,
               max(game_id)::BIGINT AS last_game_id
        FROM official_payouts
        GROUP BY ALL
        ORDER BY address, roll_threshold, observed_wins DESC
        """
    ).to_arrow_table().to_pylist()

    # Three evidence brackets, retaining the distinction between service time
    # and chain observation. The middle transition uses adjacent game IDs.
    brackets = [
        {
            "from_regime": "original",
            "to_regime": "intermediate_low_edge",
            "last_old_game_id": None,
            "first_new_game_id": None,
            "last_old_timestamp_unix_ms": None,
            "first_new_timestamp_unix_ms": None,
            "last_old_block_height": 568537,
            "first_new_block_height": 568542,
            "accepted_events_strictly_between": 0,
            "status": "bracketed_no_target_bets",
            "note": "Repeated standard payout ratios change between the two observed blocks.",
        },
        {
            "from_regime": "intermediate_low_edge",
            "to_regime": "one_percent",
            "last_old_game_id": 549130,
            "first_new_game_id": 549131,
            "last_old_timestamp_unix_ms": 1555383632000,
            "first_new_timestamp_unix_ms": 1555383647000,
            "last_old_block_height": 578470,
            "first_new_block_height": 578470,
            "accepted_events_strictly_between": None,
            "status": "adjacent_first_party_games_mixed_chain_block",
            "note": "Chain position cannot order server receipt; use exact event overrides at the transition.",
        },
        {
            "from_regime": "one_percent",
            "to_regime": "three_percent",
            "last_old_game_id": 5655540,
            "first_new_game_id": 5655656,
            "last_old_timestamp_unix_ms": 1626775311000,
            "first_new_timestamp_unix_ms": 1626775448000,
            "last_old_block_height": 697086,
            "first_new_block_height": 697088,
            "accepted_events_strictly_between": 0,
            "status": "bracketed_no_target_bets",
            "note": "No API game exists for intervening IDs; no accepted target wager occurs in block 697087.",
        },
    ]

    # Policy observations remain separate from probability epochs.
    policy_rows: list[dict[str, Any]] = []
    distinct_policy: set[tuple[Any, ...]] = set()
    for row in snapshot_rows:
        key = (
            row["observed_at_wayback"], row["is_live_capture"], row["base58_address"],
            row["minimum_stake_sats"], row["maximum_stake_sats"],
        )
        if key in distinct_policy:
            continue
        distinct_policy.add(key)
        policy_rows.append(
            {
                "observed_at_wayback": row["observed_at_wayback"],
                "is_live_capture": row["is_live_capture"],
                "address": row["base58_address"],
                "minimum_stake_sats": row["minimum_stake_sats"],
                "maximum_stake_sats": row["maximum_stake_sats"],
                "overmax_refund_policy": None,
                "source_url": row["source_url"],
                "source_sha256": row["source_sha256"],
                "evidence_status": "first_party_rule_snapshot_observation",
            }
        )
    policy_rows.extend(
        [
            {
                "observed_at_wayback": "20170928003150",
                "is_live_capture": False,
                "address": None,
                "minimum_stake_sats": None,
                "maximum_stake_sats": None,
                "overmax_refund_policy": "excess_returned_only_on_win",
                "source_url": "https://satoshidice.com/rules",
                "source_sha256": sha256_path(ROOT / "evidence" / "satoshidice" / "raw" / "pages" / "20170928003150-rules.html"),
                "evidence_status": "archived_first_party_policy_text",
            },
            {
                "observed_at_wayback": "20200603",
                "is_live_capture": False,
                "address": None,
                "minimum_stake_sats": None,
                "maximum_stake_sats": None,
                "overmax_refund_policy": "excess_returned_on_win_or_loss",
                "source_url": "https://www.reddit.com/r/btc/comments/gw4ryd/satoshi_dice_update/",
                "source_sha256": None,
                "evidence_status": "dated_operator_announcement",
            },
        ]
    )

    con.register("epochs", pa.Table.from_pylist(epochs))
    con.register("overrides", pa.Table.from_pylist(overrides))
    con.register("unresolved_rules", pa.Table.from_pylist(unresolved_rules))
    if fairness_events_path.is_file():
        fairness_sql = fairness_events_path.as_posix().replace("'", "''")
        calibration_rows = con.execute(
            f"""
            SELECT
                dice_address AS address,
                count(*)::BIGINT AS number_of_bets,
                sum(blockchain_win)::BIGINT AS observed_wins,
                count(*) FILTER (WHERE win_probability IS NULL)::BIGINT
                    AS unresolved_rule_events,
                sum(win_probability_low)::DOUBLE AS expected_wins_low,
                sum(win_probability_high)::DOUBLE AS expected_wins_high,
                avg(blockchain_win)::DOUBLE AS observed_win_rate,
                avg(win_probability_low)::DOUBLE AS expected_win_rate_low,
                avg(win_probability_high)::DOUBLE AS expected_win_rate_high,
                100.0 * (
                    avg(blockchain_win) - avg(win_probability_high)
                )::DOUBLE AS win_rate_difference_pp_low,
                100.0 * (
                    avg(blockchain_win) - avg(win_probability_low)
                )::DOUBLE AS win_rate_difference_pp_high,
                'eligible_rule_aware_candidate_ledger' AS calibration_status
            FROM read_parquet('{fairness_sql}')
            GROUP BY dice_address
            ORDER BY dice_address
            """
        ).to_arrow_table().to_pylist()
        calibration_source = fairness_events_path
    else:
        calibration_rows = con.execute(
            f"""
            WITH assigned AS (
              SELECT e.dice_address, e.blockchain_win,
                     coalesce(o.win_probability, r.win_probability,
                              u.minimum_win_probability) AS probability_low,
                     coalesce(o.win_probability, r.win_probability,
                              u.maximum_win_probability) AS probability_high,
                     u.event_id IS NOT NULL AS is_rule_unresolved
              FROM read_parquet('{event_sql}') e
              LEFT JOIN overrides o ON o.event_id=e.event_id
              LEFT JOIN unresolved_rules u ON u.event_id=e.event_id
              LEFT JOIN epochs r ON o.event_id IS NULL AND u.event_id IS NULL
                 AND r.address=e.dice_address
                 AND e.block_height>=r.valid_from_height
                 AND (r.valid_to_height IS NULL OR e.block_height<r.valid_to_height)
            )
            SELECT dice_address AS address, count(*)::BIGINT AS number_of_bets,
                   sum(blockchain_win)::BIGINT AS observed_wins,
                   sum(is_rule_unresolved::INTEGER)::BIGINT AS unresolved_rule_events,
                   sum(probability_low)::DOUBLE AS expected_wins_low,
                   sum(probability_high)::DOUBLE AS expected_wins_high,
                   avg(blockchain_win)::DOUBLE AS observed_win_rate,
                   avg(probability_low)::DOUBLE AS expected_win_rate_low,
                   avg(probability_high)::DOUBLE AS expected_win_rate_high,
                   100.0*(avg(blockchain_win)-avg(probability_high))::DOUBLE
                       AS win_rate_difference_pp_low,
                   100.0*(avg(blockchain_win)-avg(probability_low))::DOUBLE
                       AS win_rate_difference_pp_high,
                   'legacy_accepted_ledger' AS calibration_status
            FROM assigned GROUP BY dice_address ORDER BY dice_address
            """
        ).to_arrow_table().to_pylist()
        calibration_source = events_path

    outputs = {
        "api_rule_observations.parquet": snapshot_rows,
        "rule_value_inventory.parquet": inventory,
        "game_rule_observations.parquet": api_anchors,
        "payout_multiplier_observations.parquet": payout_rows,
        "rule_transition_brackets.parquet": brackets,
        "rule_epochs.parquet": epochs,
        "event_rule_overrides.parquet": sorted(overrides, key=lambda row: (row["block_height"], row["block_pos"])),
        "unresolved_event_rules.parquet": unresolved_rules,
        "address_calibration.parquet": calibration_rows,
        "policy_epochs.parquet": policy_rows,
    }
    for name, rows in outputs.items():
        write_parquet(rows, output / name)

    # Coverage uses event override first, then the simple height epoch.
    coverage = con.execute(
        f"""
        WITH matched AS (
          SELECT e.event_id, count(o.event_id) AS override_matches,
                 count(u.event_id) AS unresolved_matches,
                 count(r.rule_id) AS epoch_matches
          FROM read_parquet('{event_sql}') e
          LEFT JOIN overrides o ON o.event_id=e.event_id
          LEFT JOIN unresolved_rules u ON u.event_id=e.event_id
          LEFT JOIN epochs r ON o.event_id IS NULL AND u.event_id IS NULL
             AND r.address=e.dice_address
             AND e.block_height>=r.valid_from_height
             AND (r.valid_to_height IS NULL OR e.block_height<r.valid_to_height)
          GROUP BY e.event_id
        )
        SELECT count(*)::BIGINT AS events,
               sum((override_matches=1 OR epoch_matches=1)::INTEGER)::BIGINT AS assigned_once,
               sum((unresolved_matches=1 OR (override_matches=0 AND epoch_matches=0))::INTEGER)::BIGINT AS unresolved,
               sum((override_matches>1 OR epoch_matches>1)::INTEGER)::BIGINT AS multiply_assigned
        FROM matched
        """
    ).fetchone()
    con.close()
    coverage_record = dict(zip(["events", "assigned_once", "unresolved", "multiply_assigned"], map(int, coverage)))

    matrix_lines = [
        "| Address | Original | Intermediate | One-percent | Three-percent |",
        "|---|---:|---:|---:|---:|",
    ]
    for target in targets:
        values = {
            row["regime"]: f"{row['roll_threshold']} @ {row['multiplier_decimal']:g}x"
            for row in inventory
            if row["address"] == target["base58"]
        }
        matrix_lines.append(
            f"| `{target['base58']}` | {values['original']} | "
            f"{values['intermediate_low_edge']} | {values['one_percent']} | "
            f"{values['three_percent']} |"
        )
    rule_matrix = "\n".join(matrix_lines)

    calibration_lines = [
        "| Address | Bets | Observed rate | Expected rate | Difference (pp) |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in calibration_rows:
        expected = (
            f"{row['expected_win_rate_low']:.6f}"
            if row["expected_win_rate_low"] == row["expected_win_rate_high"]
            else f"{row['expected_win_rate_low']:.6f}–{row['expected_win_rate_high']:.6f}"
        )
        difference = (
            f"{row['win_rate_difference_pp_low']:.4f}"
            if row["win_rate_difference_pp_low"] == row["win_rate_difference_pp_high"]
            else f"{row['win_rate_difference_pp_low']:.4f}–{row['win_rate_difference_pp_high']:.4f}"
        )
        calibration_lines.append(
            f"| `{row['address']}` | {row['number_of_bets']:,} | "
            f"{row['observed_win_rate']:.6f} | {expected} | {difference} |"
        )
    calibration_table = "\n".join(calibration_lines)

    readme = f"""# BCH rule reconstruction

This directory replaces the former timeless BCH rule snapshot with four
address-specific threshold/multiplier regimes.  It was rebuilt from 12
complete first-party rule snapshots, recovered first-party games, targeted
first-party API records, and exact settlement payouts.

## Result

- Rule regimes: 4
- Addresses per regime: 11
- Accepted BCH events checked: {coverage_record['events']:,}
- Assigned exactly once: {coverage_record['assigned_once']:,}
- Unresolved: {coverage_record['unresolved']:,}
- Multiply assigned: {coverage_record['multiply_assigned']:,}

## Address rule matrix

Each cell is `roll threshold @ payout multiplier`.  The exact null win
probability is `threshold / 65536` because the rule is `roll < threshold` on
the 16-bit roll domain.

{rule_matrix}

## Calibration by address

This is the per-address comparison over the rule-aware candidate ledger. The
two unresolved transition events remain in the backing data and produce tiny
expected-rate ranges for their addresses.

{calibration_table}

### Per-address plots

- `plots/address_fairness_observed_vs_expected.pdf`: wager-weighted expected
  rate and observed rate for every address.
- `plots/address_fairness_winrate_difference.pdf`: observed minus expected
  win rate in percentage points for every address.

Both plots include all resolved events; no address or bet-count cutoff is
applied. Address event counts are printed directly on the axes.

The old ±5% refund-band exclusion is not used here. Ordinary 1.05× wins are
restored from the full candidate ledger. Batched settlements are allocated by
exact payout subset or first-party game outcome; unresolved batches and
partial returns remain in the separate exclusions table.

Archived policy text says below-minimum target payments are ignored, but the
exact early activation times of all minimum-stake changes are not proven.
Very small zero-return target payments can therefore bias this descriptive
calibration downward. Do not call it a definitive service-fairness test until
the policy epochs are independently reconstructed.

The regimes are `original`, `intermediate_low_edge`, `one_percent`, and
`three_percent`.  The 16 April 2019 transition occurs inside one BCH block;
chain order does not reproduce server receipt order, so exact first-party
event overrides are required.  This is why `event_rule_overrides.parquet`
exists alongside the compact height epochs.

The two unresolved events are listed in `unresolved_event_rules.parquet`
with both adjacent candidate thresholds and their probability interval.  No
default rule is silently assigned to them.

Stake-limit and refund-policy observations are kept separately.  Their
archive/publication dates are not represented as exact activation heights.

## Rebuild

```text
python scripts/reconstruct_bch_rule_history.py
python scripts/plot_bch_address_fairness.py
python scripts/reconstruct_bch_rule_history.py --refresh-api
```

The second command refreshes only the bounded transition scan.  It does not
crawl the chain or modify the immutable wager Parquet.
"""
    atomic_bytes(output / "README.md", readme.encode())

    manifest = {
        "schema_version": 1,
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "interpretation": "Archive and API times are observations; event overrides preserve mixed-block service ordering.",
        "inputs": {
            str(path.relative_to(ROOT)): sha256_path(path)
            for path in [events_path, calibration_source, rules_path, games_path, targets_path]
        },
        "api_scan": {
            "game_ids_requested": len(GAME_IDS),
            "transition_txids_requested": len(txids),
            "normalized_games": len(api_rows),
            "event_overrides": len(overrides),
            "transient_address_mismatches": sum(not row["address_rule_match"] for row in overrides),
            "unresolved_transition_events": len(unresolved_rules),
            "cache": "raw/targeted_game_api.json",
        },
        "coverage": coverage_record,
        "outputs": {name: {"rows": len(rows), "sha256": sha256_path(output / name)} for name, rows in outputs.items()},
    }
    atomic_bytes(output / "manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
    print(json.dumps({"output": os.fspath(output), "coverage": coverage_record, "api_games": len(api_rows)}, indent=2))


if __name__ == "__main__":
    main()
