UPDATE rules SET probability=concat(threshold,'/65536') WHERE threshold IS NOT NULL;
SELECT require(count(*)=44 AND count(DISTINCT address)=11 AND count(DISTINCT regime)=4,'Rule matrix')
 FROM epochs;
SELECT require(count(*)=914 AND count(DISTINCT (bet_txid,bet_vout))=914
 AND countif(rule_status='exact_event_override')=912,'Keyed overrides') FROM overrides;
SELECT require(count(*)=11 AND countif(game_id IS NOT NULL)=2,'Cap observations') FROM maxima;
SELECT require(countif(component='game_rule')=44 AND countif(component='menu_snapshot')=143
 AND countif(component='minimum_change')=11 AND countif(component='maximum_change')=11
 AND countif(component='menu_transition')=3 AND countif(component='observed_cap')=8
 AND countif(component='refund_policy')=2 AND countif(component='excess_return')=8
 AND countif(component='promotion_award')=11 AND countif(component='reimbursement')=1
 AND countif(component='limit_exception')=16 AND countif(time_basis='bounded_key')=2,'Component totals') FROM rules;
SELECT require(count(*)=0,'Incomplete register fields') FROM rules
 WHERE chain IS DISTINCT FROM 'BCH' OR evidence_status IS NULL
 OR valid_from_utc::TIMESTAMP>valid_to_utc::TIMESTAMP OR first_height>last_height
 OR first_height<478559 OR last_height>980113 OR threshold NOT BETWEEN 1 AND 65536
 OR (component='menu_snapshot' AND (minimum_stake_sats IS NULL OR maximum_stake_sats IS NULL))
 OR (component='refund_policy' AND (maximum_stake_sats IS NOT NULL OR minimum_stake_sats IS NOT NULL));
SELECT require(count(*)=0,'Each address must cover the four menus, thirteen snapshots and both limit changes')
 FROM (SELECT betting_address FROM rules WHERE betting_address IS NOT NULL GROUP BY betting_address
 HAVING countif(component='game_rule')<>4 OR countif(component='menu_snapshot')<>13
 OR countif(component='maximum_change')<>1 OR countif(component='minimum_change')<>1);
COPY (FROM rules ORDER BY component,betting_address,first_height,valid_from_utc,rule_id)
 TO 'history/register/bch-rules.csv' (HEADER);
SELECT require(count(*)=(SELECT count(*) FROM rules) AND count(DISTINCT rule_id)=count(*),'CSV round trip')
 FROM read_csv('history/register/bch-rules.csv',all_varchar=true);
