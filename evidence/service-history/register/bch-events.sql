INSERT INTO rules BY NAME
 SELECT 'refund_policy' AS component,concat('bch-refund-',left(posted_or_observed,10)) AS rule_id,
 'documented' AS evidence_status,CASE WHEN source_type='Operator' THEN 'operator_notice' ELSE 'snapshot' END AS time_basis,
 posted_or_observed AS valid_from_utc,posted_or_observed AS valid_to_utc,
 CASE WHEN subject='Stake limits' THEN 'excess_returned_only_on_win'
 ELSE 'excess_returned_on_win_or_loss' END AS refund_policy,url AS source,reported_or_observed AS note
 FROM notices WHERE subject IN ('Stake limits','Excess return');

INSERT INTO rules BY NAME
 SELECT address AS betting_address,'excess_return' AS component,concat('bch-excess-',game_id) AS rule_id,
 'observed' AS evidence_status,'game_time' AS time_basis,game_time AS valid_from_utc,game_time AS valid_to_utc,
 block_height AS first_height,block_height AS last_height,'../bch/bch-exceptions.csv' AS source,
 concat('Game ',game_id,CASE WHEN operator_win THEN ' won' ELSE ' lost' END,
 '. Ordinary payout ',regular_payout_sats,', reported refund ',refund_sats,
 ', unreturned excess at play ',unreturned_excess_sats,' satoshis. ',
 CASE WHEN claim_matches_return THEN 'The attributable transfer agrees.'
 ELSE 'No individually attributable transfer.' END) AS note
 FROM capped;
INSERT INTO rules BY NAME
 SELECT c.address AS betting_address, 'reimbursement' AS component,concat('bch-reimbursement-',r.game_id) AS rule_id,
 'observed' AS evidence_status,'payment_block' AS time_basis,
 reimbursement_utc AS valid_from_utc,reimbursement_utc AS valid_to_utc,
 reimbursement_height AS first_height,reimbursement_height AS last_height,'../chain/reimbursements.csv' AS source,
 concat('Game ',r.game_id,'. The first input address received ',r.reimbursement_sats,' satoshis in ',
 r.reimbursement_txid,':',r.reimbursement_vout,'. Unaccounted excess ',r.unaccounted_excess_sats,' satoshis.') AS note
 FROM 'history/chain/reimbursements.csv' r JOIN capped c USING(game_id,bet_txid,bet_vout,reimbursement_txid)
 WHERE r.sender=r.recipient AND c.unreturned_excess_sats-r.reimbursement_sats=r.unaccounted_excess_sats;
INSERT INTO rules BY NAME
 SELECT address AS betting_address,'promotion_award' AS component,concat('bch-prize-',game_id) AS rule_id,
 'observed' AS evidence_status,'award_block' AS time_basis,
 prize_height AS first_height,prize_height AS last_height,'../bch/bch-exceptions.csv' AS source,
 concat('Game ',game_id,' at ',game_time,CASE WHEN operator_win THEN ' won' ELSE ' lost' END,
 '. Separate award of ',prize_sats,' satoshis in ',prize_txid,'.') AS note
 FROM cases WHERE prize_txid IS NOT NULL;

INSERT INTO rules BY NAME
 SELECT 'roll_protocol' AS component,concat('bch-roll-',left(posted_or_observed,10)) AS rule_id,
 'documented' AS evidence_status,CASE WHEN source_type='Operator' THEN 'operator_notice' ELSE 'snapshot' END AS time_basis,
 posted_or_observed AS valid_from_utc,posted_or_observed AS valid_to_utc,
 reported_or_observed AS roll_protocol,url AS source,subject AS note
 FROM notices WHERE subject IN ('Roll computation','Seed disclosure','Secret selection');

-- A report about a display issue or a promotion is separate from the rule matrix.
INSERT INTO rules BY NAME
 SELECT CASE WHEN game='BCH promotion' THEN 'promotion_notice'
 WHEN subject='Interface reversal' THEN 'interface_notice' ELSE 'service_notice' END AS component,
 concat('bch-notice-',message_id) AS rule_id,'documented' AS evidence_status,'operator_notice' AS time_basis,
 posted_or_observed AS valid_from_utc,posted_or_observed AS valid_to_utc,
 url AS source,concat(subject,'. ',reported_or_observed,' ',evidence_and_limits,
 CASE WHEN last_edit IS NOT NULL THEN concat(' Last edit as shown on the forum ',last_edit,'.') ELSE '' END) AS note
 FROM notices WHERE source_type='Operator' AND subject IN
 ('Return to on-chain betting','Nine million bets','October campaign','Interface reversal','Example payout');
INSERT INTO rules BY NAME
 SELECT 'historical_observation' AS component,
 concat('bch-evidence-',strftime(posted_or_observed::TIMESTAMP,'%Y%m%d%H%M%S')) AS rule_id,
 'observed' AS evidence_status,CASE WHEN subject='First menu change' THEN 'observation_date'
 WHEN source_type='Payment evidence' THEN 'payment_block' ELSE 'game_time' END AS time_basis,
 posted_or_observed AS valid_from_utc,posted_or_observed AS valid_to_utc,'../bch/bch-notices.csv' AS source,
 concat(subject,'. ',applicability,'. ',CASE WHEN subject='First menu change' THEN ''
 ELSE concat(reported_or_observed,' ') END,evidence_and_limits) AS note
 FROM notices WHERE subject IN ('First recorded wager','First menu change','Game 138258','1000x game');
