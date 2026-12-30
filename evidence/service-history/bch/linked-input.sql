SET temp_directory='history/bch/linked-tmp';
SELECT checked(version()='v1.5.5','DuckDB version');

-- The collector owns these three files. Never read partially collected JSON here.
CREATE VIEW observed AS FROM '../bch-multi-output-980113/output-audit.parquet';
CREATE VIEW audited_tx AS FROM '../bch-multi-output-980113/transaction-audit.parquet';
CREATE VIEW totals AS FROM '../bch-multi-output-980113/summary.csv'
 WHERE dimension='overall' AND category='all' AND result='total';
CREATE VIEW previous AS FROM 'history/bch/bch-outpoints.parquet';
CREATE VIEW late_returns AS FROM 'history/chain/reimbursements.csv';
CREATE VIEW prize_claims AS SELECT DISTINCT game_id,prize_txid FROM 'history/chain/public-transfers.csv';

-- Compact identifiers are local to this run. All external joins use both parts of the outpoint.
CREATE TEMP TABLE batches AS
 SELECT row_number() OVER (ORDER BY bet_txid)::INTEGER AS batch_id,* FROM audited_tx;
CREATE TEMP TABLE menus AS
 SELECT row_number() OVER (ORDER BY regime,address)::INTEGER AS menu_id,*
 FROM (SELECT DISTINCT regime,address,rule_threshold,multiplier,rule_status FROM previous WHERE target_outputs>1);
CREATE TEMP TABLE deposits AS
 SELECT t.batch_id,b.bet_vout,b.sent_sats,m.menu_id
 FROM previous b JOIN batches t ON b.bet_txid=t.bet_txid AND b.block_height=t.block_height
    AND b.block_time=t.block_timestamp AND b.target_outputs=t.target_outputs
 JOIN menus m USING(address,regime,rule_threshold,multiplier,rule_status)
 WHERE b.target_outputs>1 AND b.disposition='multiple_target_outputs';

CREATE TEMP TABLE cached AS
 SELECT bet_txid,bet_vout,game_id,operator_threshold,roll,operator_win,reported_bet_sats,regular_payout_sats,
        refund_sats,overmax,payout_txid_claim,source_set,game_status
 FROM previous WHERE target_outputs>1 AND game_status<>'no_cached_game';
CREATE TEMP TABLE prior_ids AS SELECT bet_txid,bet_vout,game_id FROM previous WHERE game_id IS NOT NULL;
CREATE TEMP TABLE cross_reuse AS
 SELECT DISTINCT a.game_id FROM observed a JOIN prior_ids h USING(game_id)
 WHERE a.bet_txid<>h.bet_txid OR a.bet_vout<>h.bet_vout;

CREATE VIEW indexed AS
 SELECT a.*,t.batch_id,t.coverage
 FROM observed a JOIN batches t
 ON a.bet_txid=t.bet_txid AND a.block_height=t.block_height AND a.block_timestamp=t.block_timestamp
 AND a.target_outputs=t.target_outputs AND a.api_status=t.api_status AND a.api_games=t.api_games
 AND a.api_unexpected=t.api_unexpected AND a.capture_sha256=t.capture_sha256
 AND a.api_captured_utc IS NOT DISTINCT FROM t.captured_utc;
