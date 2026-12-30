-- Monetary values stay in integer satoshis. Reject fractional satoshis.
CREATE MACRO sats(x) AS CASE
 WHEN x::DECIMAL(32,16)<>x::DECIMAL(24,8) THEN error('Fraction of one satoshi')
 ELSE (x::DECIMAL(24,8)*100000000)::BIGINT END;
CREATE TABLE notices AS FROM read_csv('announcements/announcements.csv',all_varchar=true)
 WHERE starts_with(game,'BCH');
CREATE VIEW reimbursement AS
 SELECT regexp_extract(evidence_and_limits,'[a-f0-9]{64}') AS txid,url
 FROM notices WHERE subject='Excess return' AND posted_or_observed='2020-06-03';

-- These transfers were verified against chain outputs by announcements/linked_checks.hpp.
CREATE TABLE awards AS WITH rows AS (
 SELECT url,unnest(regexp_extract_all(evidence_and_limits,
 'Game ([0-9]+) \((win|loss)\), separate ([0-9.]+) BCH award at height ([0-9]+), tx ([0-9a-f]{64})',
 ['id','outcome','amount','height','tx'])) AS award
 FROM notices WHERE topic='5551174')
SELECT award.id::BIGINT AS game_id, award.tx AS prize_txid, sats(award.amount) AS prize_sats,
 award.height::BIGINT AS prize_height,url FROM rows;
SELECT checked(count(*)=11 AND count(DISTINCT prize_txid)=11,'Prize extraction') FROM awards;

CREATE TABLE snapshots AS
 SELECT coalesce(strptime(observed_at_wayback,'%Y%m%d%H%M%S'),live_captured_at_utc::TIMESTAMPTZ::TIMESTAMP) AS captured,
 base58_address AS address,roll_threshold,multiplier_decimal::DECIMAL(18,2) AS multiplier,
 minimum_stake_sats,maximum_stake_sats,source_url,source_sha256
 FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/rule_observations.parquet'
 UNION ALL
 SELECT m.live_capture.captured_at_utc::TIMESTAMPTZ::TIMESTAMP,a.key,(a.value->>'betnumber')::BIGINT,
 (a.value->>'multiplier')::DECIMAL(18,2),sats(a.value->>'min'),sats(a.value->>'max'),m.live_capture.original,m.live_capture.capture_sha256
 FROM read_json_auto('../bch-refresh-980113/rules/live-rule-comparison.json') m,
 read_json_objects('../bch-refresh-980113/rules/raw/gamerules/live-5488efc88a78.json') x,
 json_each(x.json,'$.addresses') a;
SELECT checked(count(*)=143 AND count(DISTINCT (captured,address))=143,'BCH rule captures') FROM snapshots;

CREATE VIEW epochs AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/rule_epochs.parquet';
CREATE VIEW overrides AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/event_rule_overrides.parquet';
CREATE VIEW bounded AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/unresolved_event_rules.parquet';
CREATE VIEW transitions AS FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/rule_transition_brackets.parquet';
CREATE VIEW deposits AS FROM '../bch-refresh-980113/ledger/finalize/outpoint-reconciliation.parquet';
CREATE VIEW candidates AS FROM '../bch-refresh-980113/ledger/materialize/bundle/bch-legacy-wager-candidates.parquet';
CREATE VIEW ledger AS FROM '../bch-refresh-980113/ledger/finalize/fairness/bch-fairness-wager-events.parquet';
CREATE VIEW separate AS FROM '../bch-refresh-980113/ledger/finalize/verified-separate-payouts.parquet';
CREATE VIEW actors AS FROM '../bch-refresh-980113/ledger/materialize/bundle/bch-bet-actor-assignments.parquet';
CREATE VIEW direct AS FROM '../bch-refresh-980113/ledger/direct-evidence/direct-spends.parquet';
CREATE VIEW tail AS FROM '../bch-refresh-980113/rules/game-api/game-outpoints.parquet';

-- The final ambiguous cache contains both the historical and tail transactions.
CREATE TABLE requests AS
 SELECT 'transaction' AS evidence,json->>'txid' AS txid,json->>'fetch_status' AS obtained,json->'response' AS response
 FROM read_json_objects('../bch-refresh-980113/ledger/finalize/fairness/raw/ambiguous_api_responses.json')
 UNION ALL
 SELECT 'transition',regexp_extract(json->>'key','[0-9a-f]{64}'),json->>'fetch_status',json->'response'
 FROM read_json_objects('../../SatoshiDiceAnalysis/evidence/satoshidice/bch-rule-reconstruction/raw/targeted_game_api.json')
 UNION ALL
 SELECT 'linked',json->'payload'->>'depositTxHash','ok',json
 FROM read_json_objects('announcements/cache/game-*.json');
CREATE VIEW payloads AS
 SELECT evidence,txid,response->'payload' AS games FROM requests
 WHERE obtained='ok' AND (response->>'status')='200';
CREATE VIEW game_documents AS
 SELECT evidence,unnest(CASE WHEN json_type(games)='ARRAY' THEN games::JSON[] ELSE [games] END) AS g
 FROM payloads UNION ALL SELECT 'gamelog',json
 FROM read_json_objects('../bch-refresh-980113/rules/raw/gamelog/live-55771b11b43c.json');
CREATE TABLE records AS
 SELECT evidence,g->>'depositTxHash' AS bet_txid,(g->>'vout')::INT AS bet_vout,
 (g->>'id')::BIGINT AS game_id,(g->>'bet')::INT AS operator_threshold,(g->>'roll')::INT AS roll,
 (g->>'win')::BOOLEAN AS operator_win,sats(g->>'betAmount') AS played_sats,
 sats(g->>'payout') AS regular_payout_sats,sats(g->>'refunded') AS refund_sats,
 (g->>'overmax')::BOOLEAN AS overmax,nullif(g->>'error','') AS operator_error,
 g->>'payoutTxHash' AS payout_txid_claim,(g->>'timestampUnix')::BIGINT AS timestamp_ms
 FROM game_documents
 UNION ALL
 SELECT 'archive',deposit_txid,deposit_vout,game_id,roll_threshold,roll,win,bet_sats,payout_sats,
 refund_sats,over_max,nullif(error,''),payout_txid,timestamp_unix_ms FROM '../../SatoshiDiceAnalysis/evidence/satoshidice/official_games.parquet';
CREATE TABLE request_state AS
 SELECT txid AS bet_txid,bool_or(obtained='ok' AND (response->>'status')='200') AS returned,
 bool_or(json_array_length(response->'payload')=0 AND json_type(response->'payload')='ARRAY') AS empty_response
 FROM requests WHERE len(txid)=64 GROUP BY txid;
CREATE TABLE games AS WITH grouped AS (
 SELECT bet_txid,bet_vout,string_agg(DISTINCT evidence,'|' ORDER BY evidence) AS source_set,count(*) AS copies,
 min(game_id) AS game_id,min(operator_threshold) AS operator_threshold,min(roll) AS roll,
 min(operator_win) AS operator_win,min(played_sats) AS played_sats,min(regular_payout_sats) AS regular_payout_sats,
 min(refund_sats) AS refund_sats,min(overmax) AS overmax,min(operator_error) AS operator_error,
 min(payout_txid_claim) AS payout_txid_claim,min(timestamp_ms) AS timestamp_ms,
 count(DISTINCT game_id)>1 OR count(DISTINCT operator_threshold)>1 OR count(DISTINCT roll)>1 OR
 count(DISTINCT operator_win)>1 OR count(DISTINCT played_sats)>1 OR count(DISTINCT regular_payout_sats)>1 OR
 count(DISTINCT refund_sats)>1 OR count(DISTINCT overmax)>1 OR count(DISTINCT operator_error)>1 OR
 count(DISTINCT payout_txid_claim)>1 AS conflict,
 count(DISTINCT timestamp_ms)>1 AS clock_conflict
 FROM records GROUP BY bet_txid,bet_vout)
SELECT *, count(*) OVER (PARTITION BY game_id)>1 AND game_id IS NOT NULL AS duplicate_id FROM grouped;
DROP VIEW game_documents;
DROP VIEW payloads;
DROP TABLE requests;
