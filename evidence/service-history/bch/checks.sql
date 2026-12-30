SELECT checked(count(*)=4504944 AND count(DISTINCT (bet_txid,bet_vout))=4504944
 AND countif(disposition='accepted')=1743861 AND countif(target_outputs>1)=2756803
 AND countif(target_outputs=1)=1748141 AND countif(ledger_win)=636143 AND countif(NOT ledger_win)=1107718
 AND count(DISTINCT address)=11 AND min(block_height)>=478559 AND max(block_height)<=980113
 AND count(block_time)=count(*) AND count(multiplier)=count(*) AND count(sent_sats)=count(*),'Population') FROM data;
SELECT checked(count(*)=0,'Outpoint mismatch') FROM deposits d ANTI JOIN data f
 ON d.bet_txid=f.bet_txid AND d.bet_vout=f.bet_vout AND d.block_height=f.block_height
 AND d.target_canonical_base58=f.address AND d.stake_sats=f.sent_sats AND d.disposition=f.disposition;
SELECT checked(countif(rule_status='bounded_rule_interval')=2 AND countif(rule_status='exact_event_override')=912
 AND countif(address_rule_match=false)=141 AND countif(rule_threshold IS NULL)=2
 AND countif(override_id IS NOT NULL AND override_id IS DISTINCT FROM game_id)=0
 AND countif(disposition='accepted' AND (ledger_rule IS DISTINCT FROM rule_status
 OR ledger_multiplier IS DISTINCT FROM multiplier))=0,'Resolved, remapped and bounded rules') FROM data;
SELECT checked(count(*)=44 AND count(DISTINCT regime)=4 AND count(DISTINCT (regime,address))=44
 AND bool_and(roll_domain=65536 AND comparison_operator='<'),'Rule matrix') FROM epochs;
SELECT checked(count(*)=3,'Transition count') FROM transitions;
SELECT checked(count(*)=85 AND countif(disposition='accepted')=82
 AND countif(disposition<>'accepted')=3 AND countif(rule_status='exact_event_override')=85
 AND countif(address_rule_match=false)=39 AND countif(override_id=game_id)=85,'Mixed block')
 FROM data WHERE block_height IN
 (SELECT last_old_block_height FROM transitions WHERE first_new_block_height=last_old_block_height);
SELECT checked(count(*)=17651 AND countif(a.observation_status='validated')=17641
 AND countif(a.observation_status='validated' AND (d.game_id IS DISTINCT FROM a.game_id
 OR d.regular_payout_sats IS DISTINCT FROM a.operator_payout_sats
 OR d.reported_bet_sats IS DISTINCT FROM a.operator_bet_sats
 OR d.refund_sats IS DISTINCT FROM a.operator_refund_sats OR d.operator_win IS DISTINCT FROM a.operator_win
 OR d.roll IS DISTINCT FROM a.roll))=0,'Tail API evidence') FROM tail a JOIN data d USING(bet_txid,bet_vout);
SELECT checked(countif(game_id=946144 AND sent_sats=3448799768 AND played_sats=750000000 AND refund_sats=0
 AND attributable_sats=0 AND unreturned_excess_sats=2698799768 AND reimbursement_txid IS NOT NULL)=1
 AND countif(game_id=982652 AND sent_sats=2000000000 AND played_sats=750000000 AND refund_sats=1250000000
 AND regular_payout_sats=1125000000 AND attributable_sats=2375000000 AND claim_matches_return)=1,
 'May 2020 capped games') FROM data;
SELECT checked(count(prize_txid)=11 AND countif(prize_sats IS NOT NULL AND NOT operator_win)=4
 AND sum(prize_sats)=22000000 AND countif(prize_txid=settlement_txid)=0 AND count(separate_sats)=1708
 AND countif(batch_size>1 AND direct_sats IS NOT NULL)=0,'Separate transfers') FROM data;
SELECT checked(countif(played_sats IS NOT NULL AND (operator_error IS NOT NULL OR played_sats>sent_sats
 OR excess_sats<0 OR unreturned_excess_sats<0 OR roll NOT BETWEEN 0 AND 65535
 OR operator_win IS DISTINCT FROM (roll<operator_threshold)))=0
 AND countif(game_status='recorded')=count(played_sats)
 AND countif(game_status='recorded')=count(DISTINCT game_id) FILTER(game_status='recorded')
 AND countif(comparison_source IS NOT NULL)=count(floor_residual_sats),'Evidence and arithmetic') FROM data;
SELECT checked(count(*)=0,'Batch integrity') FROM batches WHERE wagers<>expected OR paid_sats<>highest_sats;
COPY (SELECT count(*) AS outpoints,count(game_id) AS matched,count(played_sats) AS recorded,
 countif(conflict OR duplicate_id) AS conflicts,countif(operator_error IS NOT NULL) AS errors,
 countif(ledger_win IS NOT NULL AND game_status='recorded') AS recorded_accepted,
 countif(overmax) AS above_maximum,countif(game_status='recorded' AND refund_sats IS NULL) AS unknown_refund,
 countif(claim_matches_return) AS confirmed_amounts,countif(claim_matches_return=false) AS amount_differences,
 countif(claim_matches_txid=false) AS txid_differences,countif(outcome_matches=false) AS outcome_differences,
 countif(threshold_matches=false) AS rule_differences,countif(floor_residual_sats=0) AS floor_matches,
 count(floor_residual_sats) AS comparable
 FROM data) TO 'history/bch/bch-qa.csv' (HEADER);
