"""Compare the extension with dated operator rules, official games and single-wager returns."""
import argparse
import json
from pathlib import Path

import duckdb

from capture_satoshidice_evidence import atomic_write
from reconstruct_bch_rule_history import payload_games, sha256_path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def group_game(rows, game):
    key = game["depositTxHash"], int(game["vout"])
    row = key + (int(game["bet"]), int(game["roll"]), bool(game["win"]))
    if key in rows and row != rows[key]:
        raise ValueError(f"Conflicting first-party game records for {key}")
    rows[key] = row


def official_games(cache, feed):
    rows = {}
    for capture in read(cache):
        for game in payload_games(capture.get("response") or {}):
            group_game(rows, game)
    for game in read(feed):
        group_game(rows, game)
    return list(rows.values())


def bind_games(db, cache, feed):
    db.execute("CREATE TABLE official(bet_txid VARCHAR, bet_vout INTEGER, threshold INTEGER, roll INTEGER, won BOOLEAN)")
    rows = official_games(cache, feed)
    if rows:
        db.executemany("INSERT INTO official VALUES (?,?,?,?,?)", rows)


def bind_rules(db, snapshot):
    db.execute("CREATE TABLE rules(address VARCHAR PRIMARY KEY,threshold INTEGER,multiplier DECIMAL(12,6),min_stake BIGINT,max_stake BIGINT)")
    rows = [(r["base58_address"],r["roll_threshold"],r["multiplier_decimal"],r["minimum_stake_sats"],r["maximum_stake_sats"]) for r in snapshot["rows"]]
    db.executemany("INSERT INTO rules VALUES (?,?,?,?,?)", rows)


def bind_extension(db, name, path, july, cutoff):
    db.read_parquet(str(path)).filter(f"block_height > {int(july)} AND block_height <= {int(cutoff)}").create_view(name)


GAME_AUDIT = """
SELECT c.dice_address, count(*) AS official_outpoints,
       count(*) FILTER (WHERE r.address IS NULL OR g.threshold <> r.threshold) AS threshold_disagreements,
       count(*) FILTER (WHERE (g.roll < g.threshold) <> g.won) AS roll_disagreements
FROM official g JOIN candidates c USING (bet_txid, bet_vout)
LEFT JOIN rules r ON r.address = c.dice_address GROUP BY c.dice_address ORDER BY c.dice_address
"""

RETURN_AUDIT = """
WITH comparable AS (
    SELECT l.*, r.multiplier * l.stake_sats AS target_sats FROM ledger l
    JOIN rules r ON r.address = l.dice_address
    WHERE l.blockchain_win = 1 AND l.stake_sats BETWEEN r.min_stake AND r.max_stake
      AND l.same_actor_settlement_bets = 1 AND l.payout_output_count = 1
      AND l.separate_payout_txid IS NULL AND l.outcome_source = 'on_chain_actor_return'
)
SELECT dice_address, count(*) AS single_return_wins,
       count(*) FILTER (WHERE target_sats <> trunc(target_sats)) AS fractional_targets,
       count(*) FILTER (WHERE target_sats = trunc(target_sats) AND payout_sats = target_sats) AS exact_returns,
       count(*) FILTER (WHERE target_sats = trunc(target_sats) AND payout_sats <> target_sats) AS other_returns
FROM comparable GROUP BY dice_address ORDER BY dice_address
"""


def records(db, query):
    cur = db.execute(query)
    names = [c[0] for c in cur.description]
    return [dict(zip(names,row)) for row in cur.fetchall()]


def compare(db, paths, july, cutoff):
    bind_extension(db, "candidates", paths["candidates"], july, cutoff)
    bind_extension(db, "ledger", paths["ledger"], july, cutoff)
    bind_games(db, paths["cache"], paths["feed"])
    bind_rules(db, read(paths["rule_comparison"]))
    return dict(official_games=records(db,GAME_AUDIT),winning_outputs=records(db,RETURN_AUDIT))


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidates","ledger","cache","feed","rule-comparison","snapshot","july-manifest","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    return parser.parse_args()


if __name__ == "__main__":
    args = arguments()
    paths = {k:v for k,v in vars(args).items() if k != "output"}
    july = read(args.july_manifest)["fork_boundary"]["last_bitcoin_cash_height"]
    cutoff = read(args.snapshot)["data_tip"]
    with duckdb.connect() as db:
        result = compare(db, paths, july, cutoff)
    result.update(first_height=july+1, last_height=cutoff, input_sha256={k:sha256_path(v) for k,v in paths.items()})
    atomic_write(args.output, (json.dumps(result,indent=2)+"\n").encode())
