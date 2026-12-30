#!/usr/bin/env python3
"""Build a rule-aware BCH wager ledger from the full candidate table.

The legacy materializer deliberately removed returns within five percent of
stake.  That removes ordinary wins at the 1.05x address.  This materializer
starts from the retained candidate ledger, attaches the reconstructed rule at
each event, and resolves outcomes without that refund-band heuristic.

When one settlement pays several bets from the same wallet, the candidate
table repeats the wallet's total return on every bet.  We therefore recover
the winning subset whose standard integer payouts sum to that total.  Only
non-unique subsets are sent to the first-party game API, and every response is
cached.  A batch is excluded unless every event outcome is resolved.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import pathlib
import sys
import time
import urllib.parse
import urllib.request
from typing import Any, Iterable

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq


ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from bch_integration.analysis_exclusions import approved_events, prepare_exclusion_views

DEFAULT_COMBINED = ROOT / "evidence" / "combined-analysis"
DEFAULT_RULES = ROOT / "evidence" / "satoshidice" / "bch-rule-reconstruction"
DEFAULT_OUTPUT = ROOT / "evidence" / "satoshidice" / "bch-fairness-wagers"
EXCLUSION_EVIDENCE = ROOT / "GraphAnalysis/results/cross-analysis-double-check-20260828/execution-rerun/summary.json"
DEFAULT_SEPARATE_PAYOUTS = ROOT / "evidence" / "satoshidice" / "bch-separate-payouts" / "separate-payouts.parquet"

# Archived first-party minimums apply only between dated rule captures; between
# captures with different minimums the smaller one binds under both. The rules
# say below-minimum payments "will be ignored": they are not bets.
MINIMUM_WINDOWS_SQL = """
CREATE TEMP VIEW minimum_windows AS
WITH captures AS (
    SELECT address, strptime(observed_at_wayback, '%Y%m%d%H%M%S') AS observed_at, minimum_stake_sats
    FROM read_parquet({policy}) WHERE minimum_stake_sats IS NOT NULL AND length(observed_at_wayback) = 14
), ordered AS (
    SELECT *, lead(observed_at) OVER w AS next_at, lead(minimum_stake_sats) OVER w AS next_minimum
    FROM captures WINDOW w AS (PARTITION BY address ORDER BY observed_at)
)
SELECT address, observed_at AS valid_from, next_at AS valid_to,
       least(minimum_stake_sats, coalesce(next_minimum, minimum_stake_sats)) AS minimum_stake_sats
FROM ordered
"""
API = "https://www.satoshidice.com/api/game"


def sql_path(path: pathlib.Path) -> str:
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def provenance_path(path: pathlib.Path) -> str:
    resolved = path.resolve()
    return os.fspath(resolved.relative_to(ROOT) if resolved.is_relative_to(ROOT) else resolved)


def atomic_bytes(path: pathlib.Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_bytes(content)
    os.replace(partial, path)


def atomic_parquet(
    connection: duckdb.DuckDBPyConnection,
    query: str,
    path: pathlib.Path,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.unlink(missing_ok=True)
    connection.execute(
        f"COPY ({query}) TO {sql_path(partial)} "
        "(FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    os.replace(partial, path)


def sha256_path(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def unique_subset(
    amounts: Iterable[int],
    target: int,
    *,
    maximum_states: int = 750_000,
) -> tuple[str, int | None]:
    """Return whether exactly one subset sums to target and its bit mask.

    Solution counts are capped at two because only uniqueness matters.  States
    above the target are discarded.  The state cap makes pathological groups
    explicit instead of silently approximating them.
    """

    states: dict[int, tuple[int, int]] = {0: (1, 0)}
    for index, raw_amount in enumerate(amounts):
        amount = int(raw_amount)
        if amount <= 0:
            return "invalid_amount", None
        additions: list[tuple[int, int, int]] = []
        bit = 1 << index
        for subtotal, (count, mask) in states.items():
            new_total = subtotal + amount
            if new_total <= target:
                additions.append((new_total, count, mask | bit))
        for new_total, count, mask in additions:
            previous = states.get(new_total)
            if previous is None:
                states[new_total] = (count, mask)
            else:
                states[new_total] = (
                    min(2, previous[0] + count),
                    previous[1],
                )
        if len(states) > maximum_states:
            return "state_cap", None

    solution = states.get(int(target))
    if solution is None:
        return "no_exact_subset", None
    if solution[0] != 1:
        return "multiple_exact_subsets", None
    return "unique_exact_subset", solution[1]


def payload_games(response: dict[str, Any]) -> list[dict[str, Any]]:
    payload = response.get("payload")
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def fetch_json(url: str, attempts: int = 3) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "SatoshiDiceAnalysis-evidence/1.0"},
    )
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except Exception as error:  # network errors are retained in the cache
            last_error = error
            if attempt + 1 < attempts:
                time.sleep(attempt + 1)
    assert last_error is not None
    raise last_error


def scan_api(
    txids: list[str],
    cache_path: pathlib.Path,
    *,
    workers: int,
) -> list[dict[str, Any]]:
    cached: dict[str, dict[str, Any]] = {}
    if cache_path.is_file():
        cached = {
            str(item["txid"]): item
            for item in json.loads(cache_path.read_text(encoding="utf-8"))
        }
    missing = [txid for txid in sorted(set(txids)) if txid not in cached]

    def capture(txid: str) -> dict[str, Any]:
        url = API + "?" + urllib.parse.urlencode({"txid": txid})
        try:
            return {
                "txid": txid,
                "url": url,
                "fetch_status": "ok",
                "response": fetch_json(url),
            }
        except Exception as error:
            return {
                "txid": txid,
                "url": url,
                "fetch_status": "error",
                "error_type": type(error).__name__,
                "error": str(error),
            }

    if missing:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for completed, item in enumerate(pool.map(capture, missing), start=1):
                cached[str(item["txid"])] = item
                if completed % 100 == 0:
                    atomic_bytes(
                        cache_path,
                        (json.dumps(sorted(cached.values(), key=lambda x: x["txid"])) + "\n").encode(),
                    )
                    print(
                        json.dumps(
                            {"event": "api_progress", "completed": completed, "total": len(missing)}
                        ),
                        flush=True,
                    )
        atomic_bytes(
            cache_path,
            (json.dumps(sorted(cached.values(), key=lambda x: x["txid"])) + "\n").encode(),
        )
    return list(cached.values())


def api_outcomes(captures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: dict[tuple[str, int], dict[str, Any]] = {}
    for capture in captures:
        if capture.get("fetch_status") != "ok":
            continue
        for game in payload_games(capture["response"]):
            txid = game.get("depositTxHash")
            vout = game.get("vout")
            if txid is None or vout is None or game.get("win") is None:
                continue
            payout = game.get("payout")
            rows[(str(txid), int(vout))] = {
                "bet_txid": str(txid),
                "bet_vout": int(vout),
                "official_win": bool(game["win"]),
                "official_payout_sats": (
                    None if payout is None else int(round(float(payout) * 100_000_000))
                ),
                "outcome_source": "live_first_party_game_api",
                "source_url": str(capture["url"]),
            }
    return sorted(rows.values(), key=lambda row: (row["bet_txid"], row["bet_vout"]))


def local_official_outcomes(
    official_games: pathlib.Path,
    api_games: pathlib.Path,
) -> dict[tuple[str, int], dict[str, Any]]:
    rows: dict[tuple[str, int], dict[str, Any]] = {}
    if official_games.is_file():
        for row in pq.read_table(
            official_games,
            columns=["deposit_txid", "deposit_vout", "win", "payout_sats", "source_url"],
        ).to_pylist():
            if row["deposit_txid"] is None or row["deposit_vout"] is None or row["win"] is None:
                continue
            rows[(str(row["deposit_txid"]), int(row["deposit_vout"]))] = {
                "bet_txid": str(row["deposit_txid"]),
                "bet_vout": int(row["deposit_vout"]),
                "official_win": bool(row["win"]),
                "official_payout_sats": row["payout_sats"],
                "outcome_source": "archived_first_party_game",
                "source_url": row["source_url"],
            }
    if api_games.is_file():
        for row in pq.read_table(
            api_games,
            columns=["deposit_txid", "deposit_vout", "win", "payout_amount_bch", "source_url"],
        ).to_pylist():
            if row["deposit_txid"] is None or row["deposit_vout"] is None or row["win"] is None:
                continue
            payout = row["payout_amount_bch"]
            rows[(str(row["deposit_txid"]), int(row["deposit_vout"]))] = {
                "bet_txid": str(row["deposit_txid"]),
                "bet_vout": int(row["deposit_vout"]),
                "official_win": bool(row["win"]),
                "official_payout_sats": (
                    None if payout is None else int(round(float(payout) * 100_000_000))
                ),
                "outcome_source": "cached_first_party_game_api",
                "source_url": row["source_url"],
            }
    return rows


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--candidates",
        type=pathlib.Path,
        default=DEFAULT_COMBINED / "bch-legacy-wager-candidates.parquet",
    )
    parser.add_argument("--rules", type=pathlib.Path, default=DEFAULT_RULES / "rule_epochs.parquet")
    parser.add_argument("--overrides", type=pathlib.Path, default=DEFAULT_RULES / "event_rule_overrides.parquet")
    parser.add_argument("--unresolved-rules", type=pathlib.Path, default=DEFAULT_RULES / "unresolved_event_rules.parquet")
    parser.add_argument(
        "--official-games",
        type=pathlib.Path,
        default=ROOT / "evidence" / "satoshidice" / "official_games.parquet",
    )
    parser.add_argument(
        "--api-games",
        type=pathlib.Path,
        default=DEFAULT_RULES / "game_rule_observations.parquet",
    )
    parser.add_argument("--policy-epochs", type=pathlib.Path, default=DEFAULT_RULES / "policy_epochs.parquet")
    parser.add_argument(
        "--separate-payouts",
        type=pathlib.Path,
        default=DEFAULT_SEPARATE_PAYOUTS,
        help="Wins paid outside the bet-spending settlement (event_id, payout_txid, payout_sats).",
    )
    parser.add_argument("--output-directory", type=pathlib.Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--fetch-api", action="store_true")
    parser.add_argument("--api-workers", type=int, default=2)
    parser.add_argument("--operator-evidence",type=pathlib.Path,help="Validated settled-game observations and physical BCH payout outpoints.")
    parser.add_argument("--snapshot", type=pathlib.Path, help="Frozen BCH tip and six-confirmation endpoint.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8-sig")) if args.snapshot else None
    unsettled = "false"
    late_separate = "false"
    if snapshot is not None:
        cutoff = int(snapshot["data_tip"])
        if cutoff != int(snapshot["source_tip"]) - 5:
            raise ValueError("Expected six confirmations including the inclusion block")
        unsettled = f"settlement_block_height IS NULL OR settlement_block_height > {cutoff} OR block_height > {cutoff}"
        late_separate = f"payout_block IS NULL OR payout_block > {cutoff}"
    required = [args.candidates, args.rules, args.overrides, args.unresolved_rules, args.policy_epochs]
    if args.operator_evidence: required.append(args.operator_evidence)
    missing = [os.fspath(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing inputs: " + ", ".join(missing))
    args.output_directory.mkdir(parents=True, exist_ok=True)

    connection = duckdb.connect()
    connection.execute("SET threads=4")
    connection.execute(
        f"""
        CREATE TEMP VIEW enriched AS
        SELECT
            candidate.*,
            CASE
                WHEN unresolved.event_id IS NOT NULL THEN NULL
                ELSE coalesce(override.win_probability, epoch.win_probability)
            END::DOUBLE AS win_probability,
            coalesce(
                unresolved.minimum_win_probability,
                override.win_probability,
                epoch.win_probability
            )::DOUBLE AS win_probability_low,
            coalesce(
                unresolved.maximum_win_probability,
                override.win_probability,
                epoch.win_probability
            )::DOUBLE AS win_probability_high,
            coalesce(override.multiplier_decimal, epoch.multiplier_decimal)::DOUBLE
                AS multiplier_decimal,
            CASE
                WHEN unresolved.event_id IS NOT NULL THEN 'bounded_rule_interval'
                WHEN override.event_id IS NOT NULL THEN 'exact_event_override'
                WHEN epoch.rule_id IS NOT NULL THEN 'exact_height_epoch'
                ELSE 'rule_missing'
            END AS rule_resolution_status,
            coalesce(override.regime, epoch.regime) AS rule_regime,
            floor(
                candidate.stake_sats
                * cast(
                    coalesce(override.multiplier_decimal, epoch.multiplier_decimal)
                    AS DECIMAL(18, 2)
                )
            )::BIGINT AS standard_win_payout_sats
        FROM read_parquet({sql_path(args.candidates)}) AS candidate
        LEFT JOIN read_parquet({sql_path(args.overrides)}) AS override
          USING (event_id)
        LEFT JOIN read_parquet({sql_path(args.unresolved_rules)}) AS unresolved
          USING (event_id)
        LEFT JOIN read_parquet({sql_path(args.rules)}) AS epoch
          ON epoch.address = candidate.dice_address
         AND candidate.block_height >= epoch.valid_from_height
         AND (
             epoch.valid_to_height IS NULL
             OR candidate.block_height < epoch.valid_to_height
         )
        """
    )

    coverage = connection.execute(
        """
        SELECT
            count(*) AS candidates,
            count(*) FILTER (WHERE win_probability IS NOT NULL) AS exact_rules,
            count(*) FILTER (
                WHERE win_probability IS NULL
                  AND win_probability_low IS NOT NULL
                  AND win_probability_high IS NOT NULL
            ) AS bounded_rules,
            count(*) FILTER (WHERE multiplier_decimal IS NULL) AS missing_multiplier
        FROM enriched
        """
    ).fetchone()
    if coverage[3] != 0 or coverage[0] != coverage[1] + coverage[2]:
        raise AssertionError(f"incomplete candidate rule coverage: {coverage}")

    positive_batches = connection.execute(
        """
        SELECT
            event_id,
            bet_txid,
            bet_vout,
            payout_txid,
            wallet_id,
            payout_sats,
            standard_win_payout_sats
        FROM enriched
        WHERE same_actor_settlement_bets > 1 AND payout_sats > 0
        ORDER BY payout_txid, wallet_id, event_id
        """
    ).to_arrow_table().to_pylist()

    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in positive_batches:
        groups.setdefault((row["payout_txid"], row["wallet_id"]), []).append(row)

    allocations: dict[str, dict[str, Any]] = {}
    ambiguous_groups: list[list[dict[str, Any]]] = []
    solver_groups: dict[str, int] = {}
    for rows in groups.values():
        status, mask = unique_subset(
            [int(row["standard_win_payout_sats"]) for row in rows],
            int(rows[0]["payout_sats"]),
        )
        solver_groups[status] = solver_groups.get(status, 0) + 1
        if status == "unique_exact_subset":
            assert mask is not None
            for index, row in enumerate(rows):
                win = bool(mask & (1 << index))
                allocations[str(row["event_id"])] = {
                    "event_id": str(row["event_id"]),
                    "resolved_win": win,
                    "allocated_payout_sats": (
                        int(row["standard_win_payout_sats"]) if win else 0
                    ),
                    "outcome_resolution_status": status,
                    "outcome_source": "exact_settlement_subset_sum",
                }
        else:
            ambiguous_groups.append(rows)

    official = local_official_outcomes(args.official_games, args.api_games)
    needed_txids = sorted(
        {
            str(row["bet_txid"])
            for rows in ambiguous_groups
            for row in rows
            if (str(row["bet_txid"]), int(row["bet_vout"])) not in official
        }
    )
    cache_path = args.output_directory / "raw" / "ambiguous_api_responses.json"
    captures: list[dict[str, Any]] = []
    if cache_path.is_file() or (args.fetch_api and needed_txids):
        captures = scan_api(
            needed_txids if args.fetch_api else [],
            cache_path,
            workers=args.api_workers,
        )
        for row in api_outcomes(captures):
            official[(row["bet_txid"], row["bet_vout"])] = row

    unresolved_group_ids: set[tuple[str, str]] = set()
    api_resolved_groups = 0
    for rows in ambiguous_groups:
        outcomes = [
            official.get((str(row["bet_txid"]), int(row["bet_vout"])))
            for row in rows
        ]
        if any(outcome is None for outcome in outcomes):
            unresolved_group_ids.add((rows[0]["payout_txid"], rows[0]["wallet_id"]))
            continue
        api_resolved_groups += 1
        for row, outcome in zip(rows, outcomes):
            assert outcome is not None
            allocations[str(row["event_id"])] = {
                "event_id": str(row["event_id"]),
                "resolved_win": bool(outcome["official_win"]),
                "allocated_payout_sats": outcome["official_payout_sats"],
                "outcome_resolution_status": "complete_first_party_batch",
                "outcome_source": outcome["outcome_source"],
            }

    allocation_schema = pa.schema(
        [
            ("event_id", pa.string()),
            ("resolved_win", pa.bool_()),
            ("allocated_payout_sats", pa.int64()),
            ("outcome_resolution_status", pa.string()),
            ("outcome_source", pa.string()),
        ]
    )
    allocation_table = pa.Table.from_pylist(
        sorted(allocations.values(), key=lambda row: row["event_id"]),
        schema=allocation_schema,
    )
    connection.register("batch_allocations", allocation_table)
    connection.execute(MINIMUM_WINDOWS_SQL.format(policy=sql_path(args.policy_epochs)))
    separate_source = (
        f"SELECT event_id, payout_txid, payout_sats, ({late_separate}) AS unconfirmed FROM read_parquet({sql_path(args.separate_payouts)})"
        if args.separate_payouts.is_file()
        else "SELECT NULL::VARCHAR AS event_id, NULL::VARCHAR AS payout_txid, NULL::BIGINT AS payout_sats, false AS unconfirmed WHERE false"
    )
    connection.execute(f"CREATE TEMP VIEW separate_payouts AS {separate_source}")
    connection.execute(
        """
        CREATE TEMP VIEW resolved_base AS
        SELECT
            enriched.*,
            allocation.resolved_win,
            allocation.allocated_payout_sats,
            allocation.event_id AS allocation_event_id,
            allocation.outcome_resolution_status AS allocation_status,
            allocation.outcome_source AS allocation_source,
            separate.payout_txid AS separate_payout_txid,
            separate.payout_sats AS separate_payout_sats,
            coalesce(separate.unconfirmed, false) AS separate_unconfirmed,
            EXISTS (
                SELECT 1 FROM minimum_windows w
                WHERE w.address = enriched.dice_address
                  AND enriched.bet_date >= w.valid_from
                  AND (w.valid_to IS NULL OR enriched.bet_date < w.valid_to)
                  AND enriched.stake_sats < w.minimum_stake_sats
            ) AS below_documented_minimum
        FROM enriched
        LEFT JOIN batch_allocations AS allocation USING (event_id)
        LEFT JOIN separate_payouts AS separate USING (event_id)
        """
    )
    connection.execute(
        f"""
        CREATE TEMP VIEW resolved_outcomes AS
        SELECT
            resolved_base.*,
            CASE
                WHEN legacy_status = 'unspent_at_tip' THEN 'exclude_unspent'
                WHEN ({unsettled}) OR separate_unconfirmed THEN 'exclude_unconfirmed'
                WHEN spender_count IS DISTINCT FROM 1 OR coalesce(settlement_output_count, 0) = 0
                    OR payout_txid IS NULL THEN 'exclude_unresolved_settlement'
                WHEN below_documented_minimum THEN 'exclude_below_documented_minimum'
                WHEN same_actor_settlement_bets > 1 AND payout_sats = 0
                    THEN 'include_batch_zero_return'
                WHEN same_actor_settlement_bets > 1
                     AND allocation_event_id IS NOT NULL
                    THEN 'include_resolved_batch'
                WHEN same_actor_settlement_bets > 1
                    THEN 'exclude_unresolved_batch'
                WHEN payout_sats = 0 THEN 'include_single_loss'
                WHEN payout_sats > stake_sats THEN 'include_single_win'
                ELSE 'exclude_partial_return_or_refund'
            END AS fairness_status,
            CASE
                WHEN same_actor_settlement_bets > 1 AND payout_sats = 0 THEN 0
                WHEN same_actor_settlement_bets > 1 THEN resolved_win::INTEGER
                WHEN payout_sats = 0 THEN 0
                WHEN payout_sats > stake_sats THEN 1
            END AS fairness_win,
            CASE
                WHEN same_actor_settlement_bets > 1 AND payout_sats = 0
                    THEN 'zero_return_for_complete_wallet_batch'
                WHEN same_actor_settlement_bets > 1
                    THEN allocation_status
                WHEN payout_sats = 0 THEN 'single_settlement_zero_return'
                WHEN payout_sats > stake_sats THEN 'single_settlement_positive_profit'
            END AS outcome_resolution_status,
            CASE
                WHEN same_actor_settlement_bets > 1 AND payout_sats = 0
                    THEN 'on_chain_actor_return'
                WHEN same_actor_settlement_bets > 1 THEN allocation_source
                WHEN payout_sats = 0 OR payout_sats > stake_sats
                    THEN 'on_chain_actor_return'
            END AS outcome_source,
            NULL::BIGINT AS settlement_wallet_row
        FROM resolved_base
        """
    )
    # 2017-2019 wins were sometimes paid by a separate house transaction while
    # the bet-spending settlement returned nothing; the found payment overrides
    # that zero-return loss and carries the money actually received.
    connection.execute(
        """
        CREATE TEMP VIEW chain_candidates AS
        SELECT * REPLACE (
            CASE WHEN recovered THEN 1 ELSE fairness_win END AS fairness_win,
            CASE WHEN recovered THEN 'separate_house_payout' ELSE outcome_resolution_status END
                AS outcome_resolution_status,
            CASE WHEN recovered THEN 'on_chain_separate_payout' ELSE outcome_source END AS outcome_source
        )
        FROM (
            SELECT * REPLACE (
                       -- A batch return is credited once, on the first retained bet:
                       -- excluded below-minimum siblings must not take it with them.
                       row_number() OVER (
                           PARTITION BY payout_txid, wallet_id, fairness_status LIKE 'include_%'
                           ORDER BY event_id
                       ) AS settlement_wallet_row),
                   separate_payout_txid IS NOT NULL AND fairness_win = 0
                       AND fairness_status LIKE 'include_%' AS recovered
            FROM resolved_outcomes
        )
        """
    )

    if args.operator_evidence:
        connection.read_parquet(str(args.operator_evidence)).create_view("operator_obs")
        connection.execute((ROOT/"bch_integration/refresh_operator_gate.sql").read_text(encoding="utf-8-sig"))
    else:
        connection.execute("CREATE TEMP VIEW resolved_candidates AS SELECT *,payout_sats AS retained_wallet_return_sats,0::BIGINT AS withheld_wallet_return_sats FROM chain_candidates")

    events_path = args.output_directory / "bch-fairness-wager-events.parquet"
    exclusions_path = args.output_directory / "bch-fairness-wager-exclusions.parquet"
    summary_path = args.output_directory / "bch-fairness-wager-summary.parquet"
    connection.execute(
        """CREATE TEMP VIEW resolved_events AS
        SELECT
            chain_id,
            event_id,
            bet_txid,
            bet_vout,
            bet_date,
            block_height,
            block_pos,
            wallet_id,
            actor_cluster_id,
            dice_address,
            bet_amount,
            stake_sats,
            payout_txid,
            payout_amount,
            payout_sats,
            CASE
                WHEN same_actor_settlement_bets = 1 THEN profit_sats
                WHEN settlement_wallet_row = 1 THEN retained_wallet_return_sats - stake_sats
                ELSE -stake_sats
            END::BIGINT AS profit_sats,
            CASE
                WHEN same_actor_settlement_bets = 1 THEN profit_sats
                WHEN settlement_wallet_row = 1 THEN retained_wallet_return_sats - stake_sats
                ELSE -stake_sats
            END::DOUBLE / 100000000.0 AS profit_amount,
            withheld_wallet_return_sats::BIGINT AS withheld_wallet_return_sats,
            fairness_win AS blockchain_win,
            win_probability,
            win_probability_low,
            win_probability_high,
            multiplier_decimal,
            rule_regime,
            rule_resolution_status,
            outcome_resolution_status,
            outcome_source,
            legacy_status,
            payout_output_count,
            same_actor_settlement_bets,
            CASE WHEN recovered THEN separate_payout_txid END AS separate_payout_txid,
            CASE WHEN recovered THEN separate_payout_sats END::BIGINT AS separate_payout_sats
        FROM resolved_candidates
        WHERE fairness_status LIKE 'include_%'
        ORDER BY block_height, block_pos, bet_txid
        """
    )
    exceptions, retained_return_ids = approved_events(EXCLUSION_EVIDENCE)
    exclusion_adjustments = prepare_exclusion_views(connection, "resolved_events", exceptions)
    connection.execute("""CREATE TEMP VIEW classified AS
        SELECT r.* REPLACE(CASE WHEN x.event_id IS NULL THEN r.fairness_status
            ELSE 'exclude_user_confirmed_exception' END AS fairness_status)
        FROM resolved_candidates r LEFT JOIN approved_exclusion_keys x USING(event_id)""")
    # Settlement columns keep the bet-spending transaction so its bookkeeping
    # still closes; a recovered separate payout is added to the bet's profit.
    atomic_parquet(connection,
        """SELECT * REPLACE (
               (profit_sats + coalesce(separate_payout_sats, 0))::BIGINT AS profit_sats,
               (profit_sats + coalesce(separate_payout_sats, 0))::DOUBLE / 100000000.0 AS profit_amount)
           FROM approved_retained_events ORDER BY block_height,block_pos,bet_txid""", events_path)
    atomic_parquet(
        connection,
        """
        SELECT
            event_id,
            bet_txid,
            bet_vout,
            block_height,
            block_pos,
            bet_date,
            wallet_id,
            dice_address,
            stake_sats,
            payout_sats,
            payout_txid,
            legacy_status,
            same_actor_settlement_bets,
            fairness_status
        FROM classified
        WHERE fairness_status LIKE 'exclude_%'
        ORDER BY block_height, block_pos, bet_txid
        """,
        exclusions_path,
    )
    atomic_parquet(
        connection,
        """
        SELECT
            (SELECT count(*) FROM enriched)::BIGINT AS candidate_events,
            count(*) FILTER (WHERE fairness_status LIKE 'include_%')::BIGINT
                AS fairness_events,
            count(DISTINCT wallet_id) FILTER (
                WHERE fairness_status LIKE 'include_%'
            )::BIGINT AS fairness_wallets,
            count(*) FILTER (
                WHERE fairness_status LIKE 'include_%' AND fairness_win = 1
            )::BIGINT AS wins,
            count(*) FILTER (
                WHERE fairness_status LIKE 'include_%' AND fairness_win = 0
            )::BIGINT AS losses,
            count(*) FILTER (
                WHERE fairness_status = 'include_single_win'
                  AND legacy_status = 'refund_like'
                  AND dice_address = '1Dice9GgmweQWxqdiu683E7bHfpb7MUXGd'
            )::BIGINT AS restored_1_05_single_wins,
            count(*) FILTER (
                WHERE fairness_status = 'include_resolved_batch'
                  AND legacy_status = 'refund_like'
                  AND dice_address = '1Dice9GgmweQWxqdiu683E7bHfpb7MUXGd'
                  AND fairness_win = 1
            )::BIGINT AS restored_1_05_batch_wins,
            count(*) FILTER (
                WHERE fairness_status = 'include_resolved_batch'
                  AND legacy_status = 'refund_like'
                  AND dice_address = '1Dice9GgmweQWxqdiu683E7bHfpb7MUXGd'
                  AND fairness_win = 0
            )::BIGINT AS corrected_1_05_batch_losses,
            count(*) FILTER (
                WHERE fairness_status = 'exclude_partial_return_or_refund'
            )::BIGINT AS partial_return_or_refund_exclusions,
            count(*) FILTER (
                WHERE fairness_status = 'exclude_unresolved_batch'
            )::BIGINT AS unresolved_batch_exclusions,
            count(*) FILTER (WHERE fairness_status = 'exclude_unspent')::BIGINT
                AS unspent_exclusions,
            count(*) FILTER (WHERE fairness_status LIKE 'exclude_operator_%')::BIGINT AS operator_evidence_exclusions,
            count(*) FILTER (WHERE fairness_status = 'exclude_unconfirmed')::BIGINT AS unconfirmed_exclusions,
            count(*) FILTER (WHERE fairness_status = 'exclude_unresolved_settlement')::BIGINT AS unresolved_settlement_exclusions,
            count(*) FILTER (WHERE fairness_status = 'exclude_user_confirmed_exception')::BIGINT
                AS confirmed_exception_exclusions,
            count(*) FILTER (WHERE fairness_status = 'exclude_below_documented_minimum')::BIGINT
                AS below_documented_minimum_exclusions,
            count(*) FILTER (WHERE fairness_status LIKE 'include_%' AND recovered)::BIGINT
                AS separate_payout_wins,
            count(*) FILTER (
                WHERE fairness_status LIKE 'include_%'
                  AND win_probability IS NULL
                  AND win_probability_low IS NOT NULL
                  AND win_probability_high IS NOT NULL
            )::BIGINT AS bounded_rule_events
        FROM classified
        """,
        summary_path,
    )

    result = connection.execute(f"SELECT * FROM read_parquet({sql_path(summary_path)})")
    summary = dict(zip([item[0] for item in result.description], result.fetchone()))
    if summary["fairness_events"] != summary["wins"] + summary["losses"]:
        raise AssertionError("included outcome total mismatch")
    if summary["candidate_events"] != (
        summary["fairness_events"]
        + summary["partial_return_or_refund_exclusions"]
        + summary["unresolved_batch_exclusions"]
        + summary["unspent_exclusions"]
        + summary["unconfirmed_exclusions"]
        + summary["operator_evidence_exclusions"]
        + summary["unresolved_settlement_exclusions"]
        + summary["confirmed_exception_exclusions"]
        + summary["below_documented_minimum_exclusions"]
    ):
        raise AssertionError("candidate disposition total mismatch")

    manifest = {
        "snapshot": snapshot,
        "inputs": {
            provenance_path(path): sha256_path(path)
            for path in required + [args.official_games, args.api_games, args.separate_payouts, EXCLUSION_EVIDENCE, cache_path]
            if path.is_file()
        },
        "rule_coverage": {
            "candidate_events": coverage[0],
            "exact_rules": coverage[1],
            "bounded_rules": coverage[2],
            "missing_multiplier": coverage[3],
        },
        "batch_subset_solver_groups": solver_groups,
        "ambiguous_groups": len(ambiguous_groups),
        "api_resolved_groups": api_resolved_groups,
        "api_txids_needed": len(needed_txids),
        "api_capture_count": len(captures),
        "summary": summary,
        "approved_exclusions": {
            "evidence_sha256": sha256_path(EXCLUSION_EVIDENCE),
            "scope": "Eleven whole betting events; known linked returns removed once from betting bookkeeping; raw transfers unchanged",
            "event_ids": [row["event_id"] for row in exceptions],
            "retained_unexplained_return_event_ids": retained_return_ids,
            "adjustments": exclusion_adjustments,
        },
        "outputs": {
            path.name: sha256_path(path)
            for path in [events_path, exclusions_path, summary_path]
        },
    }
    atomic_bytes(
        args.output_directory / "manifest.json",
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(),
    )
    connection.close()
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
