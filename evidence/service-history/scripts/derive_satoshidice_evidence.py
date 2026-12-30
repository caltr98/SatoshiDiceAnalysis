#!/usr/bin/env python3
"""Normalize frozen SatoshiDice rule observations and official game records."""

from __future__ import annotations

import argparse
import decimal
import json
import os
import pathlib
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import duckdb


SATOSHIS = decimal.Decimal(100_000_000)


def sats(value: Any) -> int:
    return int((decimal.Decimal(str(value)) * SATOSHIS).to_integral_exact())


def read_json(root: pathlib.Path, relative: str) -> Any:
    return json.loads((root / relative).read_text(encoding="utf-8"))


def normalize_rule_observations(
    root: pathlib.Path, manifest: dict[str, Any]
) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    captures = list(manifest["archive_captures"])
    if manifest.get("live_gamerules"):
        live = dict(manifest["live_gamerules"])
        live["timestamp"] = None
        captures.append(live)
    for capture in captures:
        if capture.get("json_kind") != "gamerules":
            continue
        payload = read_json(root, capture["path"])
        for address in payload["addresslist"]:
            rule = payload["addresses"][address]
            observations.append(
                {
                    "observed_at_wayback": capture.get("timestamp"),
                    "is_live_capture": capture.get("timestamp") is None,
                    "live_captured_at_utc": capture.get("captured_at_utc"),
                    "source_url": capture["original"],
                    "source_sha256": capture["capture_sha256"],
                    "base58_address": address,
                    "roll_threshold": int(rule["betnumber"]),
                    # The first-party UI computes chance as betnumber/betmax.
                    # Preserve the published denominator exactly (65535).
                    "published_roll_denominator": int(rule["betmax"]),
                    "comparison_operator": "<",
                    "minimum_stake_sats": sats(rule["min"]),
                    "maximum_stake_sats": sats(rule["max"]),
                    "multiplier_decimal": str(rule["multiplier"]),
                    "gamescount": int(payload["gamescount"]),
                }
            )
    return observations


def normalize_games(
    root: pathlib.Path, manifest: dict[str, Any]
) -> list[dict[str, Any]]:
    # A game may occur in several feeds/captures. Prefer the most complete
    # representation and retain how many official captures corroborate it.
    versions: dict[int, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
    for capture in manifest["archive_captures"]:
        if capture.get("json_kind") != "game_feed":
            continue
        payload = read_json(root, capture["path"])
        for game in payload:
            if isinstance(game.get("id"), int):
                versions.setdefault(game["id"], []).append((game, capture))

    rows: list[dict[str, Any]] = []
    for game_id, candidates in versions.items():
        game, capture = max(
            candidates,
            key=lambda pair: sum(value is not None for value in pair[0].values()),
        )
        rows.append(
            {
                "game_id": game_id,
                "deposit_txid": game.get("depositTxHash"),
                "deposit_vout": game.get("vout"),
                "payout_txid": game.get("payoutTxHash"),
                "roll_threshold": game.get("bet"),
                "roll": game.get("roll"),
                "win": game.get("win"),
                "bet_sats": (
                    sats(game["betAmount"])
                    if game.get("betAmount") is not None
                    else None
                ),
                "payout_sats": (
                    sats(game["payout"])
                    if game.get("payout") is not None
                    else None
                ),
                "refund_sats": (
                    sats(game["refunded"])
                    if game.get("refunded") is not None
                    else None
                ),
                "over_max": game.get("overmax"),
                "error": game.get("error"),
                "timestamp_unix_ms": game.get("timestampUnix"),
                "player_address": game.get("playerAddress"),
                "first_archive_timestamp": min(
                    item[1]["timestamp"] for item in candidates
                ),
                "official_capture_count": len(candidates),
                "source_url": capture["original"],
                "source_sha256": capture["capture_sha256"],
            }
        )
    return sorted(rows, key=lambda row: row["game_id"])


def write_parquet(rows: list[dict[str, Any]], path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    pq.write_table(pa.Table.from_pylist(rows), temporary, compression="zstd")
    os.replace(temporary, path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--evidence-dir",
        type=pathlib.Path,
        default=pathlib.Path("evidence/satoshidice"),
    )
    parser.add_argument(
        "--targets",
        type=pathlib.Path,
        default=pathlib.Path("config/satoshidice-bch-targets.json"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = args.evidence_dir.resolve()
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    rules = normalize_rule_observations(root, manifest)
    games = normalize_games(root, manifest)
    write_parquet(rules, root / "rule_observations.parquet")
    if games:
        write_parquet(games, root / "official_games.parquet")
    game_rule_count = 0
    resolved_path = root / "official_games_with_targets.parquet"
    game_rule_path = root / "game_rule_observations.parquet"
    if resolved_path.exists() and args.targets.exists():
        targets = json.loads(args.targets.read_text(encoding="utf-8"))
        address_map = {
            target["cashaddr"]: target["base58"]
            for target in targets["targets"]
        }
        resolved = pq.read_table(resolved_path).to_pylist()
        for row in resolved:
            row["canonical_base58"] = address_map.get(row["target_address"])
        connection = duckdb.connect()
        connection.register("resolved_games", pa.Table.from_pylist(resolved))
        observations = connection.execute(
            """
            SELECT
                canonical_base58,
                target_address AS cashaddr,
                roll_threshold,
                count(*)::BIGINT AS observed_games,
                min(timestamp_unix_ms) AS first_observed_timestamp_unix_ms,
                max(timestamp_unix_ms) AS last_observed_timestamp_unix_ms,
                arg_min(game_id, timestamp_unix_ms) AS first_observed_game_id,
                arg_max(game_id, timestamp_unix_ms) AS last_observed_game_id,
                arg_min(deposit_txid, timestamp_unix_ms)
                    AS first_observed_deposit_txid,
                arg_max(deposit_txid, timestamp_unix_ms)
                    AS last_observed_deposit_txid,
                min(bet_sats) AS minimum_observed_stake_sats,
                max(bet_sats) AS maximum_observed_stake_sats,
                'sparse_official_game_feed_observations'::VARCHAR
                    AS observation_status
            FROM resolved_games
            WHERE canonical_base58 IS NOT NULL
              AND roll_threshold IS NOT NULL
              AND timestamp_unix_ms IS NOT NULL
            GROUP BY canonical_base58, target_address, roll_threshold
            ORDER BY canonical_base58, first_observed_timestamp_unix_ms
            """
        ).fetch_arrow_table()
        connection.close()
        temporary = game_rule_path.with_suffix(
            game_rule_path.suffix + ".partial"
        )
        pq.write_table(observations, temporary, compression="zstd")
        os.replace(temporary, game_rule_path)
        game_rule_count = observations.num_rows
    print(
        json.dumps(
            {
                "rule_observations": len(rules),
                "official_games": len(games),
                "game_rule_observations": game_rule_count,
                "rule_output": os.fspath(root / "rule_observations.parquet"),
                "games_output": (
                    os.fspath(root / "official_games.parquet")
                    if games
                    else None
                ),
                "game_rule_output": (
                    os.fspath(game_rule_path) if game_rule_count else None
                ),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
