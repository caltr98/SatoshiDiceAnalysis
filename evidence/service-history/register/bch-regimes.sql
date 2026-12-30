CREATE MACRO require(ok,msg) AS CASE WHEN ok THEN true ELSE error(msg) END;
CREATE TABLE rules (
 chain VARCHAR DEFAULT 'BCH', betting_address VARCHAR, component VARCHAR NOT NULL,
 rule_id VARCHAR PRIMARY KEY, evidence_status VARCHAR CHECK(evidence_status IN ('documented','observed','inferred','unresolved')),
 time_basis VARCHAR NOT NULL, valid_from_utc VARCHAR, valid_to_utc VARCHAR,
 first_height BIGINT, last_height BIGINT, threshold INTEGER, probability VARCHAR,
 advertised_multiplier DECIMAL(18,2), effective_multiplier DECIMAL(18,2),
 minimum_stake_sats BIGINT, maximum_stake_sats BIGINT, loss_return_rate VARCHAR,
 minimum_return_sats BIGINT, payout_deduction_sats BIGINT, refund_policy VARCHAR,
 roll_protocol VARCHAR, source VARCHAR NOT NULL, note VARCHAR NOT NULL
);
CREATE TABLE epochs AS FROM 'history/bch/bch-epochs.csv';
CREATE TABLE notices AS FROM read_csv('history/bch/bch-notices.csv',all_varchar=true);
CREATE TABLE overrides AS FROM 'history/bch/bch-overrides.csv';
CREATE TABLE cases AS FROM 'history/bch/bch-exceptions.csv';
CREATE TABLE menus AS FROM read_csv('history/bch/bch-menu.csv',types={'captured':'TIMESTAMP'});

-- Height assignments are the inherited analysis intervals, clipped to H1.
CREATE VIEW ranges AS
 SELECT *,greatest(478559,valid_from_height) AS first_height,
 least(980113,coalesce(valid_to_height-1,980113)) AS last_height FROM epochs;
INSERT INTO rules BY NAME
 SELECT address AS betting_address, 'game_rule' AS component, rule_id,
 'inferred' AS evidence_status,'block_range' AS time_basis, first_height,last_height,
 roll_threshold AS threshold,multiplier_decimal AS effective_multiplier,
 'roll < threshold' AS roll_protocol,'../bch/bch-epochs.csv' AS source,
 concat(regime,'. Source class ',evidence_status,'. Use event overrides and bounded keys first.') AS note
 FROM ranges;

INSERT INTO rules BY NAME
 SELECT 'menu_transition' AS component,concat('bch-change-',to_regime) AS rule_id,
 'observed' AS evidence_status,'transition_bracket' AS time_basis,
 epoch_ms(last_old_timestamp_unix_ms) AS valid_from_utc,epoch_ms(first_new_timestamp_unix_ms) AS valid_to_utc,
 last_old_block_height AS first_height,first_new_block_height AS last_height,
 '../bch/bch-transitions.csv' AS source,
 concat(from_regime,' to ',to_regime,'. ',CASE WHEN last_old_game_id IS NULL THEN ''
 ELSE concat('Games ',last_old_game_id,' and ',first_new_game_id,'. ') END,
 replace(note,'; ','. ')) AS note
 FROM 'history/bch/bch-transitions.csv';

INSERT INTO rules BY NAME
 SELECT 'event_override' AS component,'bch-event-overrides' AS rule_id,'observed' AS evidence_status,
 'keyed_overrides' AS time_basis,min(block_height) AS first_height,max(block_height) AS last_height,
 '../bch/bch-overrides.csv' AS source,
 concat(count(*),' exact_event_override keys. Match bet_txid and bet_vout. ',
 countif(address_rule_match=false),' differ from the address rule.') AS note
 FROM overrides WHERE rule_status='exact_event_override';
INSERT INTO rules BY NAME
 SELECT address AS betting_address,'event_override' AS component,concat('bch-bounded-',bet_txid,'-',bet_vout) AS rule_id,
 'unresolved' AS evidence_status,'bounded_key' AS time_basis,block_time AS valid_from_utc,block_time AS valid_to_utc,
 block_height AS first_height,block_height AS last_height,'../bch/bch-overrides.csv' AS source,
 concat(bet_txid,':',bet_vout,'. Candidates ',candidate_regimes,' with thresholds ',candidate_thresholds,'.') AS note
 FROM overrides WHERE rule_status='bounded_rule_interval';

-- The available operator records support a count of zero regular returns on losses.
-- Leave unsupported address and regime combinations empty.
CREATE TABLE arithmetic AS
 SELECT address,regime,sum(compared) FILTER(NOT comparison_win) AS losses,
 sum(floor_matches) FILTER(NOT comparison_win) AS zero_losses,
 sum(compared) FILTER(comparison_win) AS wins,sum(floor_matches) FILTER(comparison_win) AS exact_wins
 FROM 'history/bch/bch-payouts.csv' WHERE comparison_source='operator' GROUP BY ALL;
INSERT INTO rules BY NAME
 SELECT e.address AS betting_address,'payout_evidence' AS component,concat(e.rule_id,'-payments') AS rule_id,
 'observed' AS evidence_status,'games_in_regime' AS time_basis,
 CASE WHEN losses=zero_losses THEN '0' END AS loss_return_rate,
 CASE WHEN losses=zero_losses THEN 0 END AS minimum_return_sats,
 CASE WHEN exact_wins>0 THEN 0 END AS payout_deduction_sats,
 '../bch/bch-payouts.csv' AS source,
 concat(e.regime,'. Zero ordinary returns on ',coalesce(zero_losses,0),' of ',coalesce(losses,0),
 ' cached losses. The floored multiplier without a deduction matches ',coalesce(exact_wins,0),
 ' of ',coalesce(wins,0),' cached wins.') AS note
 FROM epochs e JOIN arithmetic USING(address,regime);
