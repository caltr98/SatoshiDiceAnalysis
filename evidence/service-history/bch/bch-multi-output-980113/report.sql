-- Count games and responses independently. A missing reply need not mean a missing game.
CREATE VIEW observed AS SELECT * FROM 'observations.parquet';
CREATE TEMP TABLE reused_ids AS
SELECT game_id FROM observed WHERE game_id IS NOT NULL GROUP BY game_id HAVING count(*)>1;

CREATE VIEW classified AS
SELECT o.*,year(block_timestamp) deposit_year,r.game_id IS NOT NULL AS reused_game_id,
    CASE
        WHEN record_conflict OR r.game_id IS NOT NULL THEN 'conflict'
        WHEN NOT matched_operator THEN issues
        WHEN observation_status='ignored_below_minimum' THEN 'rejected_below_minimum'
        WHEN observation_status<>'validated' THEN 'review'
        WHEN operator_bet_sats<=0 THEN 'review'
        WHEN operator_refund_sats>0 AND operator_win THEN 'partial_win'
        WHEN operator_refund_sats>0 THEN 'partial_loss'
        WHEN operator_win THEN 'win'
        ELSE 'loss'
    END AS classification
FROM observed o LEFT JOIN reused_ids r USING(game_id);

COPY (SELECT *,classification IN ('win','loss','partial_win','partial_loss') AS processed
      FROM classified ORDER BY bet_txid,bet_vout)
TO 'output-audit.parquet' (FORMAT PARQUET);

CREATE VIEW outputs AS SELECT * FROM 'output-audit.parquet';
COPY (
    SELECT bet_txid, min(block_height) block_height,min(block_timestamp) block_timestamp,
        min(deposit_year) deposit_year, count(*) target_outputs, max(api_status) api_status,
        max(api_games) api_games, max(api_unexpected) api_unexpected,
        countif(api_matches>0) api_indices,countif(api_matches>1) duplicate_indices,
        countif(api_matches=0) missing_indices,countif(matched_operator) matched_outputs,
        countif(processed) processed_outputs,countif(processed AND operator_win) wins,
        countif(processed AND NOT operator_win) losses,
        countif(classification='conflict') conflicts,
        countif(classification='rejected_below_minimum') rejected,
        sum(stake_sats) deposit_sats,
        coalesce(sum(operator_bet_sats) FILTER(processed),0) executed_sats,
        coalesce(sum(operator_refund_sats) FILTER(processed),0) refunded_sats,
        coalesce(sum(operator_payout_sats) FILTER(processed),0) reported_payout_sats,
        CASE WHEN max(api_status)<>'returned' THEN max(api_status)
             WHEN max(api_unexpected)<>0 OR duplicate_indices>0 THEN 'unexpected_or_duplicate'
             WHEN missing_indices>0 THEN 'partial' ELSE 'complete' END AS coverage,
        countif(processed)=count(*) all_processed,
        max(capture_sha256) capture_sha256, max(api_captured_utc) captured_utc
    FROM outputs GROUP BY bet_txid ORDER BY bet_txid
) TO 'transaction-audit.parquet' (FORMAT PARQUET);

CREATE VIEW transactions AS SELECT * FROM 'transaction-audit.parquet';
CREATE VIEW summary AS
SELECT CASE WHEN grouping(deposit_year)=0 THEN 'year'
            WHEN grouping(base58_address)=0 THEN 'address'
            WHEN grouping(target_outputs)=0 THEN 'outputs_per_tx'
            WHEN grouping(api_status)=0 THEN 'api_status'
            ELSE 'overall' END AS dimension,
       coalesce(deposit_year::VARCHAR,base58_address,target_outputs::VARCHAR,api_status,'all') AS category,
       coalesce(classification,'total') AS result,
       count(*) AS outputs,count(distinct bet_txid) AS transactions,
       countif(api_matches>0) api_matches,countif(matched_operator) operator_records,
       countif(processed) processed,countif(processed AND operator_win) wins,
       countif(processed AND NOT operator_win) losses,countif(classification='conflict') conflicts,
       sum(stake_sats) deposit_sats,
       coalesce(sum(operator_bet_sats) FILTER(processed),0) executed_sats,
       coalesce(sum(operator_refund_sats) FILTER(processed),0) refunded_sats,
       coalesce(sum(operator_payout_sats) FILTER(processed),0) reported_payout_sats
FROM outputs
GROUP BY GROUPING SETS ((),(classification),(deposit_year),(deposit_year,classification),
    (base58_address),(base58_address,classification),(target_outputs),(target_outputs,classification),
    (api_status),(api_status,classification));

COPY (SELECT * FROM summary ORDER BY dimension,try_cast(category AS BIGINT),category,result)
TO 'summary.csv' (HEADER);

SELECT CASE WHEN count(*)=2756803 AND count(DISTINCT record_id)=2756803
    AND count(DISTINCT bet_txid)=55120 AND count(DISTINCT base58_address)=11
    AND sum(stake_sats)=1869741151540 AND countif(processed AND
       (NOT win_matches_roll OR operator_bet_sats+operator_refund_sats<>stake_sats
        OR record_conflict OR reused_game_id OR game_id IS NULL))=0
    THEN true ELSE error('Output census failed integrity checks') END FROM outputs;

SELECT CASE WHEN count(*)=55120 AND sum(target_outputs)=2756803
    AND sum(processed_outputs)=sum(wins+losses) AND sum(api_indices+missing_indices)=2756803
    AND sum(deposit_sats)=1869741151540 AND countif(api_indices>target_outputs)=0
    THEN true ELSE error('Transaction totals do not reconcile') END FROM transactions;

SELECT CASE WHEN count(*)=0 THEN true ELSE error('Candidate changed') END FROM deposits
ANTI JOIN outputs ON deposits.bet_txid=outputs.bet_txid AND deposits.bet_vout=outputs.bet_vout
AND deposits.stake_sats=outputs.stake_sats AND deposits.block_height=outputs.block_height
AND deposits.target_canonical_base58=outputs.base58_address AND deposits.target_outputs=outputs.target_outputs;
