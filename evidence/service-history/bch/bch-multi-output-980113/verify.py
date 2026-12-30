"""Read-only cross-checks for the completed BCH census."""
from pathlib import Path
import os
from collect import RAW, ROOT, database, inventory, read_record

os.chdir(ROOT)


def verify(label, sql):
    rows = db.sql(sql).fetchall()
    if rows:
        raise ValueError(f"{label} failed, {len(rows)} exceptions. First exception {rows[0]}")
    print('PASS',label)


if __name__ == '__main__':
    db = database()
    db.execute((ROOT/'inputs.sql').read_text())
    db.execute("""
        CREATE VIEW results AS SELECT * FROM 'output-audit.parquet';
        CREATE VIEW tx AS SELECT * FROM 'transaction-audit.parquet';
        CREATE VIEW counts AS SELECT * FROM read_csv_auto('summary.csv',all_varchar=true);
        CREATE VIEW earlier AS SELECT * FROM '../bch-refresh-980113/ledger/finalize/fairness/bch-fairness-wager-events.parquet';
    """)
    assert set(inventory(db))=={p.stem for p in RAW.glob('*.json')}
    verify('unique keys and intact population', """
        SELECT count(*) FROM results
        HAVING count(*)<>2756803 OR count(DISTINCT (bet_txid, bet_vout))<>2756803
        OR count(DISTINCT bet_txid)<>55120 OR count(DISTINCT base58_address)<>11
        OR sum(stake_sats)<>1869741151540 OR countif(processed IS NULL)>0
    """)
    verify('exact deposit attributes', """
        SELECT bet_txid,bet_vout,block_height,block_timestamp,base58_address,stake_sats,target_outputs
        FROM inputs EXCEPT ALL
        SELECT bet_txid,bet_vout,block_height,block_timestamp,base58_address,stake_sats,target_outputs
        FROM results
    """)
    verify('no transactions already in the single-output ledger', """
        SELECT bet_txid FROM tx SEMI JOIN earlier USING (bet_txid)
    """)
    verify('no game ID counted twice', """
        SELECT game_id FROM results WHERE processed GROUP BY game_id
        HAVING game_id IS NULL OR count(*)>1
    """)
    verify('independent stake, refund, roll, threshold and payout direction checks', """
        SELECT record_id FROM results WHERE processed AND (
            matched_operator AND observation_status='validated' AND NOT record_conflict
            AND operator_bet_sats>0 AND operator_refund_sats>=0
            AND stake_sats=operator_bet_sats+operator_refund_sats
            AND operator_threshold=rule_threshold AND roll BETWEEN 0 AND 65535
            AND operator_win=(roll<operator_threshold) AND operator_payout_sats>=0
            AND operator_win=(operator_payout_sats>0) AND coalesce(operator_error,'')=''
            AND ((classification IN ('partial_loss','partial_win'))=(operator_refund_sats>0))
        ) IS DISTINCT FROM true
    """)
    verify('transaction reconciliation', """
        WITH totals AS (
          SELECT bet_txid,count(*) target_outputs,countif(api_matches>0) api_indices,
            countif(processed) processed_outputs,countif(processed AND operator_win) wins,
            countif(processed AND NOT operator_win) losses,
            sum(stake_sats) deposit_sats,
            sum(IF(processed,operator_bet_sats,0)) executed_sats,
            sum(IF(processed,operator_refund_sats,0)) refunded_sats,
            sum(IF(processed,operator_payout_sats,0)) reported_payout_sats
          FROM results GROUP BY bet_txid
        )
        SELECT * FROM totals EXCEPT ALL
        SELECT bet_txid,target_outputs,api_indices,processed_outputs,wins,losses,deposit_sats,
            executed_sats,refunded_sats,reported_payout_sats FROM tx
    """)
    verify('overall totals agree with each published breakdown', """
        WITH totals AS (
            SELECT dimension, result='total' is_total,
                sum(outputs::BIGINT) n, sum(processed::BIGINT) processed,
                sum(wins::BIGINT) wins, sum(losses::BIGINT) losses,
                sum(deposit_sats::HUGEINT) deposited, sum(executed_sats::HUGEINT) stakes,
                sum(refunded_sats::HUGEINT) refunds, sum(reported_payout_sats::HUGEINT) payouts
            FROM counts GROUP BY ALL
        )
        SELECT * FROM totals WHERE n<>2756803 OR deposited<>1869741151540 OR wins+losses<>processed
            OR (processed,wins,losses,stakes,refunds,payouts) IS DISTINCT FROM (
                SELECT (sum(processed_outputs),sum(wins),sum(losses),sum(executed_sats),
                        sum(refunded_sats),sum(reported_payout_sats)) FROM tx)
    """)
    verify('archived outputs retained with explicit evidence', """
        SELECT deposit_txid,deposit_vout FROM archive ANTI JOIN results
          ON deposit_txid=bet_txid AND deposit_vout=bet_vout AND contains(source,'archive')
    """)
    restored=[f.stem for f in (ROOT/'transport-failures').glob('*.json')]
    unresolved=[h for h in restored if read_record(RAW/(h+'.json'))['fetch_status']!='ok']
    print('Original transport errors',len(restored),'remaining transport failures',len(unresolved))
